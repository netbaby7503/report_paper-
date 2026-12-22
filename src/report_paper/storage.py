"""Persistent local JSON stores (rehearsal logs, source overlays) and pace tools."""

from __future__ import annotations

import json
import os
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RESERVED_PROJECT_FILENAMES: frozenset[str] = frozenset(
    {
        "rehearsal_logs.json",
        "source_verifications.json",
    }
)
RESERVED_PROJECT_IDS: frozenset[str] = frozenset(
    {
        "rehearsal_logs",
        "source_verifications",
    }
)

ALLOWED_REHEARSAL_RESULTS: frozenset[str] = frozenset({"PASS", "FAIL", "FALLBACK_TESTED"})
ALLOWED_OVERLAY_STATUSES: frozenset[str] = frozenset({"verified", "needs_verification", "restricted"})

KNOWN_REHEARSAL_CASE_NAMES: dict[str, str] = {
    "lsflow": "lsflow.net",
    "wps-addin": "WPS 网页课件加载项",
    "doubao-window": "豆包放映窗口",
}

_STORE_LOCK = threading.Lock()


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text to disk using a sibling temp file + os.replace."""
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target.parent),
        prefix=f".{target.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def atomic_write_json(path: Path, payload: Any) -> None:
    """Atomically write formatted UTF-8 JSON to disk."""
    atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


# ---------------------------------------------------------------------------
# Live Speaking-Time & Pace Estimator
# ---------------------------------------------------------------------------


def estimate_speaking_time(payload: dict[str, Any]) -> dict[str, Any]:
    """Estimate lecture speaking duration and pace status from text."""
    from report_paper.audit_engine import count_readable_chars

    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    raw_text = payload.get("text", "")
    if raw_text is None:
        raw_text = ""
    if not isinstance(raw_text, str):
        raise ValueError("Field 'text' must be a string")

    raw_target = payload.get("target_minutes", 90)
    if isinstance(raw_target, bool):
        raise ValueError("Field 'target_minutes' must be a positive number")
    try:
        target_minutes = float(raw_target)
    except (TypeError, ValueError) as exc:
        raise ValueError("Field 'target_minutes' must be a positive number") from exc
    if target_minutes <= 0 or target_minutes > 1440:
        raise ValueError("Field 'target_minutes' must be greater than 0 and at most 1440")

    raw_wpm = payload.get("wpm", 220)
    if isinstance(raw_wpm, bool):
        raise ValueError("Field 'wpm' must be a positive number")
    try:
        wpm_float = float(raw_wpm)
    except (TypeError, ValueError) as exc:
        raise ValueError("Field 'wpm' must be a positive number") from exc
    if wpm_float <= 0 or wpm_float > 1200:
        raise ValueError("Field 'wpm' must be greater than 0 and at most 1200")
    wpm_int = max(1, int(round(wpm_float)))

    char_count = count_readable_chars(raw_text)
    estimated_minutes = round(char_count / float(wpm_int), 1)
    delta_minutes = round(estimated_minutes - target_minutes, 1)

    tolerance = max(5.0, target_minutes * 0.15)
    if abs(delta_minutes) <= tolerance:
        pace_status = "ON_TARGET"
    elif delta_minutes < 0:
        pace_status = "UNDER"
    else:
        pace_status = "OVER"

    return {
        "char_count": char_count,
        "wpm": wpm_int,
        "estimated_minutes": estimated_minutes,
        "target_minutes": round(target_minutes, 1),
        "delta_minutes": delta_minutes,
        "pace_status": pace_status,
    }


# ---------------------------------------------------------------------------
# Persistent Rehearsal Run Logger (Issue #11)
# ---------------------------------------------------------------------------


def _rehearsal_logs_path(repo_root: Path) -> Path:
    return (repo_root.resolve() / "projects" / "rehearsal_logs.json").resolve()


def _read_raw_rehearsal_logs(repo_root: Path) -> list[dict[str, Any]]:
    path = _rehearsal_logs_path(repo_root)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, dict) and isinstance(data.get("logs"), list):
        return [item for item in data["logs"] if isinstance(item, dict)]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def load_rehearsal_logs(repo_root: Path) -> list[dict[str, Any]]:
    """Return persisted rehearsal logs ordered newest first."""
    with _STORE_LOCK:
        logs = _read_raw_rehearsal_logs(repo_root)
    return list(reversed(logs))


def append_rehearsal_log(repo_root: Path, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Validate and atomically append a rehearsal log entry."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    raw_case_id = payload.get("case_id")
    if not isinstance(raw_case_id, str) or not raw_case_id.strip():
        raise ValueError("Field 'case_id' is required and must be a non-empty string")
    case_id = raw_case_id.strip()
    if len(case_id) > 120 or "\x00" in case_id:
        raise ValueError("Field 'case_id' is invalid")

    raw_result = payload.get("result")
    if not isinstance(raw_result, str) or raw_result.strip() not in ALLOWED_REHEARSAL_RESULTS:
        raise ValueError(
            "Field 'result' must be one of: PASS, FAIL, FALLBACK_TESTED"
        )
    result = raw_result.strip()

    raw_case_name = payload.get("case_name")
    if raw_case_name is not None and not isinstance(raw_case_name, str):
        raise ValueError("Field 'case_name' must be a string")
    case_name = (
        raw_case_name.strip()
        if isinstance(raw_case_name, str) and raw_case_name.strip()
        else KNOWN_REHEARSAL_CASE_NAMES.get(case_id, case_id)
    )

    raw_operator = payload.get("operator")
    if raw_operator is not None and not isinstance(raw_operator, str):
        raise ValueError("Field 'operator' must be a string")
    operator = (
        raw_operator.strip()
        if isinstance(raw_operator, str) and raw_operator.strip()
        else "周老师"
    )

    raw_env = payload.get("environment", "")
    if raw_env is None:
        raw_env = ""
    if not isinstance(raw_env, str):
        raise ValueError("Field 'environment' must be a string")
    environment = raw_env.strip()

    raw_fallback = payload.get("fallback_verified", False)
    if not isinstance(raw_fallback, bool):
        raise ValueError("Field 'fallback_verified' must be a boolean")

    raw_notes = payload.get("notes", "")
    if raw_notes is None:
        raw_notes = ""
    if not isinstance(raw_notes, str):
        raise ValueError("Field 'notes' must be a string")
    notes = raw_notes.strip()

    now = datetime.now(timezone.utc)
    entry_id = f"reh-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}"
    entry: dict[str, Any] = {
        "id": entry_id,
        "timestamp": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "case_id": case_id,
        "case_name": case_name,
        "operator": operator,
        "environment": environment,
        "result": result,
        "fallback_verified": raw_fallback,
        "notes": notes,
    }

    with _STORE_LOCK:
        logs = _read_raw_rehearsal_logs(repo_root)
        logs.append(entry)
        store_payload = {
            "schema_version": 1,
            "updated_at": entry["timestamp"],
            "logs": logs,
        }
        atomic_write_json(_rehearsal_logs_path(repo_root), store_payload)
        total = len(logs)

    return entry, total


# ---------------------------------------------------------------------------
# Non-Destructive Source Verification Note Overlay (Issue #9)
# ---------------------------------------------------------------------------


def _source_verifications_path(repo_root: Path) -> Path:
    return (repo_root.resolve() / "projects" / "source_verifications.json").resolve()


def _read_raw_source_verifications(repo_root: Path) -> dict[str, dict[str, Any]]:
    path = _source_verifications_path(repo_root)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if isinstance(data, dict) and isinstance(data.get("notes"), dict):
        return {
            str(k): v
            for k, v in data["notes"].items()
            if isinstance(k, str) and isinstance(v, dict)
        }
    return {}


def load_source_verifications(repo_root: Path) -> dict[str, dict[str, Any]]:
    """Load saved non-destructive source verification note overlays."""
    with _STORE_LOCK:
        return dict(_read_raw_source_verifications(repo_root))


def save_source_verification(
    repo_root: Path, payload: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Validate and atomically persist a source verification overlay record."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    raw_source_id = payload.get("source_id")
    if not isinstance(raw_source_id, str) or not raw_source_id.strip():
        raise ValueError("Field 'source_id' is required and must be a non-empty string")
    source_id = raw_source_id.strip()
    if len(source_id) > 160 or "\x00" in source_id:
        raise ValueError("Field 'source_id' is invalid")

    raw_status = payload.get("status")
    if not isinstance(raw_status, str) or raw_status.strip() not in ALLOWED_OVERLAY_STATUSES:
        raise ValueError(
            "Field 'status' must be one of: verified, needs_verification, restricted"
        )
    status = raw_status.strip()

    raw_locator = payload.get("locator", "")
    if raw_locator is None:
        raw_locator = ""
    if not isinstance(raw_locator, str):
        raise ValueError("Field 'locator' must be a string")
    locator = raw_locator.strip()

    raw_note = payload.get("note", "")
    if raw_note is None:
        raw_note = ""
    if not isinstance(raw_note, str):
        raise ValueError("Field 'note' must be a string")
    note = raw_note.strip()

    raw_reviewer = payload.get("reviewer")
    if raw_reviewer is not None and not isinstance(raw_reviewer, str):
        raise ValueError("Field 'reviewer' must be a string")
    reviewer = (
        raw_reviewer.strip()
        if isinstance(raw_reviewer, str) and raw_reviewer.strip()
        else "周老师"
    )

    updated_at = utc_now_iso()
    record: dict[str, Any] = {
        "source_id": source_id,
        "status": status,
        "locator": locator,
        "note": note,
        "reviewer": reviewer,
        "updated_at": updated_at,
    }

    with _STORE_LOCK:
        notes = _read_raw_source_verifications(repo_root)
        notes[source_id] = record
        store_payload = {
            "schema_version": 1,
            "updated_at": updated_at,
            "notes": notes,
        }
        atomic_write_json(_source_verifications_path(repo_root), store_payload)

    return source_id, record
