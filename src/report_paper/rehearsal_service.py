"""Versioned live-rehearsal inspection, drift detection, and sign-off certificate service.

Extracted from `audit_engine.py` (defect C-3 modularization) so rehearsal inspection,
offline-fallback SHA-256 verification, and certificate generation live in a dedicated
mid-layer module with strictly acyclic dependencies (`rehearsal_service -> storage, __init__`).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.storage import load_rehearsal_logs

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")

FALLBACK_CASE_FILES: dict[str, str] = {
    "lsflow": "lsflow-fallback.html",
    "wps-addin": "wps-addon-fallback.html",
    "doubao-window": "doubao-window-fallback.html",
}

CASE_ORDER: tuple[tuple[str, str], ...] = (
    ("lsflow", "lsflow.net"),
    ("wps-addin", "WPS 网页课件加载项"),
    ("doubao-window", "豆包放映窗口"),
)

_EVIDENCE_CASE_ID_ALIASES: dict[str, str] = {
    "lsflow": "lsflow",
    "case-1-lsflow-gate": "lsflow",
    "wps-addin": "wps-addin",
    "case-2-wps-addon-handoff": "wps-addin",
    "doubao-window": "doubao-window",
    "case-3-doubao-window-fallback": "doubao-window",
}


def _get_repo_commit_sha(repo_root: Path) -> str:
    """Return current git HEAD commit SHA, or 'unknown' if unavailable."""
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "unknown"


def _parse_markdown_tables(markdown: str) -> list[list[dict[str, str]]]:
    """Parse all GFM pipe tables from a Markdown document."""
    tables: list[list[dict[str, str]]] = []
    lines = markdown.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if line.startswith("|") and idx + 1 < len(lines):
            sep = lines[idx + 1].strip()
            if (
                sep.startswith("|")
                and set(sep.replace("|", "").replace(":", "").replace("-", "").strip()) == set()
            ):
                headers = [cell.strip() for cell in line.strip("|").split("|")]
                rows: list[dict[str, str]] = []
                idx += 2
                while idx < len(lines) and lines[idx].strip().startswith("|"):
                    cells = [cell.strip() for cell in lines[idx].strip().strip("|").split("|")]
                    row = {
                        headers[c]: cells[c] if c < len(cells) else ""
                        for c in range(len(headers))
                    }
                    rows.append(row)
                    idx += 1
                tables.append(rows)
                continue
        idx += 1
    return tables


def _match_case_key(text: str) -> tuple[str, str] | None:
    lower = text.lower()
    if "lsflow" in lower or "备课" in text or "案例一" in text:
        return ("lsflow", "lsflow.net")
    if "wps" in lower or "加载项" in text or "案例二" in text:
        return ("wps-addin", "WPS 网页课件加载项")
    if "豆包" in text or "doubao" in lower or "放映窗口" in text or "对话助手" in text or "案例三" in text:
        return ("doubao-window", "豆包放映窗口")
    return None


def _split_items(text: str) -> list[str]:
    cleaned = re.sub(r"\*\*", "", text).strip()
    if not cleaned:
        return []
    parts = [p.strip(" 。；;,，") for p in re.split(r"[；;。\n]+", cleaned) if p.strip(" 。；;,，")]
    return parts or [cleaned]


def _parse_demo_steps(markdown: str) -> dict[str, dict[str, Any]]:
    """Extract per-case steps and fallback plans from 演示与现场任务*.md."""
    extracted: dict[str, dict[str, Any]] = {}
    current_key: str | None = None
    last_parent_step: str = ""
    in_fence = False

    for line in markdown.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level <= 2 and current_key is not None:
                current_key = None
            matched = _match_case_key(title)
            if matched and (
                "案例" in title
                or "lsflow" in title.lower()
                or "wps" in title.lower()
                or "豆包" in title
            ):
                current_key = matched[0]
                last_parent_step = ""
                extracted.setdefault(current_key, {"steps": [], "fallback": ""})
            continue

        if current_key is None:
            continue

        stripped = line.strip()
        if not stripped:
            continue
        indent = len(line) - len(line.lstrip(" "))
        if stripped.startswith(("- ", "* ")):
            item = re.sub(r"\*\*", "", stripped[2:]).strip()
            cleaned_item = item.rstrip("：:")
            is_child = indent >= 2

            if not is_child:
                last_parent_step = cleaned_item
                if any(tok in item for tok in ("分钟", "｜", "|", "步骤")):
                    extracted[current_key]["steps"].append(cleaned_item)
                if "备用方案" in item:
                    extracted[current_key]["fallback"] = (
                        item.split("备用方案", 1)[-1].lstrip("：: ").strip()
                    )
            else:
                if item.startswith(("操作：", "操作:")):
                    if extracted[current_key]["steps"]:
                        extracted[current_key]["steps"][-1] += f"（{item}）"
                    else:
                        extracted[current_key]["steps"].append(item)
                elif any(tok in item for tok in ("备用方案", "降级预案", "离线兜底")):
                    text = re.sub(r"^(?:备用方案|降级预案|离线兜底)[:：]\s*", "", item).strip()
                    extracted[current_key]["fallback"] = text or item
                elif (
                    any(tok in last_parent_step for tok in ("降级", "故障", "备用"))
                    or any(tok in item for tok in ("一键切回", "静态矢量", "断网", "离线"))
                ) and not extracted[current_key]["fallback"]:
                    text = re.sub(r"^话术[:：]\s*", "", item).strip()
                    extracted[current_key]["fallback"] = text or item

    return extracted


def _infer_case_id_from_text(text: str) -> str:
    lower = text.lower()
    if "lsflow" in lower or "case1" in lower or "case-1" in lower:
        return "lsflow"
    if "wps" in lower or "case2" in lower or "case-2" in lower:
        return "wps-addin"
    if "doubao" in lower or "case3" in lower or "case-3" in lower:
        return "doubao-window"
    return "general"


def _normalize_screenshot_path(raw_path: str, fallback_dir: Path) -> str | None:
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return None
    for prefix in (
        "/fallback/",
        "outputs/ai-history-lecture/offline-fallback/",
        "offline-fallback/",
    ):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    cleaned = cleaned.lstrip("/")
    if not cleaned:
        return None
    parts = [p for p in cleaned.split("/") if p]
    if any(p == ".." or p.startswith(".") for p in parts):
        return None
    rel = "/".join(parts)
    if "/" not in rel and (fallback_dir / "screenshots" / rel).is_file():
        rel = f"screenshots/{rel}"
    try:
        candidate = (fallback_dir / rel).resolve()
        if not candidate.is_relative_to(fallback_dir.resolve()):
            return None
    except OSError:
        return None
    return rel


def _normalize_screenshot_entry(
    raw: dict[str, Any],
    fallback_dir: Path,
    default_captured_at: str = "",
) -> dict[str, Any] | None:
    raw_path = str(
        raw.get("path")
        or raw.get("relative_path")
        or raw.get("url")
        or raw.get("filename")
        or ""
    ).strip()
    rel_path = _normalize_screenshot_path(raw_path, fallback_dir)
    if not rel_path:
        return None

    candidate = (fallback_dir / rel_path).resolve()
    available = candidate.is_file()
    raw_bytes = raw.get("bytes")
    if isinstance(raw_bytes, int) and not isinstance(raw_bytes, bool) and raw_bytes >= 0:
        byte_size = raw_bytes
    elif available:
        try:
            byte_size = candidate.stat().st_size
        except OSError:
            byte_size = 0
    else:
        byte_size = 0

    sid = str(raw.get("id") or Path(rel_path).stem).strip() or Path(rel_path).stem
    case_id = str(raw.get("case_id") or "").strip() or _infer_case_id_from_text(f"{sid} {rel_path}")
    title = str(
        raw.get("title")
        or raw.get("label")
        or raw.get("caption")
        or raw.get("description")
        or sid
    ).strip()
    raw_kind = str(raw.get("kind") or raw.get("type") or "").strip()
    if not raw_kind:
        raw_kind = "live" if "live" in f"{sid} {rel_path}".lower() else "offline_fallback"
    captured_at = str(
        raw.get("captured_at")
        or raw.get("timestamp")
        or default_captured_at
        or ""
    ).strip()

    return {
        "id": sid,
        "case_id": case_id,
        "title": title,
        "path": rel_path,
        "url": f"/fallback/{rel_path}",
        "kind": raw_kind,
        "captured_at": captured_at,
        "bytes": byte_size,
        "available": available,
    }


def _normalize_revalidation_policy(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    mandatory = bool(raw.get("mandatory", True))
    max_days_raw = raw.get("max_validity_days")
    if max_days_raw is None:
        max_days_raw = raw.get("validity_days")
    try:
        max_validity_days = int(max_days_raw) if max_days_raw is not None else 30
    except (TypeError, ValueError):
        max_validity_days = 30

    raw_triggers = raw.get("triggers")
    triggers: list[Any] = []
    if isinstance(raw_triggers, list):
        for item in raw_triggers:
            if isinstance(item, dict):
                triggers.append(dict(item))
            elif isinstance(item, str) and item.strip():
                triggers.append(item.strip())

    policy: dict[str, Any] = {
        "mandatory": mandatory,
        "max_validity_days": max_validity_days,
        "triggers": triggers,
    }
    for extra_key in ("summary", "owner", "policy_version", "notes"):
        if raw.get(extra_key) is not None:
            policy[extra_key] = raw[extra_key]
    return policy


def _normalize_environment_snapshot(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    permissions = raw.get("permissions") if isinstance(raw.get("permissions"), dict) else {}
    apps = raw.get("apps") if isinstance(raw.get("apps"), dict) else {}

    os_name = raw.get("os_name") or raw.get("os") or raw.get("platform") or ""
    os_version = raw.get("os_version") or raw.get("macos_version") or ""

    acc = raw.get("accessibility_granted")
    if acc is None and "accessibility" in permissions:
        acc = permissions.get("accessibility")

    scr = raw.get("screen_recording_granted")
    if scr is None and "screen_recording" in permissions:
        scr = permissions.get("screen_recording")

    wps = raw.get("wps_office_detected")
    if wps is None:
        wps = raw.get("wps_detected")
    if wps is None and "wps_office" in apps:
        wps = apps.get("wps_office")

    snapshot: dict[str, Any] = dict(raw)
    snapshot["os_name"] = str(os_name).strip() if os_name is not None else ""
    snapshot["os_version"] = str(os_version).strip() if os_version is not None else ""
    snapshot["accessibility_granted"] = acc if isinstance(acc, bool) else None
    snapshot["screen_recording_granted"] = scr if isinstance(scr, bool) else None
    snapshot["wps_office_detected"] = wps if isinstance(wps, bool) else None
    return snapshot


def _load_rehearsal_evidence(repo_root: Path) -> dict[str, Any]:
    """Load optional outputs/ai-history-lecture/rehearsal-evidence.json gracefully."""
    evidence_json_path = (
        repo_root.resolve() / "outputs" / "ai-history-lecture" / "rehearsal-evidence.json"
    )
    if not evidence_json_path.is_file():
        return {}
    try:
        parsed = json.loads(evidence_json_path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def inspect_offline_fallback(repo_root: Path) -> dict[str, Any]:
    """Inspect `<repo_root>/outputs/ai-history-lecture/offline-fallback/` availability."""
    root = repo_root.resolve()
    fallback_dir = root / "outputs" / "ai-history-lecture" / "offline-fallback"
    manifest_path = fallback_dir / "manifest.json"
    hub_path = fallback_dir / "index.html"

    manifest_exists = manifest_path.is_file()
    manifest_valid = False
    manifest_data: dict[str, Any] = {}
    if manifest_exists:
        try:
            parsed = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_valid = isinstance(parsed, (dict, list))
            if isinstance(parsed, dict):
                manifest_data = parsed
        except (OSError, json.JSONDecodeError):
            manifest_valid = False

    cases_info: dict[str, dict[str, Any]] = {}
    decks_ready = 0
    for cid, filename in FALLBACK_CASE_FILES.items():
        available = (fallback_dir / filename).is_file()
        if available:
            decks_ready += 1
        cases_info[cid] = {
            "filename": filename,
            "url": f"/fallback/{filename}",
            "available": available,
        }

    default_captured_at = str(manifest_data.get("generated_at") or "").strip()
    screenshots: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    raw_screenshots = manifest_data.get("screenshots")
    if isinstance(raw_screenshots, list):
        for item in raw_screenshots:
            if not isinstance(item, dict):
                continue
            normalized = _normalize_screenshot_entry(
                item,
                fallback_dir,
                default_captured_at=default_captured_at,
            )
            if normalized and normalized["url"] not in seen_urls:
                seen_urls.add(normalized["url"])
                screenshots.append(normalized)

    flow_cards_available = (fallback_dir / "flow-cards.html").is_file()
    flow_cards_url = "/fallback/flow-cards.html" if flow_cards_available else None

    return {
        "dir_exists": fallback_dir.is_dir(),
        "manifest_exists": manifest_exists,
        "manifest_valid": manifest_valid,
        "hub_available": hub_path.is_file(),
        "hub_url": "/fallback/index.html",
        "flow_cards_available": flow_cards_available,
        "flow_cards_url": flow_cards_url,
        "decks_ready": decks_ready,
        "decks_total": len(FALLBACK_CASE_FILES),
        "cases": cases_info,
        "screenshots": screenshots,
        "screenshots_count": len(screenshots),
        "_manifest_revalidation_policy": manifest_data.get("revalidation_policy"),
        "_manifest_environment_snapshot": manifest_data.get("environment_snapshot"),
    }


def _check_rehearsal_drift(repo_root: Path) -> tuple[str, list[dict[str, Any]]]:
    """Probe tools/verify_rehearsal_bundle.py --check-drift --json safely."""
    verify_script = repo_root / "tools" / "verify_rehearsal_bundle.py"
    if not verify_script.is_file():
        return "UNKNOWN", []

    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(verify_script),
                "--repo-root",
                str(repo_root),
                "--check-drift",
                "--json",
            ],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "UNKNOWN", []

    stdout_text = proc.stdout.strip()
    if not stdout_text:
        return "UNKNOWN", []

    try:
        parsed = json.loads(stdout_text)
    except json.JSONDecodeError:
        return "UNKNOWN", []

    if not isinstance(parsed, dict):
        return "UNKNOWN", []

    has_drift_keys = any(
        key in parsed
        for key in (
            "drift_status",
            "drift_checks",
            "drift",
            "drift_detected",
            "revalidation_required",
        )
    )
    if not has_drift_keys:
        return "UNKNOWN", []

    drift_obj = parsed.get("drift") if isinstance(parsed.get("drift"), dict) else {}
    raw_status = parsed.get("drift_status")
    if raw_status is None:
        raw_status = drift_obj.get("status")

    raw_checks = parsed.get("drift_checks")
    if not isinstance(raw_checks, list):
        raw_checks = drift_obj.get("checks") if isinstance(drift_obj.get("checks"), list) else []
    checks: list[dict[str, Any]] = [
        item if isinstance(item, dict) else {"detail": str(item)} for item in raw_checks
    ]

    status_token = str(raw_status or "").strip().upper()
    if status_token in {"CLEAN", "PASS", "OK", "NONE", "NO_DRIFT", "SYNCED"}:
        drift_status = "CLEAN"
    elif status_token in {
        "REVALIDATION_REQUIRED",
        "DRIFT",
        "DRIFT_DETECTED",
        "STALE",
        "WARN",
        "FAIL",
        "REQUIRED",
    }:
        drift_status = "REVALIDATION_REQUIRED"
    elif (
        parsed.get("revalidation_required") is True
        or parsed.get("drift_detected") is True
        or drift_obj.get("revalidation_required") is True
        or drift_obj.get("drift_detected") is True
    ):
        drift_status = "REVALIDATION_REQUIRED"
    elif (
        parsed.get("revalidation_required") is False
        or parsed.get("drift_detected") is False
        or drift_obj.get("revalidation_required") is False
        or drift_obj.get("drift_detected") is False
    ):
        drift_status = "CLEAN"
    else:
        drift_status = "UNKNOWN"

    return drift_status, checks


_EXPECTED_OUTCOME_HEADER_MARKERS: tuple[str, ...] = (
    "应观察",
    "预期",
    "期望",
)

_HARDWARE_PENDING_OR_FAIL_MARKERS: tuple[str, ...] = (
    "未运行",
    "pending",
    "待执行",
    "未实测",
    "待真机",
    "待采集",
    "not_run",
    "未通过",
    "不通过",
    "fail",
    "失败",
)


def _select_outcome_header(headers: list[str]) -> str | None:
    """Select the outcome column header from a Section 2 rehearsal table.

    Preference order:
    1. Exact match `本次结果`
    2. Any header containing `核验结论` (e.g. `2026-12-22 核验结论（分层）`)
    3. Any header containing `结果` except expected-outcome columns (e.g. `应观察到的结果`)
    """
    if "本次结果" in headers:
        return "本次结果"
    for header in headers:
        if "核验结论" in header:
            return header
    for header in headers:
        if "结果" in header and not any(
            marker in header for marker in _EXPECTED_OUTCOME_HEADER_MARKERS
        ):
            return header
    return None


def _parse_rehearsal_cases(
    evidence_md: str,
    cases_by_id: dict[str, dict[str, Any]],
    demo_steps_map: dict[str, dict[str, Any]],
) -> None:
    """Populate rehearsal case versions, prerequisites, steps, and verification status from Markdown."""
    if not evidence_md:
        return

    tables = _parse_markdown_tables(evidence_md)
    for table in tables:
        if not table:
            continue
        headers_ordered = list(table[0].keys())
        headers = set(headers_ordered)
        if (
            "声明版本" in headers
            or "HEAD" in headers
            or "锁定 Commit SHA" in headers
            or "锁定仓库与引用" in headers
        ):
            for row in table:
                matched = _match_case_key(row.get("案例", ""))
                if not matched:
                    continue
                cid = matched[0]
                declared = re.sub(
                    r"`",
                    "",
                    row.get("声明版本") or row.get("锁定仓库与引用") or "",
                ).strip()
                head = re.sub(
                    r"`",
                    "",
                    row.get("HEAD") or row.get("锁定 Commit SHA") or "",
                ).strip()
                wt = row.get("工作区状态", "").strip()
                ver_parts = [p for p in (declared, f"HEAD {head[:12]}" if head else "", wt) if p]
                if ver_parts:
                    cases_by_id[cid]["version"] = " | ".join(ver_parts)
            continue

        outcome_header = _select_outcome_header(headers_ordered)
        if "现场前置条件" in headers or outcome_header is not None:
            for row in table:
                matched = _match_case_key(row.get("案例", ""))
                if not matched:
                    continue
                cid = matched[0]
                prereqs = _split_items(row.get("现场前置条件", ""))
                if prereqs:
                    cases_by_id[cid]["prerequisites"] = prereqs
                expected = row.get("应观察到的结果", "").strip()
                if expected and not cases_by_id[cid]["steps"]:
                    cases_by_id[cid]["steps"] = _split_items(expected)
                if expected and (
                    "备用" in expected
                    or "离线" in expected
                    or "故障" in expected
                    or "失败" in expected
                ):
                    if not demo_steps_map.get(cid, {}).get("fallback"):
                        cases_by_id[cid]["fallback_plan"] = expected
                raw_outcome = row.get(outcome_header, "") if outcome_header else ""
                outcome = re.sub(r"\*\*", "", raw_outcome).strip()
                evidence_loc = row.get("证据位置", "").strip()
                outcome_lower = outcome.lower()
                if any(tok in outcome_lower for tok in _HARDWARE_PENDING_OR_FAIL_MARKERS):
                    cases_by_id[cid]["status"] = "not_run"
                elif any(tok in outcome_lower for tok in ("通过", "已完成", "verified", "pass")):
                    cases_by_id[cid]["status"] = "verified"
                else:
                    cases_by_id[cid]["status"] = "not_run"
                ev_parts = [p for p in (outcome, evidence_loc) if p]
                if ev_parts:
                    cases_by_id[cid]["evidence_status"] = " ".join(ev_parts)


def audit_rehearsal(repo_root: Path) -> dict[str, Any]:
    """Parse rehearsal evidence and live demo scripts into structured case cards."""
    root = repo_root.resolve()
    fallback_info = inspect_offline_fallback(root)
    manifest_reval_raw = fallback_info.pop("_manifest_revalidation_policy", None)
    manifest_env_raw = fallback_info.pop("_manifest_environment_snapshot", None)

    evidence_data = _load_rehearsal_evidence(root)
    lecture_dir = root / "outputs" / "ai-history-lecture"
    fallback_dir = lecture_dir / "offline-fallback"
    evidence_path = lecture_dir / "演示演练证据.md"
    demo_candidates = [
        lecture_dir / "演示与现场任务.md",
        lecture_dir / "演示与现场任务_重庆赛课配套版.md",
    ]

    # Combine manifest screenshots + optional rehearsal-evidence.json screenshots (deduplicated)
    screenshots: list[dict[str, Any]] = list(fallback_info.get("screenshots") or [])
    seen_urls: set[str] = {str(s.get("url") or "") for s in screenshots}
    ev_captured_at = str(
        evidence_data.get("captured_at") or evidence_data.get("generated_at") or ""
    ).strip()

    extra_screenshot_sources: list[tuple[str, Any]] = []
    if isinstance(evidence_data.get("screenshots"), list):
        for s_item in evidence_data["screenshots"]:
            extra_screenshot_sources.append(("", s_item))
    raw_evidence_cases = evidence_data.get("evidence_cases") or evidence_data.get("cases") or []
    evidence_cases: list[dict[str, Any]] = (
        [dict(c) for c in raw_evidence_cases if isinstance(c, dict)]
        if isinstance(raw_evidence_cases, list)
        else []
    )
    for ev_case in evidence_cases:
        cid_hint = str(ev_case.get("case_id") or ev_case.get("id") or "").strip()
        if isinstance(ev_case.get("screenshots"), list):
            for s_item in ev_case["screenshots"]:
                extra_screenshot_sources.append((cid_hint, s_item))

    for cid_hint, raw_shot in extra_screenshot_sources:
        if not isinstance(raw_shot, dict):
            continue
        shot_copy = dict(raw_shot)
        if cid_hint and not shot_copy.get("case_id"):
            shot_copy["case_id"] = cid_hint
        normalized = _normalize_screenshot_entry(
            shot_copy,
            fallback_dir,
            default_captured_at=ev_captured_at,
        )
        if normalized and normalized["url"] not in seen_urls:
            seen_urls.add(normalized["url"])
            screenshots.append(normalized)

    fallback_info["screenshots"] = screenshots
    fallback_info["screenshots_count"] = len(screenshots)

    revalidation_policy = _normalize_revalidation_policy(
        evidence_data.get("revalidation_policy") or manifest_reval_raw
    )
    environment_snapshot = _normalize_environment_snapshot(
        evidence_data.get("environment_snapshot")
        or evidence_data.get("environment")
        or manifest_env_raw
    )

    raw_chunks: list[str] = []
    evidence_md = ""
    if evidence_path.is_file():
        evidence_md = evidence_path.read_text(encoding="utf-8")
        raw_chunks.append(evidence_md)

    demo_steps_map: dict[str, dict[str, Any]] = {}
    for demo_path in demo_candidates:
        if demo_path.is_file():
            demo_md = demo_path.read_text(encoding="utf-8")
            if not raw_chunks:
                raw_chunks.append(demo_md)
            parsed = _parse_demo_steps(demo_md)
            for key, info in parsed.items():
                slot = demo_steps_map.setdefault(key, {"steps": [], "fallback": ""})
                if not slot["steps"] and info["steps"]:
                    slot["steps"] = info["steps"]
                if not slot["fallback"] and info["fallback"]:
                    slot["fallback"] = info["fallback"]

    flow_cards_url = fallback_info.get("flow_cards_url")
    drift_status, drift_checks = _check_rehearsal_drift(root)

    if not evidence_md and not demo_steps_map:
        return {
            "cases": [],
            "raw_markdown": "",
            "offline_fallback": fallback_info,
            "flow_cards_url": flow_cards_url,
            "drift_status": drift_status,
            "drift_checks": drift_checks,
            "screenshots": screenshots,
            "screenshots_count": len(screenshots),
            "revalidation_policy": revalidation_policy,
            "environment_snapshot": environment_snapshot,
            "evidence_cases": evidence_cases,
        }

    cases_by_id: dict[str, dict[str, Any]] = {
        cid: {
            "id": cid,
            "name": cname,
            "version": "待维护者指定 release/commit",
            "status": "pending",
            "prerequisites": [],
            "steps": list(demo_steps_map.get(cid, {}).get("steps", [])),
            "fallback_plan": demo_steps_map.get(cid, {}).get("fallback", "")
            or "切换至离线高清录屏与静态界面流程纸卡",
            "fallback_url": fallback_info["cases"][cid]["url"],
            "fallback_available": fallback_info["cases"][cid]["available"],
            "evidence_status": "待补真机演练录屏与日志证据",
            "live_log_verified": False,
        }
        for cid, cname in CASE_ORDER
    }

    _parse_rehearsal_cases(evidence_md, cases_by_id, demo_steps_map)

    # Cross-check persisted live-hardware PASS+fallback logs safely
    rehearsal_logs = load_rehearsal_logs(root)
    live_hardware_pass_cases: set[str] = set()
    for entry in rehearsal_logs:
        if (
            str(entry.get("result") or "").upper() == "PASS"
            and entry.get("fallback_verified") is True
            and str(entry.get("rehearsal_mode") or "offline_fallback") == "live_hardware"
        ):
            cid_log = _canonical_case_id(str(entry.get("case_id") or ""))
            if cid_log in cases_by_id:
                live_hardware_pass_cases.add(cid_log)

    for cid, _ in CASE_ORDER:
        case = cases_by_id[cid]
        live_ok = cid in live_hardware_pass_cases
        case["live_log_verified"] = live_ok
        if live_ok and case["status"] != "verified" and bool(case.get("fallback_available")):
            case["status"] = "verified"
            base_ev = str(case.get("evidence_status") or "").strip()
            log_note = "真机演练日志已核验（live_hardware PASS + 离线降级确认）"
            if log_note not in base_ev:
                case["evidence_status"] = f"{base_ev}｜{log_note}" if base_ev else log_note

    return {
        "cases": [cases_by_id[cid] for cid, _ in CASE_ORDER],
        "raw_markdown": "\n\n---\n\n".join(raw_chunks),
        "offline_fallback": fallback_info,
        "flow_cards_url": flow_cards_url,
        "drift_status": drift_status,
        "drift_checks": drift_checks,
        "screenshots": screenshots,
        "screenshots_count": len(screenshots),
        "revalidation_policy": revalidation_policy,
        "environment_snapshot": environment_snapshot,
        "evidence_cases": evidence_cases,
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_fallback_checksums(repo_root: Path) -> list[dict[str, Any]]:
    """Compute live SHA-256 checksums for offline-fallback files and cross-check manifest.json."""
    fallback_dir = (
        repo_root.resolve() / "outputs" / "ai-history-lecture" / "offline-fallback"
    )
    if not fallback_dir.is_dir():
        return []

    declared_hashes: dict[str, str] = {}
    manifest_path = fallback_dir / "manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(manifest, dict):
                for section_key in ("hub", "flow_cards"):
                    entry = manifest.get(section_key)
                    if isinstance(entry, dict) and entry.get("path") and entry.get("sha256"):
                        declared_hashes[str(entry["path"])] = str(entry["sha256"])
                for list_key in ("cases", "screenshots"):
                    items = manifest.get(list_key)
                    if isinstance(items, list):
                        for item in items:
                            if isinstance(item, dict) and item.get("path") and item.get("sha256"):
                                declared_hashes[str(item["path"])] = str(item["sha256"])
        except (OSError, json.JSONDecodeError):
            pass

    results: list[dict[str, Any]] = []
    for file_path in sorted(fallback_dir.rglob("*")):
        if not file_path.is_file():
            continue
        rel = file_path.relative_to(fallback_dir).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        actual_sha = _sha256_file(file_path)
        size_bytes = file_path.stat().st_size
        expected_sha = declared_hashes.get(rel)
        manifest_match: bool | None = (actual_sha == expected_sha) if expected_sha else None
        results.append(
            {
                "path": f"offline-fallback/{rel}",
                "bytes": size_bytes,
                "sha256": actual_sha,
                "manifest_sha256": expected_sha,
                "manifest_match": manifest_match,
            }
        )
    return results


def _canonical_case_id(raw_id: str) -> str:
    cleaned = str(raw_id or "").strip()
    if cleaned in _EVIDENCE_CASE_ID_ALIASES:
        return _EVIDENCE_CASE_ID_ALIASES[cleaned]
    return _infer_case_id_from_text(cleaned)


def build_rehearsal_certificate(repo_root: Path) -> dict[str, Any]:
    """Build a versioned rehearsal sign-off certificate (JSON + Markdown) for Issue #11."""
    root = repo_root.resolve()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    repo_commit_sha = _get_repo_commit_sha(root)

    rehearsal = audit_rehearsal(root)
    logs = load_rehearsal_logs(root)
    checksums = _collect_fallback_checksums(root)

    environment_snapshot = rehearsal.get("environment_snapshot") or {}
    drift_status = str(rehearsal.get("drift_status") or "UNKNOWN")
    drift_checks = list(rehearsal.get("drift_checks") or [])
    revalidation_policy = rehearsal.get("revalidation_policy")
    fallback_info = rehearsal.get("offline_fallback") or {}

    # Index evidence_cases by canonical case ID
    evidence_by_cid: dict[str, dict[str, Any]] = {}
    for ev in rehearsal.get("evidence_cases") or []:
        if not isinstance(ev, dict):
            continue
        cid = _canonical_case_id(str(ev.get("case_id") or ev.get("id") or ""))
        if cid in {"lsflow", "wps-addin", "doubao-window"}:
            evidence_by_cid[cid] = ev

    # Summarize persisted logs
    by_result: dict[str, int] = {"PASS": 0, "FAIL": 0, "FALLBACK_TESTED": 0}
    by_mode: dict[str, int] = {"offline_fallback": 0, "live_hardware": 0}
    fallback_verified_count = 0
    live_hardware_pass_cases: set[str] = set()
    offline_verified_cases: set[str] = set()

    for entry in logs:
        res = str(entry.get("result") or "").upper()
        if res in by_result:
            by_result[res] += 1
        mode = str(entry.get("rehearsal_mode") or "offline_fallback")
        if mode in by_mode:
            by_mode[mode] += 1
        else:
            by_mode[mode] = by_mode.get(mode, 0) + 1
        fb_ok = entry.get("fallback_verified") is True
        if fb_ok:
            fallback_verified_count += 1
        cid = _canonical_case_id(str(entry.get("case_id") or ""))
        if res == "PASS" and fb_ok and mode == "live_hardware":
            live_hardware_pass_cases.add(cid)
        if fb_ok or res in {"PASS", "FALLBACK_TESTED"}:
            offline_verified_cases.add(cid)

    logs_summary: dict[str, Any] = {
        "total_logs": len(logs),
        "by_result": by_result,
        "by_mode": by_mode,
        "fallback_verified_count": fallback_verified_count,
        "live_hardware_pass_cases": sorted(live_hardware_pass_cases),
        "offline_verified_cases": sorted(offline_verified_cases),
        "recent_logs": logs[:15],
    }

    # Build consolidated pinned case entries
    pinned_cases: list[dict[str, Any]] = []
    cases_by_id = {c["id"]: c for c in (rehearsal.get("cases") or []) if isinstance(c, dict) and c.get("id")}
    for cid, default_name in CASE_ORDER:
        case = cases_by_id.get(cid, {})
        ev = evidence_by_cid.get(cid, {})
        pinned_commit = str(ev.get("pinned_commit") or "").strip()
        pinned_repo = str(ev.get("pinned_repo") or "").strip()
        pinned_ref = str(ev.get("pinned_ref") or "").strip()
        version_text = str(case.get("version") or "").strip()
        if not pinned_commit and version_text:
            sha_match = re.search(r"\b([0-9a-fA-F]{7,40})\b", version_text)
            if sha_match:
                pinned_commit = sha_match.group(1)

        case_status = str(case.get("status") or "pending")
        live_logged = cid in live_hardware_pass_cases
        pinned_cases.append(
            {
                "id": cid,
                "name": str(case.get("name") or ev.get("name") or default_name),
                "pinned_repo": pinned_repo,
                "pinned_ref": pinned_ref,
                "pinned_commit": pinned_commit or "未锁定",
                "version_summary": version_text or (f"{pinned_ref} @ {pinned_commit[:12]}" if pinned_commit else "待锁定"),
                "status": case_status,
                "live_hardware_logged": live_logged,
                "hardware_projection_status": str(
                    ev.get("hardware_projection_status") or ("verified_live_hardware" if live_logged else "pending_live_classroom_recording")
                ),
                "fallback_available": bool(case.get("fallback_available", False)),
                "fallback_url": str(case.get("fallback_url") or ""),
                "fallback_plan": str(case.get("fallback_plan") or ""),
                "evidence_status": str(case.get("evidence_status") or ""),
            }
        )

    decks_ready = int(fallback_info.get("decks_ready") or 0)
    decks_total = int(fallback_info.get("decks_total") or len(FALLBACK_CASE_FILES))
    all_checksums_valid = bool(checksums) and all(
        item["manifest_match"] is not False for item in checksums
    )
    all_three_live_verified = all(
        c["status"] == "verified" or c["live_hardware_logged"] for c in pinned_cases
    )
    drift_clean = drift_status == "CLEAN"

    sign_off_checklist: list[dict[str, Any]] = [
        {
            "id": "pinned_shas",
            "label": "三类演示外部源码远端不可变 Commit SHA 已锁定",
            "passed": all(c["pinned_commit"] not in {"", "未锁定"} for c in pinned_cases),
            "detail": ", ".join(f"{c['id']}={c['pinned_commit'][:12]}" for c in pinned_cases),
        },
        {
            "id": "offline_fallback_integrity",
            "label": f"离线应急演示包（offline-fallback）完整就绪且 SHA-256 一致（{decks_ready}/{decks_total}）",
            "passed": decks_ready >= decks_total and all_checksums_valid,
            "detail": f"校验文件 {len(checksums)} 个，清单一致性={'PASS' if all_checksums_valid else 'CHECK'}",
        },
        {
            "id": "drift_status_clean",
            "label": "版本漂移检测无待重验项（drift_status == CLEAN）",
            "passed": drift_clean,
            "detail": f"当前漂移状态：{drift_status}",
        },
        {
            "id": "revalidation_policy_active",
            "label": "强制重验策略（版本/系统/权限变更触发）已启用",
            "passed": isinstance(revalidation_policy, dict) and bool(revalidation_policy.get("mandatory")),
            "detail": (
                f"有效期上限 {revalidation_policy.get('max_validity_days', 30)} 天，"
                f"触发条件 {len(revalidation_policy.get('triggers') or [])} 条"
                if isinstance(revalidation_policy, dict)
                else "未检测到重验策略"
            ),
        },
        {
            "id": "live_hardware_rehearsal_signoff",
            "label": "三类演示均已完成目标教室真机投屏+降级双核验（Issue #11 最终签收门禁）",
            "passed": all_three_live_verified,
            "detail": (
                "三类场景真机+降级双核验已全部登记"
                if all_three_live_verified
                else "尚有场景未完成真实教室主机/翻页笔/投屏录屏闭环，诚实保持未最终签收状态"
            ),
        },
    ]

    issue_11_sign_off_ready = all(item["passed"] for item in sign_off_checklist)

    # Render Markdown certificate
    def _bool_cn(val: Any) -> str:
        if val is True:
            return "已授权 / 是"
        if val is False:
            return "未授权 / 否"
        return "未检测"

    md_lines: list[str] = [
        "# 三类现场演示版本化演练验收单（Issue #11）",
        "",
        f"> 生成时间：`{generated_at}` ｜ 工作室版本：`Report Paper Studio v{__version__}` ｜ 主仓基线：`{repo_commit_sha[:12]}`",
        f"> 漂移检测状态：**`{drift_status}`** ｜ Issue #11 最终签收状态：**`{'READY_FOR_SIGN_OFF' if issue_11_sign_off_ready else 'PENDING_LIVE_HARDWARE_SIGNOFF'}`**",
        "",
        "## 1. 主机环境快照（Environment Snapshot）",
        "",
        "| 检测项 | 当前采集值 |",
        "| --- | --- |",
        f"| 操作系统 | {environment_snapshot.get('os_name') or '未采集'} {environment_snapshot.get('os_version') or ''} |".replace("  |", " |"),
        f"| 辅助功能权限（Accessibility） | {_bool_cn(environment_snapshot.get('accessibility_granted'))} |",
        f"| 屏幕录制权限（Screen Recording） | {_bool_cn(environment_snapshot.get('screen_recording_granted'))} |",
        f"| WPS Office 检测 | {_bool_cn(environment_snapshot.get('wps_office_detected'))}"
        + (
            f"（版本 `{environment_snapshot.get('wps_office_version')}`）"
            if environment_snapshot.get("wps_office_version")
            else ""
        )
        + " |",
        f"| 离线流程纸卡（Flow Cards） | `{rehearsal.get('flow_cards_url') or '未就绪'}` |",
        f"| 版本漂移检测（Drift Status） | `{drift_status}`（检查项 {len(drift_checks)} 条） |",
        "",
        "## 2. 三类现场演示版本基线与 GitHub Commit SHA 锁定表",
        "",
        "| 案例 ID | 演示名称 | 远端仓库 / Ref | 锁定 Commit SHA | 当前演练状态 | 离线降级预案 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for c in pinned_cases:
        repo_ref = " ".join(p for p in (c["pinned_repo"], c["pinned_ref"]) if p) or c["version_summary"]
        sha_disp = f"`{c['pinned_commit'][:12]}`" if c["pinned_commit"] != "未锁定" else "未锁定"
        st_disp = f"{c['status']} / {c['hardware_projection_status']}"
        fb_disp = c["fallback_plan"].replace("|", "｜") or "切换离线应急演示卡"
        md_lines.append(
            f"| `{c['id']}` | {c['name']} | {repo_ref} | {sha_disp} | `{st_disp}` | {fb_disp} |"
        )

    md_lines.extend(
        [
            "",
            "## 3. 离线应急演示包（`offline-fallback`）SHA-256 完整性校验",
            "",
        ]
    )
    if checksums:
        md_lines.extend(
            [
                "| 文件路径 | 大小 (Bytes) | 实时 SHA-256 | 清单校验 |",
                "| --- | ---: | --- | --- |",
            ]
        )
        for item in checksums:
            match_label = (
                "MATCH"
                if item["manifest_match"] is True
                else ("MISMATCH" if item["manifest_match"] is False else "UNLISTED")
            )
            md_lines.append(
                f"| `{item['path']}` | {item['bytes']} | `{item['sha256']}` | `{match_label}` |"
            )
    else:
        md_lines.append("- 未检测到 `outputs/ai-history-lecture/offline-fallback/` 文件。")

    md_lines.extend(
        [
            "",
            "## 4. 持久化演练日志汇总（`projects/rehearsal_logs.json`）",
            "",
            f"- 日志总数：**{logs_summary['total_logs']}** 条",
            f"- 结果分布：`PASS={by_result['PASS']}` · `FALLBACK_TESTED={by_result['FALLBACK_TESTED']}` · `FAIL={by_result['FAIL']}`",
            f"- 演练模式分布：`offline_fallback={by_mode.get('offline_fallback', 0)}` · `live_hardware={by_mode.get('live_hardware', 0)}`",
            f"- 已确认降级预案条目：**{fallback_verified_count}** 条",
            "",
        ]
    )

    if logs:
        md_lines.extend(
            [
                "| 时间 (UTC) | 案例 | 模式 | 结果 | 降级确认 | 耗时(秒) | 证据路径 | 备注 |",
                "| --- | --- | --- | --- | --- | ---: | --- | --- |",
            ]
        )
        for entry in logs[:15]:
            mode_val = str(entry.get("rehearsal_mode") or "offline_fallback")
            dur_val = entry.get("duration_sec")
            dur_str = str(dur_val) if isinstance(dur_val, int) else "-"
            art_str = str(entry.get("artifact_path") or "-")
            note_str = str(entry.get("notes") or "-").replace("|", "｜").replace("\n", " ")
            md_lines.append(
                f"| `{entry.get('timestamp', '')}` | `{entry.get('case_id', '')}` | `{mode_val}` | `{entry.get('result', '')}` | "
                f"{'是' if entry.get('fallback_verified') else '否'} | {dur_str} | `{art_str}` | {note_str} |"
            )
    else:
        md_lines.append("- 当前尚无持久化演练登记记录。请在 Studio 演练面板或通过 `POST /api/rehearsal/logs` 录入现场真机/离线实测记录。")

    md_lines.extend(
        [
            "",
            "## 5. Issue #11 诚实签收检查表（Honest Sign-off Checklist）",
            "",
        ]
    )
    for item in sign_off_checklist:
        box = "x" if item["passed"] else " "
        md_lines.append(f"- [{box}] **{item['label']}** — {item['detail']}")

    md_lines.extend(
        [
            "",
            "### 现场真机演练签收栏",
            "",
            "- 主讲人签字：____________________  日期：______________",
            "- 教室设备 / 投屏复核人：__________  场地：______________",
            "- 诚实声明：仅当三类现场演示均在目标讲台设备完成真机实测与断网/故障 15 秒降级切换录屏后，方可勾选 Issue #11 最终关闭。",
            "",
        ]
    )

    markdown_text = "\n".join(md_lines)

    return {
        "filename": "rehearsal-certificate.md",
        "generated_at": generated_at,
        "studio_version": __version__,
        "repo_commit_sha": repo_commit_sha,
        "environment_snapshot": environment_snapshot,
        "drift_status": drift_status,
        "drift_checks": drift_checks,
        "cases": pinned_cases,
        "offline_fallback_checksums": checksums,
        "rehearsal_logs_summary": logs_summary,
        "revalidation_policy": revalidation_policy,
        "sign_off_checklist": sign_off_checklist,
        "issue_11_sign_off_ready": issue_11_sign_off_ready,
        "markdown": markdown_text,
    }


__all__ = [
    "CASE_ORDER",
    "FALLBACK_CASE_FILES",
    "_check_rehearsal_drift",
    "audit_rehearsal",
    "build_rehearsal_certificate",
    "inspect_offline_fallback",
]
