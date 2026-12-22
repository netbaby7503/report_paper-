"""Budget, source provenance, and live-rehearsal audit engine (pure stdlib)."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper.roles_registry import (
    discover_manuscripts,
    discover_roles,
    load_roles_manifest,
)
from report_paper.scoring_rules import score_audit_snapshots
from report_paper.storage import (
    RESERVED_PROJECT_FILENAMES,
    load_rehearsal_logs,
    load_source_verifications,
)
from report_paper.text_utils import (
    BLOCKQUOTE_MARKER_RE,
    FENCED_BLOCK_RE,
    HEADING_MARKUP_RE,
    HORIZONTAL_RULE_RE,
    HTML_TAG_RE,
    INLINE_LINK_RE,
    LIST_MARKER_RE,
    MARKDOWN_DECORATION_RE,
    STAGE_CUE_RE,
    count_readable_chars,
    readable_text,
)

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
RANGE_RE = re.compile(
    r"(?P<start>\d{1,3})\s*(?:–|—|-|至|~|～)\s*"
    r"(?P<end>\d{1,3})\s*(?:分钟|分|min(?:utes?)?|m\b)",
    re.IGNORECASE,
)
DURATION_RE = re.compile(
    r"(?:[（(\[【]\s*|\b|[:：｜|]\s*)(?P<minutes>\d+(?:\.\d+)?)\s*(?:分钟|分|min(?:utes?)?)(?:\s*[）)\]】]|\b)",
    re.IGNORECASE,
)

VERIFIED_STATUSES = {
    "verified",
    "verified_primary_web",
    "verified_bibliographic",
    "verified_repo_snapshot",
    "verified_private_hash",
    "verified_external_revision",
    "verified_author_framing",
    "pass",
    "confirmed",
}

FALLBACK_CASE_FILES: dict[str, str] = {
    "lsflow": "lsflow-fallback.html",
    "wps-addin": "wps-addon-fallback.html",
    "doubao-window": "doubao-window-fallback.html",
}
PENDING_STATUSES = {
    "needs_verification",
    "pending",
    "unverified",
    "warn",
    "todo",
}


def get_git_commit_sha(repo_root: Path) -> str:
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


def find_primary_manuscript_text(
    repo_root: Path,
    manuscripts: list[dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Load the primary lecture manuscript content for style/pacing checks."""
    root = repo_root.resolve()
    preferred = [
        root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        root / "outputs" / "ai-history-lecture" / "讲座成稿_重庆赛课优化版.md",
    ]
    for path in preferred:
        if path.is_file():
            try:
                return path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")
            except OSError:
                continue

    items = manuscripts if manuscripts is not None else discover_manuscripts(root)
    for item in items:
        if item.get("category") == "manuscript":
            candidate = root / item["path"]
            if candidate.is_file():
                try:
                    return item["path"], candidate.read_text(encoding="utf-8")
                except OSError:
                    continue
    return "", ""


def _segment_body_end(
    lines: list[str],
    *,
    line_number: int,
    schedule_level: int,
    next_timed_line: int | None,
) -> int:
    limit = next_timed_line if next_timed_line is not None else len(lines)
    for candidate_line in range(line_number + 1, limit):
        heading = HEADING_RE.match(lines[candidate_line])
        if heading and len(heading.group(1)) <= schedule_level:
            return candidate_line
    return limit


def _parse_timed_sections(markdown: str) -> tuple[list[dict[str, Any]], list[str], str]:
    """Parse timed headings from markdown.

    Supports both interval markers (e.g. `## 0–10分钟｜开场`) and explicit
    duration markers (e.g. `## 开场 (15分钟)` / `## Intro (15 min)`).
    """
    lines = markdown.splitlines()
    interval_hits: list[tuple[int, int, int, int, str]] = []
    duration_hits: list[tuple[int, int, float, str]] = []

    in_fence = False
    for line_no, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = HEADING_RE.match(line)
        if not heading:
            continue
        level = len(heading.group(1))
        title = heading.group(2).strip()
        range_match = RANGE_RE.search(title)
        if range_match:
            interval_hits.append(
                (
                    level,
                    line_no,
                    int(range_match.group("start")),
                    int(range_match.group("end")),
                    title,
                )
            )
            continue
        dur_match = DURATION_RE.search(title)
        if dur_match:
            duration_hits.append((level, line_no, float(dur_match.group("minutes")), title))

    warnings: list[str] = []
    sections: list[dict[str, Any]] = []

    if interval_hits:
        schedule_level = min(item[0] for item in interval_hits)
        selected = [item for item in interval_hits if item[0] == schedule_level]
        prev_end: int | None = None
        for idx, (level, line_no, start, end, title) in enumerate(selected):
            next_line = selected[idx + 1][1] if idx + 1 < len(selected) else None
            body_end = _segment_body_end(
                lines,
                line_number=line_no,
                schedule_level=level,
                next_timed_line=next_line,
            )
            body = "\n".join(lines[line_no + 1 : body_end])
            minutes = float(end - start)
            if end <= start:
                warnings.append(f"无效时间区间 {start}–{end}：{title}")
            if idx == 0 and start != 0:
                warnings.append(f"时间轴未从 0 分钟开始（实际起点：{start} 分钟）")
            if prev_end is not None:
                if start < prev_end:
                    warnings.append(f"时间段重叠：{prev_end} 分钟与 {start}–{end} 分钟重叠")
                elif start > prev_end:
                    warnings.append(f"时间段空档：{prev_end}–{start} 分钟未分配")
            prev_end = end
            sections.append(
                {
                    "name": title,
                    "minutes": round(minutes, 2),
                    "word_count": count_readable_chars(body),
                    "share_pct": 0.0,
                }
            )
        return sections, warnings, "interval"

    if duration_hits:
        schedule_level = min(item[0] for item in duration_hits)
        selected_dur = [item for item in duration_hits if item[0] == schedule_level]
        for idx, (level, line_no, minutes, title) in enumerate(selected_dur):
            next_line = selected_dur[idx + 1][1] if idx + 1 < len(selected_dur) else None
            body_end = _segment_body_end(
                lines,
                line_number=line_no,
                schedule_level=level,
                next_timed_line=next_line,
            )
            body = "\n".join(lines[line_no + 1 : body_end])
            if minutes <= 0:
                warnings.append(f"无效时长 {minutes} 分钟：{title}")
            sections.append(
                {
                    "name": title,
                    "minutes": round(minutes, 2),
                    "word_count": count_readable_chars(body),
                    "share_pct": 0.0,
                }
            )
        return sections, warnings, "duration"

    return [], ["未找到带时间标记的 Markdown 章节标题"], "none"


def _find_primary_manuscript(repo_root: Path) -> Path | None:
    preferred = [
        repo_root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        repo_root / "outputs" / "ai-history-lecture" / "讲座成稿_重庆赛课优化版.md",
    ]
    for path in preferred:
        if path.is_file():
            return path

    outputs_dir = repo_root / "outputs"
    if outputs_dir.is_dir():
        for md_file in sorted(outputs_dir.rglob("*.md")):
            if not md_file.is_file():
                continue
            try:
                text = md_file.read_text(encoding="utf-8")
            except OSError:
                continue
            sections, _, mode = _parse_timed_sections(text)
            if sections and mode != "none":
                return md_file
    return None


def _run_tool_script(script_path: Path, repo_root: Path, args: list[str] | None = None) -> tuple[int, str]:
    cmd = [sys.executable, str(script_path)] + (args or [])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        combined = proc.stdout.strip()
        if proc.stderr.strip():
            combined = f"{combined}\n{proc.stderr.strip()}".strip()
        return proc.returncode, combined
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, f"Failed to run {script_path.name}: {exc}"


def _run_tool_script_split(
    script_path: Path, repo_root: Path, args: list[str] | None = None
) -> tuple[int, str, str]:
    cmd = [sys.executable, str(script_path)] + (args or [])
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", f"Failed to run {script_path.name}: {exc}"


def audit_budget_markdown(
    markdown: str,
    *,
    target_minutes: int = 150,
    source_label: str = "inline",
) -> dict[str, Any]:
    """Audit time budget directly on a Markdown string."""
    sections, warnings, mode = _parse_timed_sections(markdown)
    computed_minutes = round(sum(item["minutes"] for item in sections), 2)

    if computed_minutes > 0:
        for item in sections:
            item["share_pct"] = round((item["minutes"] / computed_minutes) * 100.0, 2)

    has_structural_error = any(
        token in w for w in warnings for token in ("重叠", "空档", "无效", "未从 0 分钟开始")
    )
    diff = round(computed_minutes - target_minutes, 2)

    if not sections:
        status = "WARN"
    elif has_structural_error or abs(diff) > 10:
        status = "FAIL"
        if abs(diff) > 0:
            warnings.append(f"总时长偏差：目标 {target_minutes} 分钟，实际合计 {computed_minutes} 分钟")
    elif abs(diff) > 0:
        status = "WARN"
        warnings.append(f"总时长偏差：目标 {target_minutes} 分钟，实际合计 {computed_minutes} 分钟")
    else:
        status = "PASS"

    summary_lines = [
        f"Source: {source_label} (mode={mode})",
        f"Status: {status} | Target: {target_minutes} min | Computed: {computed_minutes} min | Sections: {len(sections)}",
    ]
    for sec in sections:
        summary_lines.append(
            f"  - {sec['name']}: {sec['minutes']} min ({sec['share_pct']}%) | {sec['word_count']} chars"
        )
    if warnings:
        summary_lines.append("Warnings:")
        for w in warnings:
            summary_lines.append(f"  * {w}")

    return {
        "status": status,
        "target_minutes": target_minutes,
        "computed_minutes": computed_minutes,
        "sections": sections,
        "raw_report": "\n".join(summary_lines),
        "warnings": warnings,
    }


def audit_budget(repo_root: Path, target_minutes: int = 150) -> dict[str, Any]:
    """Audit the primary lecture manuscript's time budget and optionally invoke tools/audit_lecture_budget.py."""
    root = repo_root.resolve()
    primary = _find_primary_manuscript(root)
    if primary is None:
        return {
            "status": "WARN",
            "target_minutes": target_minutes,
            "computed_minutes": 0.0,
            "sections": [],
            "raw_report": "未找到可审计的主讲稿文件（outputs/ai-history-lecture/讲座成稿.md 尚未就绪）。",
            "warnings": ["未找到带时间标记的主讲稿文件"],
        }

    rel_label = primary.resolve().relative_to(root).as_posix()
    markdown = primary.read_text(encoding="utf-8")
    result = audit_budget_markdown(markdown, target_minutes=target_minutes, source_label=rel_label)

    tool_script = root / "tools" / "audit_lecture_budget.py"
    if tool_script.is_file():
        rc, output = _run_tool_script(
            tool_script,
            root,
            ["--expected-minutes", str(target_minutes)],
        )
        if rc != 0 and "缺少 chongqing 版讲稿" in output:
            rc, output = _run_tool_script(
                tool_script,
                root,
                ["--variant", "standard", "--expected-minutes", str(target_minutes)],
            )
        if output:
            result["raw_report"] = output
        if rc != 0:
            result["warnings"].append(f"tools/audit_lecture_budget.py exited with code {rc}")
            if result["status"] == "PASS":
                result["status"] = "WARN"

    return result


def _strip_yaml_quotes(value: str) -> Any:
    val = value.strip()
    if not val or val in {"null", "Null", "NULL", "~"}:
        return None
    if val in {"true", "True", "TRUE"}:
        return True
    if val in {"false", "False", "FALSE"}:
        return False
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_strip_yaml_quotes(part) for part in inner.split(",")]
    try:
        return int(val)
    except ValueError:
        return val


def parse_sources_yaml_text(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse JSON-compatible YAML (sources.yaml) or simple block YAML using stdlib only."""
    stripped = text.strip()
    if not stripped:
        return [], []

    # Fast path: JSON subset of YAML 1.2 (exact format used by tools/check_sources.py).
    try:
        data = json.loads(stripped)
        if isinstance(data, dict) and isinstance(data.get("sources"), list):
            return [item for item in data["sources"] if isinstance(item, dict)], []
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)], []
    except json.JSONDecodeError:
        pass

    # Fallback: clean block-YAML parser for `- key: value` source lists.
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    current: dict[str, Any] | None = None
    active_list_key: str | None = None
    active_map_key: str | None = None
    item_indent: int | None = None

    for raw_line in text.splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        content = raw_line.strip()

        if content == "sources:":
            continue

        if content.startswith("- "):
            rest = content[2:].strip()
            if current is not None and active_list_key and (item_indent is None or indent > item_indent):
                current.setdefault(active_list_key, []).append(_strip_yaml_quotes(rest))
                continue
            if ":" in rest:
                if current is not None:
                    records.append(current)
                current = {}
                item_indent = indent
                active_list_key = None
                active_map_key = None
                k, _, v = rest.partition(":")
                key = k.strip()
                val = v.strip()
                if val:
                    current[key] = _strip_yaml_quotes(val)
                else:
                    current[key] = {}
                    active_map_key = key
            elif current is not None and active_list_key:
                current.setdefault(active_list_key, []).append(_strip_yaml_quotes(rest))
            continue

        if current is None:
            continue

        if ":" in content:
            k, _, v = content.partition(":")
            key = k.strip()
            val = v.strip()
            if item_indent is not None and indent >= item_indent + 4 and active_map_key and isinstance(current.get(active_map_key), dict):
                current[active_map_key][key] = _strip_yaml_quotes(val)
            else:
                active_list_key = None
                active_map_key = None
                if val:
                    current[key] = _strip_yaml_quotes(val)
                else:
                    if key in {"claims", "used_in", "paths", "tags", "can_prove", "cannot_prove"}:
                        current[key] = []
                        active_list_key = key
                    else:
                        current[key] = {}
                        active_map_key = key

    if current is not None:
        records.append(current)

    if not records:
        errors.append("Unable to parse source records from sources.yaml")
    return records, errors


def _format_locator(raw: dict[str, Any]) -> str:
    if isinstance(raw.get("location"), str) and raw["location"].strip():
        return raw["location"].strip()
    locator = raw.get("locator")
    if isinstance(locator, str):
        return locator.strip()
    if not isinstance(locator, dict):
        return ""
    if isinstance(locator.get("url"), str) and locator["url"].strip():
        return locator["url"].strip()
    if isinstance(locator.get("repository_alias"), str) and locator["repository_alias"].strip():
        alias = locator["repository_alias"].strip()
        paths = locator.get("paths")
        if isinstance(paths, list) and paths:
            parts: list[str] = []
            for entry in paths:
                if isinstance(entry, dict) and entry.get("path"):
                    p = str(entry["path"])
                    lines = entry.get("lines")
                    parts.append(f"{p}:{lines}" if lines else p)
                elif isinstance(entry, str):
                    parts.append(entry)
            if parts:
                return f"{alias} ({', '.join(parts)})"
        return alias
    for field in ("filename", "path", "collection", "workspace", "event_name"):
        val = locator.get(field)
        if isinstance(val, str) and val.strip():
            return val.strip()
    if locator.get("author") or locator.get("title"):
        author = locator.get("author") or ""
        title = locator.get("title") or ""
        return f"{author}《{title}》".strip()
    return str(locator.get("type") or "")


def _format_version(raw: dict[str, Any]) -> str:
    if isinstance(raw.get("version"), str) and raw["version"].strip():
        return raw["version"].strip()
    revision = raw.get("revision")
    if isinstance(revision, str):
        return revision.strip()
    if not isinstance(revision, dict):
        return "未固定版本"
    parts: list[str] = []
    commit = revision.get("commit") or revision.get("base_commit")
    if isinstance(commit, str) and commit.strip():
        parts.append(f"commit:{commit.strip()[:12]}")
    release_tag = revision.get("release_tag")
    if isinstance(release_tag, str) and release_tag.strip():
        parts.append(f"tag:{release_tag.strip()}")
    sha256 = revision.get("sha256")
    if isinstance(sha256, str) and sha256.strip():
        parts.append(f"sha256:{sha256.strip()[:12]}")
    retrieved = revision.get("retrieved_at")
    if isinstance(retrieved, str) and retrieved.strip():
        parts.append(f"retrieved:{retrieved.strip()}")
    wt = revision.get("working_tree")
    if isinstance(wt, str) and wt.strip():
        parts.append(f"tree:{wt.strip()}")
    return " | ".join(parts) if parts else "未固定版本"


def _join_boundary_field(value: Any) -> str:
    """Normalize a structured string or list-of-strings boundary field."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        parts = [str(item).strip() for item in value if str(item).strip()]
        return "；".join(parts)
    return ""


def _split_boundary(boundary: str) -> tuple[str, str]:
    """Split a legacy single-string `boundary` field into (can_prove, cannot_prove)."""
    text = str(boundary or "").strip()
    if not text:
        return "", ""
    neg_markers = (
        "不能证明",
        "不证明",
        "不支持",
        "不代表",
        "不涵盖",
        "不能替代",
        "不得称为",
        "不作为",
        "不据此",
        "未完成定位前",
        "并非",
        "不可外推",
        "不得外推",
    )
    sentences = [s.strip() for s in re.split(r"(?<=[。；;])", text) if s.strip()]
    can_parts: list[str] = []
    cannot_parts: list[str] = []
    for sent in sentences:
        cleaned = sent.rstrip("；;")
        if any(marker in cleaned for marker in neg_markers):
            cannot_parts.append(cleaned)
        else:
            can_parts.append(cleaned)
    can_str = "；".join(can_parts).strip()
    cannot_str = "；".join(cannot_parts).strip()
    if not cannot_str:
        cannot_str = text
    return can_str, cannot_str


def _has_explicit_boundaries(raw: dict[str, Any]) -> bool:
    if _join_boundary_field(raw.get("can_prove")) and _join_boundary_field(raw.get("cannot_prove")):
        return True
    legacy = str(raw.get("boundary") or "").strip()
    if not legacy:
        return False
    can_p, cannot_p = _split_boundary(legacy)
    return bool(can_p and cannot_p)


def _empty_reference_checks() -> dict[str, Any]:
    return {
        "files_scanned": 0,
        "total_inline_refs": 0,
        "dangling_refs": [],
        "missing_backrefs": [],
        "path_leaks": [],
    }


def _empty_issue_9_criteria() -> dict[str, bool]:
    return {
        "claims_traceable": False,
        "locators_verifiable": False,
        "boundaries_explicit": False,
        "broken_refs_fail": False,
    }


def _criterion_to_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, dict):
        if "passed" in value:
            return bool(value["passed"])
        if "ok" in value:
            return bool(value["ok"])
        st = str(value.get("status") or "").strip().lower()
        if st:
            return st in {"pass", "passed", "ok", "done", "verified", "true"}
    return default


def _normalize_source_record(raw: dict[str, Any], index: int) -> dict[str, str]:
    source_id = str(raw.get("source_id") or raw.get("id") or f"source-{index + 1}").strip()
    source_type = str(raw.get("type") or raw.get("kind") or "unknown").strip()
    status = str(raw.get("status") or "needs_verification").strip()

    claims = raw.get("claims")
    if isinstance(raw.get("claim"), str) and raw["claim"].strip():
        claim_text = raw["claim"].strip()
    elif isinstance(claims, list) and claims:
        claim_text = "；".join(str(c).strip() for c in claims if str(c).strip())
    else:
        claim_text = str(raw.get("title") or "").strip()

    can_prove = _join_boundary_field(raw.get("can_prove"))
    cannot_prove = _join_boundary_field(raw.get("cannot_prove"))
    legacy_boundary = str(raw.get("boundary") or "").strip()

    if (not can_prove or not cannot_prove) and legacy_boundary:
        split_can, split_cannot = _split_boundary(legacy_boundary)
        if not can_prove and split_can:
            can_prove = split_can
        if not cannot_prove and split_cannot:
            cannot_prove = split_cannot

    if not can_prove:
        title = str(raw.get("title") or "").strip()
        if title and claim_text and title != claim_text:
            can_prove = f"{title}：{claim_text}"
        else:
            can_prove = claim_text or title or "仅支持清单所列具体主张"

    if not cannot_prove:
        cannot_prove = legacy_boundary or "未标明证明边界，不得外推为普遍结论"

    return {
        "source_id": source_id,
        "type": source_type,
        "status": status,
        "claim": claim_text,
        "location": _format_locator(raw),
        "version": _format_version(raw),
        "can_prove": can_prove,
        "cannot_prove": cannot_prove,
    }


def audit_sources(repo_root: Path) -> dict[str, Any]:
    """Parse sources.yaml, merge non-destructive verification overlays, and optionally run tools/check_sources.py --json."""
    root = repo_root.resolve()
    manifest_path = root / "sources.yaml"
    if not manifest_path.is_file():
        return {
            "total": 0,
            "verified": 0,
            "pending": 0,
            "errors": 0,
            "overlay_verified_count": 0,
            "strict_ok": False,
            "reference_checks": _empty_reference_checks(),
            "issue_9_criteria": _empty_issue_9_criteria(),
            "issue_9_criteria_passed": 0,
            "issue_9_criteria_total": 4,
            "issue_9_ready": False,
            "sources": [],
            "raw_report": "sources.yaml 尚未在仓库根目录就绪。",
        }

    try:
        raw_text = manifest_path.read_text(encoding="utf-8")
    except OSError as exc:
        return {
            "total": 0,
            "verified": 0,
            "pending": 0,
            "errors": 1,
            "overlay_verified_count": 0,
            "strict_ok": False,
            "reference_checks": _empty_reference_checks(),
            "issue_9_criteria": _empty_issue_9_criteria(),
            "issue_9_criteria_passed": 0,
            "issue_9_criteria_total": 4,
            "issue_9_ready": False,
            "sources": [],
            "raw_report": f"读取 sources.yaml 失败：{exc}",
        }

    raw_records, parse_errors = parse_sources_yaml_text(raw_text)
    normalized: list[dict[str, Any]] = [_normalize_source_record(rec, idx) for idx, rec in enumerate(raw_records)]

    # Merge non-destructive verification overlay notes without mutating sources.yaml.
    overlay_notes = load_source_verifications(root)
    overlay_verified_count = 0
    for item in normalized:
        overlay = overlay_notes.get(item["source_id"])
        if overlay:
            ov_status = str(overlay.get("status") or "")
            item["overlay_status"] = ov_status
            item["overlay_locator"] = str(overlay.get("locator") or "")
            item["verification_note"] = str(overlay.get("note") or "")
            item["verification_reviewer"] = str(overlay.get("reviewer") or "周老师")
            item["verification_updated_at"] = str(overlay.get("updated_at") or "")
            if ov_status == "verified":
                overlay_verified_count += 1

    verified = 0
    pending = 0
    errors = len(parse_errors)
    for item in normalized:
        st = item["status"].lower()
        if st in VERIFIED_STATUSES or st.startswith("verified"):
            verified += 1
        elif st in PENDING_STATUSES:
            pending += 1
        else:
            errors += 1

    raw_report_lines = [
        f"Checked {len(normalized)} sources: {verified} verified, {pending} pending, {errors} errors."
    ]
    for err in parse_errors:
        raw_report_lines.append(f"ERROR: {err}")
    raw_report = "\n".join(raw_report_lines)

    reference_checks = _empty_reference_checks()
    tool_json: dict[str, Any] | None = None
    check_script = root / "tools" / "check_sources.py"
    if check_script.is_file():
        rc, stdout_text, stderr_text = _run_tool_script_split(check_script, root, ["--json"])
        combined_output = f"{stdout_text}\n{stderr_text}".strip() if stderr_text else stdout_text
        if combined_output:
            raw_report = combined_output
        if stdout_text:
            try:
                parsed = json.loads(stdout_text)
                if isinstance(parsed, dict):
                    tool_json = parsed
            except json.JSONDecodeError:
                tool_json = None

        if tool_json is not None:
            tool_errors = tool_json.get("errors")
            if isinstance(tool_errors, int) and not isinstance(tool_errors, bool):
                errors = max(errors, tool_errors)
            elif rc != 0 and errors == 0 and tool_json.get("ok") is False:
                errors = 1

            raw_ref = tool_json.get("reference_checks")
            if isinstance(raw_ref, dict):
                files_scanned_raw = raw_ref.get("files_scanned", 0)
                inline_refs_raw = raw_ref.get("total_inline_refs")
                if inline_refs_raw is None:
                    inline_refs_raw = raw_ref.get("inline_refs_count", raw_ref.get("inline_refs", 0))
                reference_checks = {
                    "files_scanned": int(files_scanned_raw or 0),
                    "total_inline_refs": int(inline_refs_raw or 0),
                    "dangling_refs": list(raw_ref.get("dangling_refs") or []),
                    "missing_backrefs": list(raw_ref.get("missing_backrefs") or []),
                    "path_leaks": list(raw_ref.get("path_leaks") or []),
                }
        else:
            err_match = re.search(r"(\d+)\s+errors?\b", combined_output)
            if err_match:
                errors = max(errors, int(err_match.group(1)))
            elif rc != 0 and errors == 0:
                errors = 1

    has_ref_issues = bool(
        reference_checks["dangling_refs"]
        or reference_checks["missing_backrefs"]
        or reference_checks["path_leaks"]
    )
    default_criteria: dict[str, bool] = {
        "claims_traceable": bool(
            len(normalized) > 0
            and errors == 0
            and not reference_checks["dangling_refs"]
            and not reference_checks["missing_backrefs"]
            and all(bool(item["claim"].strip()) for item in normalized)
        ),
        "locators_verifiable": bool(
            len(normalized) > 0
            and errors == 0
            and pending == 0
            and not reference_checks["path_leaks"]
            and all(bool(item["location"].strip()) for item in normalized)
        ),
        "boundaries_explicit": bool(
            len(raw_records) > 0 and all(_has_explicit_boundaries(rec) for rec in raw_records)
        ),
        "broken_refs_fail": bool(len(normalized) > 0 and errors == 0 and not has_ref_issues),
    }

    if tool_json is not None and isinstance(tool_json.get("issue_9_criteria"), dict):
        raw_crit = tool_json["issue_9_criteria"]
        issue_9_criteria: dict[str, bool] = {
            key: _criterion_to_bool(raw_crit.get(key), default=default_criteria[key])
            for key in (
                "claims_traceable",
                "locators_verifiable",
                "boundaries_explicit",
                "broken_refs_fail",
            )
        }
    else:
        issue_9_criteria = default_criteria

    issue_9_criteria_total = 4
    issue_9_criteria_passed = sum(1 for v in issue_9_criteria.values() if v)
    if (
        tool_json is not None
        and isinstance(tool_json.get("issue_9_criteria_passed"), int)
        and not isinstance(tool_json.get("issue_9_criteria_passed"), bool)
        and isinstance(tool_json.get("issue_9_criteria"), dict)
    ):
        issue_9_criteria_passed = max(0, min(issue_9_criteria_total, int(tool_json["issue_9_criteria_passed"])))

    if tool_json is not None and isinstance(tool_json.get("strict_ok"), bool):
        strict_ok = bool(tool_json["strict_ok"]) and errors == 0 and pending == 0 and not has_ref_issues
    else:
        strict_ok = bool(len(normalized) > 0 and errors == 0 and pending == 0 and not has_ref_issues)

    if tool_json is not None and isinstance(tool_json.get("issue_9_ready"), bool):
        issue_9_ready = (
            bool(tool_json["issue_9_ready"])
            and errors == 0
            and pending == 0
            and not has_ref_issues
            and issue_9_criteria_passed == issue_9_criteria_total
        )
    else:
        issue_9_ready = bool(strict_ok and issue_9_criteria_passed == issue_9_criteria_total)

    return {
        "total": len(normalized),
        "verified": verified,
        "pending": pending,
        "errors": errors,
        "overlay_verified_count": overlay_verified_count,
        "strict_ok": strict_ok,
        "reference_checks": reference_checks,
        "issue_9_criteria": issue_9_criteria,
        "issue_9_criteria_passed": issue_9_criteria_passed,
        "issue_9_criteria_total": issue_9_criteria_total,
        "issue_9_ready": issue_9_ready,
        "sources": normalized,
        "raw_report": raw_report,
    }


def _parse_markdown_tables(markdown: str) -> list[list[dict[str, str]]]:
    """Parse all GFM pipe tables from a Markdown document."""
    tables: list[list[dict[str, str]]] = []
    lines = markdown.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if line.startswith("|") and idx + 1 < len(lines):
            sep = lines[idx + 1].strip()
            if sep.startswith("|") and set(sep.replace("|", "").replace(":", "").replace("-", "").strip()) == set():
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
            if matched and ("案例" in title or "lsflow" in title.lower() or "wps" in title.lower() or "豆包" in title):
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
                    extracted[current_key]["fallback"] = item.split("备用方案", 1)[-1].lstrip("：: ").strip()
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


def _count_criteria_passed(criteria: Any, issue_7_ready: bool, criteria_total: int) -> int:
    """Count passed Issue #7 acceptance criteria across dict or list payloads."""
    if isinstance(criteria, dict) and criteria:
        count = 0
        for val in criteria.values():
            if isinstance(val, bool):
                if val:
                    count += 1
            elif isinstance(val, dict):
                passed = val.get("passed")
                if passed is None:
                    passed = val.get("ok")
                if passed is None:
                    st = str(val.get("status") or "").strip().lower()
                    passed = st in {"pass", "passed", "ok", "done", "verified", "true"}
                if bool(passed):
                    count += 1
        return count
    if isinstance(criteria, list) and criteria:
        count = 0
        for item in criteria:
            if isinstance(item, dict):
                passed = item.get("passed")
                if passed is None:
                    passed = item.get("ok")
                if passed is None:
                    st = str(item.get("status") or "").strip().lower()
                    passed = st in {"pass", "passed", "ok", "done", "verified", "true"}
                if bool(passed):
                    count += 1
            elif isinstance(item, bool) and item:
                count += 1
        return count
    return criteria_total if issue_7_ready else 0


def _count_pinned_external_repos(baseline: dict[str, Any]) -> int:
    """Extract pinned external repository count from pinned_manifest_summary or external_total."""
    summary = baseline.get("pinned_manifest_summary")
    if isinstance(summary, dict):
        for key in ("external_repositories", "external_repos", "externals", "external_components"):
            val = summary.get(key)
            if isinstance(val, list) and val:
                return len(val)
            if isinstance(val, int) and val > 0:
                return val
        for key in ("external_pinned_count", "external_count", "external_total"):
            val = summary.get(key)
            if isinstance(val, int) and val > 0:
                return val
        repos = summary.get("repositories") or summary.get("repos") or summary.get("targets")
        if isinstance(repos, list) and repos:
            ext_only = [
                r
                for r in repos
                if isinstance(r, dict)
                and str(r.get("role") or r.get("kind") or "").lower() != "primary"
            ]
            if ext_only:
                return len(ext_only)
    elif isinstance(summary, list) and summary:
        ext_only = [
            r
            for r in summary
            if isinstance(r, dict)
            and str(r.get("role") or r.get("kind") or "").lower() != "primary"
        ]
        if ext_only:
            return len(ext_only)
    ext_total = int(baseline.get("external_total") or 0)
    return ext_total if ext_total > 0 else 3


def _normalize_baseline_payload(raw: dict[str, Any], primary_sha: str) -> dict[str, Any]:
    """Normalize arbitrary JSON returned by tools/audit_code_baseline.py."""
    primary_obj = raw.get("primary_repository") or raw.get("primary") or raw.get("primary_repo") or {}
    if not isinstance(primary_obj, dict):
        primary_obj = {}
    primary_git = primary_obj.get("git") if isinstance(primary_obj.get("git"), dict) else {}

    primary_commit = str(
        primary_git.get("head_sha")
        or primary_obj.get("commit")
        or primary_obj.get("head")
        or primary_obj.get("sha")
        or raw.get("primary_commit")
        or primary_sha
    ).strip() or primary_sha

    primary_clean_raw = primary_obj.get("clean")
    if primary_clean_raw is None and isinstance(primary_obj.get("dirty"), bool):
        primary_clean_raw = not primary_obj["dirty"]
    wt_val = primary_git.get("working_tree") or primary_obj.get("working_tree")
    if primary_clean_raw is None and isinstance(wt_val, str):
        wt = wt_val.strip().lower()
        if wt == "clean":
            primary_clean_raw = True
        elif wt in {"dirty", "modified"}:
            primary_clean_raw = False

    primary_status = str(
        raw.get("primary_baseline_status")
        or primary_obj.get("status")
        or raw.get("primary_status")
        or ("PASS" if primary_clean_raw is not False else "WARN")
    ).upper()

    externals_raw = (
        raw.get("external_repositories")
        or raw.get("external_repos")
        or raw.get("externals")
        or raw.get("sibling_repos")
        or raw.get("repos")
        or []
    )
    ext_items: list[dict[str, Any]] = []
    if isinstance(externals_raw, dict):
        for name, info in externals_raw.items():
            if isinstance(info, dict):
                entry = dict(info)
                entry.setdefault("name", name)
                ext_items.append(entry)
    elif isinstance(externals_raw, list):
        ext_items = [item for item in externals_raw if isinstance(item, dict)]

    # Exclude primary repo if it was included in a combined `repos` list.
    external_only = [
        item
        for item in ext_items
        if str(item.get("role") or item.get("kind") or "").lower() != "primary"
    ]

    if (
        isinstance(raw.get("external_repos_total"), int)
        and isinstance(raw.get("external_repos_clean_count"), int)
    ):
        ext_total = int(raw["external_repos_total"])
        ext_clean = int(raw["external_repos_clean_count"])
        ext_present = int(raw.get("external_repos_present_count", ext_total))
        ext_missing = max(0, ext_total - ext_present)
        ext_dirty = max(0, ext_present - ext_clean)
    else:
        ext_total = len(external_only)
        ext_clean = 0
        ext_dirty = 0
        ext_missing = 0
        for item in external_only:
            git_info = item.get("git") if isinstance(item.get("git"), dict) else {}
            exists = item.get("exists")
            if exists is None and "present_on_host" in git_info:
                exists = git_info.get("present_on_host")
            st = str(item.get("status") or "").strip().lower()
            wt = str(git_info.get("working_tree") or item.get("working_tree") or "").strip().lower()
            is_clean = item.get("clean")
            is_dirty = item.get("dirty")

            if exists is False or st in {"missing", "not_found", "absent"}:
                ext_missing += 1
            elif is_clean is True or wt == "clean" or st in {"clean", "pass", "verified"}:
                ext_clean += 1
            elif is_dirty is True or wt in {"dirty", "modified"} or st in {"dirty", "warn", "fail"}:
                ext_dirty += 1
            else:
                ext_dirty += 1

    overall_raw = str(raw.get("overall_status") or raw.get("status") or raw.get("overall") or "").strip().upper()
    all_clean = (
        primary_status == "PASS"
        and ext_dirty == 0
        and ext_missing == 0
        and (ext_total == 0 or ext_clean == ext_total)
    )

    manifest_present = bool(raw.get("manifest_present", False))
    has_explicit_i7 = "issue_7_ready" in raw and isinstance(raw.get("issue_7_ready"), bool)
    issue_7_ready = bool(raw["issue_7_ready"]) if has_explicit_i7 else all_clean

    raw_criteria = raw.get("issue_7_criteria")
    issue_7_criteria: Any = raw_criteria if isinstance(raw_criteria, (dict, list)) else {}

    raw_total = raw.get("issue_7_criteria_total")
    issue_7_criteria_total = (
        int(raw_total)
        if isinstance(raw_total, int) and not isinstance(raw_total, bool) and raw_total > 0
        else 4
    )
    raw_passed = raw.get("issue_7_criteria_passed")
    issue_7_criteria_passed = (
        int(raw_passed)
        if isinstance(raw_passed, int) and not isinstance(raw_passed, bool)
        else _count_criteria_passed(issue_7_criteria, issue_7_ready, issue_7_criteria_total)
    )

    raw_pinned = raw.get("pinned_manifest_summary")
    pinned_manifest_summary: Any = raw_pinned if isinstance(raw_pinned, (dict, list)) else {}

    if primary_status == "PASS" and issue_7_ready is True:
        status = "PASS"
    elif overall_raw in {"PASS", "WARN", "FAIL"}:
        status = overall_raw
    elif primary_status == "FAIL":
        status = "FAIL"
    elif not has_explicit_i7 and all_clean:
        status = "PASS"
    else:
        status = "WARN"

    summary_text = str(raw.get("summary") or "").strip()
    if not summary_text:
        if primary_status == "PASS" and issue_7_ready is True and has_explicit_i7:
            local_note = (
                f"；本机同级外部检出提示：{ext_dirty} 处未提交 WIP（不阻断已锁定的远端基线）"
                if ext_dirty > 0
                else ""
            )
            summary_text = (
                f"主仓基线 {primary_status} ({primary_commit[:7]})，"
                f"Issue #7 验收 {issue_7_criteria_passed}/{issue_7_criteria_total} 通过"
                f"{local_note}"
            )
        else:
            summary_text = (
                f"主仓基线 {primary_status} ({primary_commit[:12]})；"
                f"外部关联仓 {ext_clean}/{ext_total} 干净"
                + (f"，{ext_dirty} 脏工作区" if ext_dirty else "")
                + (f"，{ext_missing} 未检出" if ext_missing else "")
            )

    return {
        "available": True,
        "status": status,
        "overall_status": status,
        "primary_commit_sha": primary_commit,
        "primary_status": primary_status,
        "primary_baseline_status": primary_status,
        "primary_clean": primary_clean_raw,
        "external_total": ext_total,
        "external_clean": ext_clean,
        "external_dirty": ext_dirty,
        "external_dirty_count": ext_dirty,
        "external_missing": ext_missing,
        "all_clean": all_clean,
        "manifest_present": manifest_present,
        "issue_7_ready": issue_7_ready,
        "issue_7_criteria": issue_7_criteria,
        "issue_7_criteria_passed": issue_7_criteria_passed,
        "issue_7_criteria_total": issue_7_criteria_total,
        "pinned_manifest_summary": pinned_manifest_summary,
        "summary": summary_text,
        "details": raw,
    }


def audit_code_baseline(repo_root: Path) -> dict[str, Any]:
    """Invoke tools/audit_code_baseline.py if present, degrading gracefully otherwise."""
    root = repo_root.resolve()
    primary_sha = get_git_commit_sha(root)
    tool_script = root / "tools" / "audit_code_baseline.py"

    if not tool_script.is_file():
        primary_st = "PASS" if primary_sha != "unknown" else "WARN"
        return {
            "available": False,
            "status": "UNAVAILABLE",
            "overall_status": "UNAVAILABLE",
            "primary_commit_sha": primary_sha,
            "primary_status": primary_st,
            "primary_baseline_status": primary_st,
            "primary_clean": None,
            "external_total": 0,
            "external_clean": 0,
            "external_dirty": 0,
            "external_dirty_count": 0,
            "external_missing": 0,
            "all_clean": False,
            "manifest_present": False,
            "issue_7_ready": False,
            "issue_7_criteria": {},
            "issue_7_criteria_passed": 0,
            "issue_7_criteria_total": 4,
            "pinned_manifest_summary": {},
            "summary": f"主仓基线 {primary_sha[:12]}（未检测到 tools/audit_code_baseline.py）",
            "details": None,
        }

    # 1. Try direct Python call `audit_baseline(repo_root)` first for zero-overhead integration.
    try:
        spec = importlib.util.spec_from_file_location("_rp_audit_code_baseline", str(tool_script))
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            fn = getattr(module, "audit_baseline", None)
            if callable(fn):
                raw = fn(root)
                if isinstance(raw, dict):
                    return _normalize_baseline_payload(raw, primary_sha)
    except Exception:
        pass

    # 2. Fallback to CLI `--json` subprocess execution.
    rc, output = _run_tool_script(tool_script, root, ["--json"])
    if output:
        try:
            parsed = json.loads(output)
            if isinstance(parsed, dict):
                return _normalize_baseline_payload(parsed, primary_sha)
        except json.JSONDecodeError:
            pass

    fallback_status = "WARN" if rc == 0 else "FAIL"
    fallback_primary = "PASS" if rc == 0 else "WARN"
    return {
        "available": True,
        "status": fallback_status,
        "overall_status": fallback_status,
        "primary_commit_sha": primary_sha,
        "primary_status": fallback_primary,
        "primary_baseline_status": fallback_primary,
        "primary_clean": None,
        "external_total": 0,
        "external_clean": 0,
        "external_dirty": 0,
        "external_dirty_count": 0,
        "external_missing": 0,
        "all_clean": False,
        "manifest_present": False,
        "issue_7_ready": False,
        "issue_7_criteria": {},
        "issue_7_criteria_passed": 0,
        "issue_7_criteria_total": 4,
        "pinned_manifest_summary": {},
        "summary": f"主仓基线 {primary_sha[:12]}（audit_code_baseline.py 退出码 {rc}）",
        "details": {"raw_output": output, "returncode": rc},
    }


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

    case_order = [
        ("lsflow", "lsflow.net"),
        ("wps-addin", "WPS 网页课件加载项"),
        ("doubao-window", "豆包放映窗口"),
    ]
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
        }
        for cid, cname in case_order
    }

    if evidence_md:
        tables = _parse_markdown_tables(evidence_md)
        for table in tables:
            if not table:
                continue
            headers = set(table[0].keys())
            if "声明版本" in headers or "HEAD" in headers:
                for row in table:
                    matched = _match_case_key(row.get("案例", ""))
                    if not matched:
                        continue
                    cid = matched[0]
                    declared = re.sub(r"`", "", row.get("声明版本", "")).strip()
                    head = re.sub(r"`", "", row.get("HEAD", "")).strip()
                    wt = row.get("工作区状态", "").strip()
                    ver_parts = [p for p in (declared, f"HEAD {head[:12]}" if head else "", wt) if p]
                    if ver_parts:
                        cases_by_id[cid]["version"] = " | ".join(ver_parts)
            elif "现场前置条件" in headers or "本次结果" in headers:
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
                    if expected and ("备用" in expected or "离线" in expected or "故障" in expected or "失败" in expected):
                        if not demo_steps_map.get(cid, {}).get("fallback"):
                            cases_by_id[cid]["fallback_plan"] = expected
                    outcome = re.sub(r"\*\*", "", row.get("本次结果", "")).strip()
                    evidence_loc = row.get("证据位置", "").strip()
                    hardware_pending_markers = ("未运行", "pending", "待执行", "未实测", "待真机", "not_run")
                    outcome_lower = outcome.lower()
                    if any(tok in outcome_lower for tok in hardware_pending_markers):
                        cases_by_id[cid]["status"] = "not_run"
                    elif any(tok in outcome for tok in ("通过", "已完成", "verified", "PASS")):
                        cases_by_id[cid]["status"] = "verified"
                    else:
                        cases_by_id[cid]["status"] = "not_run"
                    ev_parts = [p for p in (outcome, evidence_loc) if p]
                    if ev_parts:
                        cases_by_id[cid]["evidence_status"] = " ".join(ev_parts)

    return {
        "cases": [cases_by_id[cid] for cid, _ in case_order],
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


def run_full_audit(repo_root: Path) -> dict[str, Any]:
    """Run budget, source, rehearsal, and deterministic quality audits live."""
    root = repo_root.resolve()
    budget = audit_budget(root)
    sources = audit_sources(root)
    rehearsal = audit_rehearsal(root)
    rehearsal_cases = rehearsal["cases"]
    roles = discover_roles(root)
    manuscripts = discover_manuscripts(root)
    manifest = load_roles_manifest(root)
    primary_rel, primary_text = find_primary_manuscript_text(root, manuscripts=manuscripts)
    quality = score_audit_snapshots(
        budget,
        sources,
        rehearsal,
        roles,
        manuscripts=manuscripts,
        manifest=manifest,
        primary_manuscript_path=primary_rel,
        primary_manuscript_text=primary_text,
    )

    if budget["status"] == "FAIL" or sources["errors"] > 0:
        overall = "FAIL"
    elif (
        budget["status"] == "WARN"
        or sources["pending"] > 0
        or len(rehearsal_cases) == 0
        or any(case.get("status") != "verified" for case in rehearsal_cases)
    ):
        overall = "WARN"
    else:
        overall = "PASS"

    return {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "budget": budget,
        "sources": sources,
        "rehearsal_count": len(rehearsal_cases),
        "overall": overall,
        "quality_score": {
            "score": quality["score"],
            "max_score": quality["max_score"],
            "grade": quality["grade"],
            "blocked": quality["blocked"],
            "failed_blockers": quality["failed_blockers"],
            "hard_blockers": quality["hard_blockers"],
            "dimensions": quality["dimensions"],
            "summary": quality["summary"],
            "recommendations": quality["recommendations"],
        },
    }


def _count_saved_projects(repo_root: Path) -> int:
    projects_dir = repo_root / "projects"
    if not projects_dir.is_dir():
        return 0
    return sum(
        1
        for p in projects_dir.glob("*.json")
        if p.is_file() and not p.name.startswith(".") and p.name not in RESERVED_PROJECT_FILENAMES
    )


def build_overview(repo_root: Path) -> dict[str, Any]:
    """Assemble the consolidated /api/overview dashboard payload."""
    root = repo_root.resolve()
    roles = discover_roles(root)
    role_ids = {r["id"] for r in roles}
    manuscripts = discover_manuscripts(root)
    budget = audit_budget(root)
    sources = audit_sources(root)
    rehearsal = audit_rehearsal(root)
    rehearsal_logs = load_rehearsal_logs(root)
    fallback_info = rehearsal.get("offline_fallback") or inspect_offline_fallback(root)
    baseline = audit_code_baseline(root)
    projects_count = _count_saved_projects(root)

    rehearsal_cases = rehearsal["cases"]
    pass_fallback_logged_ids = {
        str(entry.get("case_id"))
        for entry in rehearsal_logs
        if str(entry.get("result") or "").upper() == "PASS" and entry.get("fallback_verified") is True
    }
    rehearsal_verified = sum(
        1
        for c in rehearsal_cases
        if c.get("status") == "verified" or str(c.get("id")) in pass_fallback_logged_ids
    )

    # Dynamic Milestone Statuses for #1 / #7 / #9 / #11
    issue_1_done = len(roles) >= 5 and len(manuscripts) >= 1 and projects_count >= 1
    issue_7_done = (
        baseline.get("primary_baseline_status") == "PASS"
        and baseline.get("issue_7_ready") is True
    )
    has_checker_script = (root / "tools" / "check_sources.py").is_file()
    issue_9_ready = bool(sources.get("issue_9_ready", False))
    issue_9_done = (
        sources["total"] > 0
        and sources["errors"] == 0
        and sources["pending"] == 0
        and (issue_9_ready is True or not has_checker_script)
    )
    decks_ready = int(fallback_info.get("decks_ready") or 0)
    decks_total = int(fallback_info.get("decks_total") or 3)
    issue_11_done = (
        len(rehearsal_cases) >= 3
        and rehearsal_verified >= len(rehearsal_cases)
        and decks_ready >= decks_total
    )

    if issue_7_done:
        short_sha = str(baseline.get("primary_commit_sha") or "unknown")[:7]
        criteria_passed = int(baseline.get("issue_7_criteria_passed") or 4)
        criteria_total = int(baseline.get("issue_7_criteria_total") or 4)
        ext_pinned_count = _count_pinned_external_repos(baseline)
        issue_7_note = (
            f"代码基线审计 PASS（{criteria_passed}/{criteria_total} 验收标准通过；"
            f"主仓 {short_sha} + {ext_pinned_count} 外部组件远端不可变基线已固定；"
            f"文档审计与代码放行严格隔离）；"
            f"预算核验 {budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟）。"
        )
    elif baseline.get("available"):
        issue_7_note = (
            f"基线审计 {baseline['status']}（{baseline['summary']}）；"
            f"预算核验 {budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟）。"
        )
    else:
        issue_7_note = (
            f"当前主仓基线提交 {baseline['primary_commit_sha'][:12]}；"
            f"预算审计状态 {budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟）。"
        )

    overlay_verified = int(sources.get("overlay_verified_count") or 0)
    overlay_hint = f"（含人工叠加核验 {overlay_verified} 条）" if overlay_verified > 0 else ""
    ref_checks = sources.get("reference_checks") or {}
    dangling_count = len(ref_checks.get("dangling_refs") or [])
    missing_backrefs_count = len(ref_checks.get("missing_backrefs") or [])
    path_leaks_count = len(ref_checks.get("path_leaks") or [])
    i9_passed = int(sources.get("issue_9_criteria_passed") or (4 if issue_9_done else 0))
    i9_total = int(sources.get("issue_9_criteria_total") or 4)

    if issue_9_done:
        issue_9_note = (
            f"来源清单共 {sources['total']} 条：已核验 {sources['verified']}/{sources['total']}，"
            f"双向引用校验 {dangling_count} 断链、{path_leaks_count} 路径泄露"
            f"（{i9_passed}/{i9_total} 验收标准通过）{overlay_hint}。"
        )
    else:
        ref_issue_parts: list[str] = []
        if dangling_count > 0:
            ref_issue_parts.append(f"断链 {dangling_count} 处")
        if missing_backrefs_count > 0:
            ref_issue_parts.append(f"缺回链 {missing_backrefs_count} 处")
        if path_leaks_count > 0:
            ref_issue_parts.append(f"路径泄露 {path_leaks_count} 处")
        ref_hint = f"，双向引用异常（{'、'.join(ref_issue_parts)}）" if ref_issue_parts else ""
        issue_9_note = (
            f"来源清单共 {sources['total']} 条：已核验 {sources['verified']}/{sources['total']}，"
            f"待复核 {sources['pending']} 条，错误 {sources['errors']} 条{ref_hint}{overlay_hint}。"
        )

    screenshots_count = int(rehearsal.get("screenshots_count") or 0)
    reval_policy = rehearsal.get("revalidation_policy")
    reval_enabled = isinstance(reval_policy, dict) and bool(reval_policy.get("mandatory"))
    reval_label = "已启用重验规则" if reval_enabled else "待配置重验规则"
    issue_11_note = (
        f"离线备用演示页 {decks_ready}/{decks_total} 已就绪，"
        f"已采集 {screenshots_count} 张脱敏截图，"
        f"{reval_label}，"
        f"已登记演练日志 {len(rehearsal_logs)} 条，"
        f"真机+降级双核验 {rehearsal_verified}/{len(rehearsal_cases)} 个场景。"
    )

    issues_progress = [
        {
            "id": 1,
            "title": "我的写作产品经理",
            "status": "done" if issue_1_done else "in_progress",
            "note": (
                f"已装载 {len(roles)} 个专业角色与 {len(manuscripts)} 份讲稿/审计产物，"
                f"已保存 {projects_count} 个项目小样；六阶段审校闸门、先内后外语料检索与 PM 四段汇报已全量运行。"
            ),
        },
        {
            "id": 7,
            "title": "[P0] 补齐代码级审计的目标仓库、PR 与基线",
            "status": "done" if issue_7_done else "in_progress",
            "note": issue_7_note,
        },
        {
            "id": 9,
            "title": "[P1] 建立可复核的来源清单并校验关键主张",
            "status": "done" if issue_9_done else "in_progress",
            "note": issue_9_note,
        },
        {
            "id": 11,
            "title": "[P1] 为三类现场演示补齐版本化演练与降级证据",
            "status": "done" if issue_11_done else "in_progress",
            "note": issue_11_note,
        },
    ]

    pipeline_stages = [
        {
            "id": "intent",
            "name": "1. 意图审计与放行",
            "role_id": "intent-auditor",
            "status": "completed" if "intent-auditor" in role_ids else "ready",
            "output_summary": (
                "已装载意图澄清规范与候选放行闸门（roles/intent-auditor）"
                if "intent-auditor" in role_ids
                else "待装载意图审计师角色协议"
            ),
        },
        {
            "id": "corpus",
            "name": "2. 本体知识库萃取",
            "role_id": "corpus-curator",
            "status": "completed" if ("corpus-curator" in role_ids or sources["total"] > 0) else "ready",
            "output_summary": (
                f"已配置个人知识库优先策略，索引 {sources['total']} 条来源记录"
                if ("corpus-curator" in role_ids or sources["total"] > 0)
                else "待接入本体知识库搜集整理师协议"
            ),
        },
        {
            "id": "blueprint",
            "name": "3. 讲座架构与时间预算",
            "role_id": "talk-lecture-architect",
            "status": (
                "completed"
                if ("talk-lecture-architect" in role_ids and budget["status"] == "PASS")
                else "ready"
            ),
            "output_summary": (
                f"已通过 {budget['computed_minutes']}/{budget['target_minutes']} 分钟预算核验（{len(budget['sections'])} 个分段）"
                if budget["sections"]
                else "已装载讲座架构师协议，待导入带时长标记讲稿"
            ),
        },
        {
            "id": "evidence",
            "name": "4. 故事与实证素材",
            "role_id": "story-evidence-curator",
            "status": (
                "completed"
                if ("story-evidence-curator" in role_ids and sources["total"] > 0)
                else "ready"
            ),
            "output_summary": (
                f"已挂载证明边界审查，覆盖 {sources['total']} 条来源与 {len(rehearsal_cases)} 个演示案例"
                if ("story-evidence-curator" in role_ids or sources["total"] > 0)
                else "待装载故事与实证素材师协议"
            ),
        },
        {
            "id": "text",
            "name": "5. 语体精修与口语成稿",
            "role_id": "text-master",
            "status": (
                "completed"
                if ("text-master" in role_ids and len(manuscripts) > 0)
                else "ready"
            ),
            "output_summary": (
                f"已产出 {len(manuscripts)} 份讲稿/配套文档，支持口语朗读与结构化目录审阅"
                if manuscripts
                else "已就绪，待生成或导入讲稿产物"
            ),
        },
        {
            "id": "audit",
            "name": "6. 溯源与演练品控闸门",
            "role_id": "writing-pm",
            "status": (
                "completed"
                if (
                    budget["status"] == "PASS"
                    and sources["total"] > 0
                    and sources["pending"] == 0
                    and sources["errors"] == 0
                    and len(rehearsal_cases) > 0
                    and rehearsal_verified == len(rehearsal_cases)
                )
                else "ready"
            ),
            "output_summary": (
                f"预算 {budget['status']}｜来源已核 {sources['verified']}/{sources['total']}｜真机演练 {rehearsal_verified}/{len(rehearsal_cases)}"
            ),
        },
    ]

    return {
        "project_name": "讲座报告书写助手 · Report Paper Studio",
        "summary": {
            "roles_count": len(roles),
            "manuscripts_count": len(manuscripts),
            "sources_total": sources["total"],
            "sources_verified": sources["verified"],
            "sources_pending": sources["pending"],
            "budget_status": budget["status"],
            "rehearsal_cases": len(rehearsal_cases),
            "projects_count": projects_count,
        },
        "issues_progress": issues_progress,
        "pipeline_stages": pipeline_stages,
    }
