"""Operationalized Role-4 (`story-evidence-curator`) story & evidence card bank.

Strictly acyclic imports: ONLY `report_paper.storage` + `report_paper.roles_registry` + stdlib.
"""

from __future__ import annotations

import json
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper.roles_registry import is_safe_identifier
from report_paper.storage import atomic_write_json, utc_now_iso

BUILTIN_STORIES_REL_PATH = Path("roles") / "story-evidence-curator" / "examples" / "ai-history-stories.md"
CUSTOM_STORIES_FILENAME = "story_cards.json"

_STORY_LOCK = threading.Lock()
_H2_RE = re.compile(r"^##\s+(.+?)\s*$")
_BULLET_FIELD_RE = re.compile(r"^\s*-\s+\*\*(.+?)\*\*[：:]\s*(.+?)\s*$")
_SOURCE_ID_RE = re.compile(r"\b(?:A|I)\d{2}\b")
_DURATION_MIN_RE = re.compile(r"(\d+)\s*分钟")
_HOST_PATH_LEAK_RE = re.compile(r"(?:/users/|/home/|[a-zA-Z]:\\users\\)", re.IGNORECASE)


def _story_store_path(repo_root: Path) -> Path:
    return (repo_root.resolve() / "projects" / CUSTOM_STORIES_FILENAME).resolve()


def _format_markdown_snippet(
    story_id: str,
    title: str,
    scenario: str,
    narrative: str,
    source_id: str,
    boundary: str,
    duration_min: int,
) -> str:
    lines = [
        f"### 故事卡 {story_id}：{title}",
    ]
    if scenario:
        lines.append(f"- **适用场景**：{scenario}")
    lines.append(f"- **可讲片段**（约 {duration_min} 分钟）：{narrative}")
    if source_id:
        lines.append(f"- **来源编号**：{source_id}")
    if boundary:
        lines.append(f"- **证据边界**：{boundary}")
    return "\n".join(lines)


def _extract_tags(heading_raw: str, status_label: str, full_text: str) -> list[str]:
    tags: list[str] = []
    combined = f"{heading_raw} {status_label} {full_text}"
    keyword_map: tuple[tuple[str, str], ...] = (
        ("示范", "示范"),
        ("dry run", "已验核"),
        ("限定可讲", "限定可讲"),
        ("候选", "候选"),
        ("淘汰", "反例/淘汰"),
        ("宣言", "美国史"),
        ("Abigail", "书信史料"),
        ("权利", "权利对照"),
        ("茶", "中国史"),
        ("温室", "技术史"),
        ("雍正", "数字核查"),
        ("帝王", "数字核查"),
        ("日期", "史料辨析"),
        ("档案", "档案一手"),
    )
    for token, tag in keyword_map:
        if token.lower() in combined.lower() and tag not in tags:
            tags.append(tag)
    if not tags:
        tags.append("史料故事")
    return tags


def _pick_field(fields: dict[str, str], prefixes: tuple[str, ...]) -> str:
    for prefix in prefixes:
        for key, value in fields.items():
            if key.startswith(prefix) and value.strip():
                return value.strip()
    return ""


def _parse_duration_min(fields: dict[str, str], status_label: str) -> int:
    if "淘汰" in status_label or "不插入" in status_label:
        return 0
    schedule = _pick_field(fields, ("讲座安排", "位置/时长", "编排/删用", "用途/主张"))
    if "0分钟" in schedule:
        return 0
    # Prefer the standalone duration (e.g. "12–15分钟，3分钟" -> 3; "46–48分钟，2分钟" -> 2)
    matches = _DURATION_MIN_RE.findall(schedule)
    if len(matches) >= 2:
        try:
            return int(matches[1])
        except ValueError:
            pass
    if matches:
        try:
            return int(matches[0])
        except ValueError:
            pass
    return 3


def _parse_builtin_markdown(markdown: str) -> list[dict[str, Any]]:
    sections: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    for line in markdown.splitlines():
        h2 = _H2_RE.match(line)
        if h2:
            if current_heading is not None:
                sections.append((current_heading, current_lines))
            current_heading = h2.group(1).strip()
            current_lines = []
        elif current_heading is not None:
            current_lines.append(line)

    if current_heading is not None:
        sections.append((current_heading, current_lines))

    stories: list[dict[str, Any]] = []
    for idx, (heading_raw, lines) in enumerate(sections, start=1):
        # Parse ID like "S1", clean title, and parenthetical status label
        id_match = re.match(r"^(S\d+)\s+(.+)$", heading_raw)
        if id_match:
            story_id = id_match.group(1)
            rest_title = id_match.group(2).strip()
        else:
            story_id = f"S{idx}"
            rest_title = heading_raw

        status_label = ""
        paren_match = re.match(r"^(.+?)[（(]([^）)]+)[）)]$", rest_title)
        if paren_match:
            title = paren_match.group(1).strip()
            status_label = paren_match.group(2).strip()
        else:
            title = rest_title

        fields: dict[str, str] = {}
        for raw_line in lines:
            bf = _BULLET_FIELD_RE.match(raw_line)
            if bf:
                fields[bf.group(1).strip()] = bf.group(2).strip()

        full_section_text = "\n".join(lines)
        scenario = _pick_field(
            fields,
            ("任务与论点", "对应论点", "主张/功能", "用途/主张", "人物/时空/物件", "人物/语境"),
        )
        narrative = _pick_field(
            fields,
            ("允许讲述", "讲述边界", "画面/口述/重构", "事实 F1", "事实F1", "事实F"),
        )
        boundary_parts = [
            _pick_field(fields, ("禁加细节", "未知 U", "未知U")),
            _pick_field(fields, ("反证/对照", "删用条件", "补回条件")),
        ]
        boundary = " ".join(part for part in boundary_parts if part).strip()
        if not boundary:
            boundary = _pick_field(fields, ("讲述边界", "对照/代表性", "核查与反证"))

        source_ids = list(dict.fromkeys(_SOURCE_ID_RE.findall(full_section_text)))
        source_id = ", ".join(source_ids)
        duration_min = _parse_duration_min(fields, status_label)
        tags = _extract_tags(heading_raw, status_label, full_section_text)

        snippet = _format_markdown_snippet(
            story_id=story_id,
            title=title,
            scenario=scenario,
            narrative=narrative,
            source_id=source_id,
            boundary=boundary,
            duration_min=duration_min,
        )

        stories.append(
            {
                "id": story_id,
                "origin": "builtin",
                "title": title,
                "status_label": status_label,
                "scenario": scenario,
                "narrative": narrative,
                "source_id": source_id,
                "boundary": boundary,
                "duration_min": duration_min,
                "duration_minutes": duration_min,
                "tags": tags,
                "markdown_snippet": snippet,
            }
        )

    return stories


def load_builtin_stories(repo_root: Path) -> list[dict[str, Any]]:
    """Parse builtin verified story cards from `roles/story-evidence-curator/examples/`."""
    path = (repo_root.resolve() / BUILTIN_STORIES_REL_PATH).resolve()
    if not path.is_file():
        return []
    try:
        markdown = path.read_text(encoding="utf-8")
    except OSError:
        return []
    return _parse_builtin_markdown(markdown)


def _read_raw_custom_stories(repo_root: Path) -> list[dict[str, Any]]:
    path = _story_store_path(repo_root)
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if isinstance(data, dict) and isinstance(data.get("stories"), list):
        return [item for item in data["stories"] if isinstance(item, dict)]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def load_custom_stories(repo_root: Path) -> list[dict[str, Any]]:
    """Load user-created custom story cards from `projects/story_cards.json`."""
    with _STORY_LOCK:
        items = _read_raw_custom_stories(repo_root)
    normalized: list[dict[str, Any]] = []
    for item in items:
        story = dict(item)
        story["origin"] = "custom"
        dur_val = int(story.get("duration_min") if story.get("duration_min") is not None else (story.get("duration_minutes") or 0))
        story["duration_min"] = dur_val
        story["duration_minutes"] = dur_val
        if not isinstance(story.get("tags"), list):
            story["tags"] = []
        if not story.get("markdown_snippet"):
            story["markdown_snippet"] = _format_markdown_snippet(
                story_id=str(story.get("id") or ""),
                title=str(story.get("title") or ""),
                scenario=str(story.get("scenario") or ""),
                narrative=str(story.get("narrative") or ""),
                source_id=str(story.get("source_id") or ""),
                boundary=str(story.get("boundary") or ""),
                duration_min=dur_val,
            )
        normalized.append(story)
    return normalized


def list_stories(repo_root: Path, q: str = "", tag: str = "") -> dict[str, Any]:
    """Return builtin + custom story cards filtered by optional query `q` and `tag`."""
    builtin = load_builtin_stories(repo_root)
    custom = load_custom_stories(repo_root)
    all_stories = builtin + custom

    all_tags = sorted(
        {
            str(t).strip()
            for story in all_stories
            for t in (story.get("tags") or [])
            if isinstance(t, str) and t.strip()
        }
    )

    q_norm = q.strip().lower() if isinstance(q, str) else ""
    tag_norm = tag.strip().lower() if isinstance(tag, str) else ""

    filtered: list[dict[str, Any]] = []
    for story in all_stories:
        if tag_norm:
            story_tags = [str(t).strip().lower() for t in (story.get("tags") or [])]
            if tag_norm not in story_tags:
                continue
        if q_norm:
            haystack = " ".join(
                [
                    str(story.get("id") or ""),
                    str(story.get("title") or ""),
                    str(story.get("scenario") or ""),
                    str(story.get("narrative") or ""),
                    str(story.get("source_id") or ""),
                    str(story.get("boundary") or ""),
                    " ".join(str(t) for t in (story.get("tags") or [])),
                ]
            ).lower()
            if q_norm not in haystack:
                continue
        filtered.append(story)

    return {
        "stories": filtered,
        "total": len(filtered),
        "builtin_count": sum(1 for s in filtered if s.get("origin") == "builtin"),
        "custom_count": sum(1 for s in filtered if s.get("origin") == "custom"),
        "tags": all_tags,
    }


def _check_no_host_path_leak(field_name: str, value: str) -> None:
    if _HOST_PATH_LEAK_RE.search(value):
        raise ValueError(
            f"Field '{field_name}' must not contain host home directory paths (/Users/ or /home/)"
        )


def _clean_optional_str(payload: dict[str, Any], key: str, max_len: int = 2000) -> str:
    raw = payload.get(key, "")
    if raw is None:
        return ""
    if not isinstance(raw, str):
        raise ValueError(f"Field '{key}' must be a string")
    cleaned = raw.strip()
    if len(cleaned) > max_len or "\x00" in cleaned:
        raise ValueError(f"Field '{key}' is invalid or exceeds maximum length")
    _check_no_host_path_leak(key, cleaned)
    return cleaned


def create_story(repo_root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and atomically persist a new custom story card in `projects/story_cards.json`."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    raw_title = payload.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        raise ValueError("Field 'title' is required and must be a non-empty string")
    title = raw_title.strip()
    if len(title) > 160 or "\x00" in title:
        raise ValueError("Field 'title' is invalid or exceeds maximum length")
    _check_no_host_path_leak("title", title)

    raw_narrative = payload.get("narrative")
    if not isinstance(raw_narrative, str) or not raw_narrative.strip():
        raise ValueError("Field 'narrative' is required and must be a non-empty string")
    narrative = raw_narrative.strip()
    if len(narrative) > 4000 or "\x00" in narrative:
        raise ValueError("Field 'narrative' is invalid or exceeds maximum length")
    _check_no_host_path_leak("narrative", narrative)

    scenario = _clean_optional_str(payload, "scenario", max_len=600)
    source_id = _clean_optional_str(payload, "source_id", max_len=200)
    boundary = _clean_optional_str(payload, "boundary", max_len=1000)

    raw_duration = (
        payload.get("duration_min")
        if "duration_min" in payload
        else payload.get("duration_minutes", 3)
    )
    if raw_duration is None or raw_duration == "":
        duration_min = 3
    elif isinstance(raw_duration, bool) or not isinstance(raw_duration, (int, float)):
        raise ValueError("Field 'duration_min' must be a non-negative integer")
    elif isinstance(raw_duration, float) and not raw_duration.is_integer():
        raise ValueError("Field 'duration_min' must be a non-negative integer")
    elif int(raw_duration) < 0 or int(raw_duration) > 120:
        raise ValueError("Field 'duration_min' must be between 0 and 120")
    else:
        duration_min = int(raw_duration)

    raw_tags = payload.get("tags", [])
    tags: list[str] = []
    if raw_tags is None:
        tags = []
    elif isinstance(raw_tags, list):
        for item in raw_tags:
            if not isinstance(item, str):
                raise ValueError("Field 'tags' must contain only strings")
            cleaned_tag = item.strip()
            if not cleaned_tag:
                continue
            if len(cleaned_tag) > 40 or "\x00" in cleaned_tag:
                raise ValueError("Tag value is invalid or too long")
            _check_no_host_path_leak("tags", cleaned_tag)
            if cleaned_tag not in tags:
                tags.append(cleaned_tag)
    else:
        raise ValueError("Field 'tags' must be a list of strings")

    now = datetime.now(timezone.utc)
    story_id = f"custom-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(3)}"
    snippet = _format_markdown_snippet(
        story_id=story_id,
        title=title,
        scenario=scenario,
        narrative=narrative,
        source_id=source_id,
        boundary=boundary,
        duration_min=duration_min,
    )

    story: dict[str, Any] = {
        "id": story_id,
        "origin": "custom",
        "title": title,
        "scenario": scenario,
        "narrative": narrative,
        "source_id": source_id,
        "boundary": boundary,
        "duration_min": duration_min,
        "duration_minutes": duration_min,
        "tags": tags,
        "markdown_snippet": snippet,
        "created_at": utc_now_iso(),
    }

    with _STORY_LOCK:
        existing = _read_raw_custom_stories(repo_root)
        existing.append(story)
        store_payload = {
            "schema_version": 1,
            "updated_at": story["created_at"],
            "stories": existing,
        }
        atomic_write_json(_story_store_path(repo_root), store_payload)

    return story


def delete_story(repo_root: Path, story_id: str) -> tuple[bool, int]:
    """Delete a custom story card by ID. Rejects builtin or invalid IDs with ValueError."""
    if not isinstance(story_id, str) or not is_safe_identifier(story_id.strip()):
        raise ValueError("Invalid story identifier")
    cleaned_id = story_id.strip()

    builtin_stories = load_builtin_stories(repo_root)
    builtin_ids = {str(item.get("id") or "") for item in builtin_stories}
    if cleaned_id in builtin_ids:
        raise ValueError(f"Cannot delete builtin story card: {cleaned_id}")

    with _STORY_LOCK:
        existing = _read_raw_custom_stories(repo_root)
        remaining = [item for item in existing if str(item.get("id") or "") != cleaned_id]
        if len(remaining) == len(existing):
            return False, len(builtin_stories) + len(existing)
        store_payload = {
            "schema_version": 1,
            "updated_at": utc_now_iso(),
            "stories": remaining,
        }
        atomic_write_json(_story_store_path(repo_root), store_payload)
        return True, len(builtin_stories) + len(remaining)


__all__ = [
    "BUILTIN_STORIES_REL_PATH",
    "CUSTOM_STORIES_FILENAME",
    "create_story",
    "delete_story",
    "list_stories",
    "load_builtin_stories",
    "load_custom_stories",
]
