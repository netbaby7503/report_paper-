"""Persistent local JSON stores (rehearsal logs, source overlays) and pace tools."""

from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper.text_utils import count_readable_chars

RESERVED_PROJECT_FILENAMES: frozenset[str] = frozenset(
    {
        "rehearsal_logs.json",
        "source_verifications.json",
        "story_cards.json",
    }
)
RESERVED_PROJECT_FILES: frozenset[str] = RESERVED_PROJECT_FILENAMES
RESERVED_PROJECT_IDS: frozenset[str] = frozenset(
    {
        "rehearsal_logs",
        "source_verifications",
        "story_cards",
    }
)

ALLOWED_REHEARSAL_RESULTS: frozenset[str] = frozenset({"PASS", "FAIL", "FALLBACK_TESTED"})
ALLOWED_REHEARSAL_MODES: frozenset[str] = frozenset({"offline_fallback", "live_hardware"})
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


def _validate_artifact_path(raw: Any) -> str:
    """Validate optional repo-relative rehearsal artifact path (block traversal & host home paths)."""
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError("Field 'artifact_path' must be a string")
    cleaned = raw.strip()
    if not cleaned:
        return ""
    if len(cleaned) > 240 or "\x00" in cleaned:
        raise ValueError("Field 'artifact_path' is invalid")
    if "\\" in cleaned or cleaned.startswith("/") or cleaned.startswith("~"):
        raise ValueError("Field 'artifact_path' must be a relative path without leading slash or backslash")
    if re.match(r"^[a-zA-Z]:", cleaned):
        raise ValueError("Field 'artifact_path' must not contain a drive letter")
    lower = cleaned.lower()
    if "/users/" in lower or lower.startswith("users/") or "/home/" in lower or lower.startswith("home/"):
        raise ValueError("Field 'artifact_path' must not contain host home directory paths")
    parts = [p for p in cleaned.split("/") if p]
    if any(part == ".." or part.startswith(".") for part in parts):
        raise ValueError("Field 'artifact_path' must not contain path traversal or hidden segments")
    return "/".join(parts)


def append_rehearsal_log(repo_root: Path, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Validate and atomically append a rehearsal log entry (v2 schema)."""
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

    raw_mode = payload.get("rehearsal_mode")
    if raw_mode is None or (isinstance(raw_mode, str) and not raw_mode.strip()):
        rehearsal_mode = "offline_fallback"
    elif isinstance(raw_mode, str) and raw_mode.strip() in ALLOWED_REHEARSAL_MODES:
        rehearsal_mode = raw_mode.strip()
    else:
        raise ValueError(
            "Field 'rehearsal_mode' must be one of: offline_fallback, live_hardware"
        )

    artifact_path = _validate_artifact_path(payload.get("artifact_path", ""))

    raw_duration = payload.get("duration_sec")
    duration_sec: int | None
    if raw_duration is None or raw_duration == "":
        duration_sec = None
    elif isinstance(raw_duration, bool) or not isinstance(raw_duration, int):
        raise ValueError("Field 'duration_sec' must be a non-negative integer")
    elif raw_duration < 0 or raw_duration > 86400:
        raise ValueError("Field 'duration_sec' must be between 0 and 86400")
    else:
        duration_sec = raw_duration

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
        "rehearsal_mode": rehearsal_mode,
        "artifact_path": artifact_path,
        "duration_sec": duration_sec,
        "fallback_verified": raw_fallback,
        "notes": notes,
    }

    with _STORE_LOCK:
        logs = _read_raw_rehearsal_logs(repo_root)
        logs.append(entry)
        store_payload = {
            "schema_version": 2,
            "updated_at": entry["timestamp"],
            "logs": logs,
        }
        atomic_write_json(_rehearsal_logs_path(repo_root), store_payload)
        total = len(logs)

    return entry, total


def delete_rehearsal_log(repo_root: Path, log_id: str) -> tuple[bool, int]:
    """Safely delete a rehearsal log entry by ID from projects/rehearsal_logs.json."""
    if not isinstance(log_id, str) or not log_id.strip():
        raise ValueError("Invalid rehearsal log identifier")
    cleaned_id = log_id.strip()
    if (
        len(cleaned_id) > 120
        or "\x00" in cleaned_id
        or "/" in cleaned_id
        or "\\" in cleaned_id
        or ".." in cleaned_id
    ):
        raise ValueError("Invalid rehearsal log identifier")

    with _STORE_LOCK:
        logs = _read_raw_rehearsal_logs(repo_root)
        remaining = [entry for entry in logs if str(entry.get("id") or "") != cleaned_id]
        if len(remaining) == len(logs):
            return False, len(logs)
        store_payload = {
            "schema_version": 2,
            "updated_at": utc_now_iso(),
            "logs": remaining,
        }
        atomic_write_json(_rehearsal_logs_path(repo_root), store_payload)
        return True, len(remaining)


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
