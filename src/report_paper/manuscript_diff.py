"""Multi-version lecture manuscript comparator (pure stdlib difflib).

Mid-layer module depending only on `roles_registry` and `text_utils` to guarantee
strict Axiom-1 AST acyclicity.
"""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from report_paper.roles_registry import get_manuscript_by_id, is_safe_identifier
from report_paper.text_utils import count_readable_chars

MAX_DIFF_LINES = 400


def _unique_ordered_diff(primary: list[str], other_set: set[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for heading in primary:
        if heading not in other_set and heading not in seen:
            seen.add(heading)
            result.append(heading)
    return result


def _classify_diff_line(line: str) -> dict[str, str]:
    if line.startswith("--- ") or line.startswith("+++ "):
        kind = "meta"
    elif line.startswith("@@"):
        kind = "hunk"
    elif line.startswith("+"):
        kind = "add"
    elif line.startswith("-"):
        kind = "del"
    else:
        kind = "ctx"
    return {"type": kind, "text": line}


def compare_manuscripts(
    repo_root: Path,
    left_id: str,
    right_id: str,
    *,
    max_diff_lines: int = MAX_DIFF_LINES,
) -> dict[str, Any]:
    """Compare two manuscripts by ID and return structural metrics + unified diff."""
    if not isinstance(left_id, str) or not is_safe_identifier(left_id.strip()):
        raise ValueError("Parameter 'left' must be a valid manuscript identifier")
    if not isinstance(right_id, str) or not is_safe_identifier(right_id.strip()):
        raise ValueError("Parameter 'right' must be a valid manuscript identifier")

    left_clean = left_id.strip()
    right_clean = right_id.strip()
    root = repo_root.resolve()

    left_doc = get_manuscript_by_id(root, left_clean)
    if left_doc is None:
        raise FileNotFoundError(f"Manuscript not found: {left_clean}")

    right_doc = get_manuscript_by_id(root, right_clean)
    if right_doc is None:
        raise FileNotFoundError(f"Manuscript not found: {right_clean}")

    left_content = str(left_doc.get("content") or "")
    right_content = str(right_doc.get("content") or "")

    left_lines = left_content.splitlines()
    right_lines = right_content.splitlines()

    left_chars = count_readable_chars(left_content)
    right_chars = count_readable_chars(right_content)

    left_headings = [
        str(h.get("text") or "").strip()
        for h in (left_doc.get("headings") or [])
        if isinstance(h, dict) and str(h.get("text") or "").strip()
    ]
    right_headings = [
        str(h.get("text") or "").strip()
        for h in (right_doc.get("headings") or [])
        if isinstance(h, dict) and str(h.get("text") or "").strip()
    ]

    matcher = difflib.SequenceMatcher(None, left_lines, right_lines)
    similarity_pct = round(matcher.ratio() * 100.0, 2)

    raw_diff = list(
        difflib.unified_diff(
            left_lines,
            right_lines,
            fromfile=str(left_doc.get("path") or left_clean),
            tofile=str(right_doc.get("path") or right_clean),
            lineterm="",
            n=3,
        )
    )

    added_lines = 0
    removed_lines = 0
    classified: list[dict[str, str]] = []
    for line in raw_diff:
        entry = _classify_diff_line(line)
        if entry["type"] == "add":
            added_lines += 1
        elif entry["type"] == "del":
            removed_lines += 1
        classified.append(entry)

    cap = max(1, int(max_diff_lines))
    truncated = len(classified) > cap
    diff_lines = classified[:cap]

    headings_only_in_left = _unique_ordered_diff(left_headings, set(right_headings))
    headings_only_in_right = _unique_ordered_diff(right_headings, set(left_headings))

    return {
        "left": {
            "id": left_doc["id"],
            "title": left_doc["title"],
            "display_badge": left_doc.get("display_badge", ""),
            "path": left_doc.get("path", ""),
            "char_count": left_chars,
            "line_count": len(left_lines),
            "headings_count": len(left_headings),
        },
        "right": {
            "id": right_doc["id"],
            "title": right_doc["title"],
            "display_badge": right_doc.get("display_badge", ""),
            "path": right_doc.get("path", ""),
            "char_count": right_chars,
            "line_count": len(right_lines),
            "headings_count": len(right_headings),
        },
        "summary": {
            "similarity_pct": similarity_pct,
            "char_delta": right_chars - left_chars,
            "line_delta": len(right_lines) - len(left_lines),
            "added_lines": added_lines,
            "removed_lines": removed_lines,
            "headings_only_in_left": headings_only_in_left,
            "headings_only_in_right": headings_only_in_right,
        },
        "diff_lines": diff_lines,
        "truncated": truncated,
        "total_diff_lines": len(classified),
    }


__all__ = ["MAX_DIFF_LINES", "compare_manuscripts"]
