"""Dynamic discovery for Writing PM roles and lecture manuscripts."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STAGE_ORDER_MAP: dict[str, int] = {
    "intent-auditor": 1,
    "corpus-curator": 2,
    "talk-lecture-architect": 3,
    "story-evidence-curator": 4,
    "text-master": 5,
}

DEFAULT_ROLE_NAMES: dict[str, str] = {
    "intent-auditor": "意图审计师",
    "corpus-curator": "本体知识库搜集整理师",
    "talk-lecture-architect": "演讲与讲座架构师",
    "story-evidence-curator": "故事与素材搜集大师",
    "text-master": "文本大师",
}

KNOWN_MANUSCRIPT_SLUGS: dict[str, str] = {
    "讲座成稿": "lecture-manuscript",
    "讲座成稿_重庆赛课优化版": "lecture-manuscript-chongqing",
    "演示与现场任务": "demo-field-tasks",
    "演示与现场任务_重庆赛课配套版": "demo-field-tasks-chongqing",
    "演示演练证据": "rehearsal-evidence",
    "来源与成稿审计": "source-manuscript-audit",
    "MIT公理设计审计报告": "mit-axiomatic-audit",
}

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(?:```|~~~)")
FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*(?:\n|$)", re.S)


def parse_frontmatter(markdown: str) -> tuple[dict[str, str], str]:
    """Parse simple YAML frontmatter key: value pairs without PyYAML."""
    match = FRONTMATTER_RE.match(markdown)
    if not match:
        return {}, markdown
    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, _, value = stripped.partition(":")
        cleaned = value.strip()
        if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
            cleaned = cleaned[1:-1]
        meta[key.strip()] = cleaned
    return meta, markdown[match.end() :]


def extract_headings(markdown: str) -> list[dict[str, Any]]:
    """Extract Markdown headings while ignoring fenced code blocks."""
    _, body = parse_frontmatter(markdown)
    headings: list[dict[str, Any]] = []
    in_fence = False
    for line in body.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match:
            headings.append(
                {
                    "level": len(match.group(1)),
                    "text": match.group(2).strip(),
                }
            )
    return headings


def extract_title(markdown: str, fallback: str) -> str:
    """Return the first H1 heading, or first heading, or fallback."""
    headings = extract_headings(markdown)
    for item in headings:
        if item["level"] == 1:
            return item["text"]
    if headings:
        return headings[0]["text"]
    return fallback


def extract_summary(markdown: str, frontmatter: dict[str, str]) -> str:
    """Return frontmatter description or first substantive prose paragraph."""
    desc = frontmatter.get("description", "").strip()
    if desc:
        return desc
    _, body = parse_frontmatter(markdown)
    paragraph_lines: list[str] = []
    in_fence = False
    for line in body.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip()
        if not stripped:
            if paragraph_lines:
                break
            continue
        if stripped.startswith("#") or stripped.startswith(">") or stripped.startswith("|") or stripped == "---":
            if paragraph_lines:
                break
            continue
        paragraph_lines.append(stripped)
    summary = " ".join(paragraph_lines).strip()
    return summary[:240] if summary else "暂无角色摘要"


def count_words(markdown: str) -> int:
    """Count non-whitespace characters for Chinese/mixed Markdown manuscripts."""
    return sum(1 for ch in markdown if not ch.isspace())


def _relative_posix(path: Path, repo_root: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def _collect_role_assets(role_dir: Path, repo_root: Path) -> tuple[list[str], list[str], list[str]]:
    templates: list[str] = []
    checklists: list[str] = []
    examples: list[str] = []

    templates_dir = role_dir / "templates"
    if templates_dir.is_dir():
        templates = sorted(
            _relative_posix(p, repo_root)
            for p in templates_dir.rglob("*")
            if p.is_file() and not p.name.startswith(".")
        )

    checklist_file = role_dir / "checklists.md"
    if checklist_file.is_file():
        checklists.append(_relative_posix(checklist_file, repo_root))
    checklists_dir = role_dir / "checklists"
    if checklists_dir.is_dir():
        checklists.extend(
            sorted(
                _relative_posix(p, repo_root)
                for p in checklists_dir.rglob("*")
                if p.is_file() and not p.name.startswith(".")
            )
        )

    examples_dir = role_dir / "examples"
    if examples_dir.is_dir():
        examples = sorted(
            _relative_posix(p, repo_root)
            for p in examples_dir.rglob("*")
            if p.is_file() and not p.name.startswith(".")
        )

    return templates, checklists, examples


def load_roles_manifest(repo_root: Path) -> dict[str, Any] | None:
    """Load declarative `roles/manifest.json` (JSON/YAML 1.2 subset) if present."""
    manifest_path = repo_root.resolve() / "roles" / "manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("stages"), list):
        return None
    return data


def _index_manifest_stages(manifest: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not manifest:
        return {}
    indexed: dict[str, dict[str, Any]] = {}
    for stage in manifest.get("stages", []):
        if not isinstance(stage, dict):
            continue
        role_id = str(stage.get("role_id") or "").strip()
        if role_id:
            indexed[role_id] = stage
    return indexed


def _stage_contract_metadata(stage: dict[str, Any]) -> dict[str, Any]:
    return {
        "stage_id": stage.get("stage_id"),
        "role_type": stage.get("role_type", "specialist"),
        "cause_by": stage.get("cause_by"),
        "inputs": list(stage.get("inputs") or []),
        "outputs": list(stage.get("outputs") or []),
        "approval_gate": dict(stage.get("approval_gate") or {}),
        "fallback_rules": list(stage.get("fallback_rules") or []),
    }


def discover_roles(repo_root: Path) -> list[dict[str, Any]]:
    """Discover all roles under `roles/*/SKILL.md` in pipeline stage order."""
    root = repo_root.resolve()
    roles_dir = root / "roles"
    discovered: dict[str, dict[str, Any]] = {}
    manifest = load_roles_manifest(root)
    manifest_by_role = _index_manifest_stages(manifest)

    if roles_dir.is_dir():
        for skill_file in sorted(roles_dir.glob("*/SKILL.md")):
            if not skill_file.is_file():
                continue
            role_dir = skill_file.parent
            role_id = role_dir.name
            if role_id.startswith("."):
                continue
            try:
                content = skill_file.read_text(encoding="utf-8")
            except OSError:
                continue
            frontmatter, _ = parse_frontmatter(content)
            stage_spec = manifest_by_role.get(role_id)
            manifest_order = (
                int(stage_spec["stage_order"])
                if stage_spec and isinstance(stage_spec.get("stage_order"), int)
                else None
            )
            display_name = extract_title(
                content,
                (str(stage_spec.get("name")) if stage_spec and stage_spec.get("name") else None)
                or DEFAULT_ROLE_NAMES.get(role_id, frontmatter.get("name", role_id)),
            )
            templates, checklists, examples = _collect_role_assets(role_dir, root)
            role_entry: dict[str, Any] = {
                "id": role_id,
                "name": display_name,
                "stage_order": manifest_order if manifest_order is not None else STAGE_ORDER_MAP.get(role_id, 999),
                "summary": extract_summary(content, frontmatter),
                "skill_path": _relative_posix(skill_file, root),
                "templates": templates,
                "checklists": checklists,
                "examples": examples,
                "skill_markdown": content,
            }
            if stage_spec is not None:
                role_entry["manifest"] = _stage_contract_metadata(stage_spec)
            discovered[role_id] = role_entry

    # Graceful fallback: if corpus-curator exists only in docs/roles/, surface it too.
    if "corpus-curator" not in discovered:
        fallback_doc = root / "docs" / "roles" / "personal-knowledge-corpus-curator.md"
        if fallback_doc.is_file():
            try:
                content = fallback_doc.read_text(encoding="utf-8")
                frontmatter, _ = parse_frontmatter(content)
                stage_spec = manifest_by_role.get("corpus-curator")
                manifest_order = (
                    int(stage_spec["stage_order"])
                    if stage_spec and isinstance(stage_spec.get("stage_order"), int)
                    else STAGE_ORDER_MAP["corpus-curator"]
                )
                role_entry = {
                    "id": "corpus-curator",
                    "name": extract_title(content, DEFAULT_ROLE_NAMES["corpus-curator"]),
                    "stage_order": manifest_order,
                    "summary": extract_summary(content, frontmatter),
                    "skill_path": _relative_posix(fallback_doc, root),
                    "templates": [],
                    "checklists": [],
                    "examples": [],
                    "skill_markdown": content,
                }
                if stage_spec is not None:
                    role_entry["manifest"] = _stage_contract_metadata(stage_spec)
                discovered["corpus-curator"] = role_entry
            except OSError:
                pass

    ordered = sorted(discovered.values(), key=lambda item: (item["stage_order"], item["id"]))
    next_extra = max(
        [STAGE_ORDER_MAP[k] for k in STAGE_ORDER_MAP]
        + [r["stage_order"] for r in ordered if r["stage_order"] < 999]
    ) + 1
    for role in ordered:
        if role["stage_order"] >= 999:
            role["stage_order"] = next_extra
            next_extra += 1
    return ordered


def _classify_manuscript(rel_path: str, title: str) -> str:
    combined = f"{rel_path} {title}".lower()
    if any(token in combined for token in ("审计", "audit", "来源", "mit", "公理")):
        return "audit"
    if any(token in combined for token in ("演示", "演练", "demo", "rehearsal", "现场任务")):
        return "demo"
    return "manuscript"


def _derive_display_badge(rel_path: str, filename: str, category: str) -> str:
    """Derive a concise Chinese variant/type badge for UI disambiguation."""
    rel_lower = rel_path.lower()
    file_lower = filename.lower()

    if "/exports/" in f"/{rel_lower}" or "marp" in file_lower:
        return "Marp 导出"
    if "/variants/" in f"/{rel_lower}":
        if "agy" in rel_lower:
            prefix = "AGY"
        elif "codex" in rel_lower:
            prefix = "Codex"
        else:
            prefix = "历史变体"

        if "演练证据" in filename or "rehearsal" in file_lower:
            sub = "演练证据"
        elif category == "audit" or "审计" in filename:
            sub = "审计报告"
        elif category == "demo" or "演示与现场" in filename:
            sub = "重庆配套" if "重庆" in filename else "演示与现场"
        elif "重庆" in filename:
            sub = "重庆赛课版"
        elif "讲座成稿" in filename or category == "manuscript":
            sub = "标准版"
        else:
            sub = "变体"
        return f"{prefix} · {sub}"
    if "演练证据" in filename or "rehearsal" in file_lower:
        return "演练证据"
    if category == "audit":
        return "审计报告"
    if category == "demo" or "演示与现场" in filename:
        return "重庆赛课配套" if "重庆" in filename else "演示与现场"
    if "重庆" in filename:
        return "重庆赛课版"
    return "标准版"


def _make_manuscript_id(rel_path: Path) -> str:
    """Create a deterministic, URL-safe ASCII identifier for an outputs markdown file."""
    parts = list(rel_path.with_suffix("").parts)
    if parts and parts[0] == "outputs":
        parts = parts[1:]

    slug_parts: list[str] = []
    for part in parts:
        if part in KNOWN_MANUSCRIPT_SLUGS:
            slug_parts.append(KNOWN_MANUSCRIPT_SLUGS[part])
            continue
        ascii_only = re.sub(r"[^a-zA-Z0-9_-]+", "-", part).strip("-_").lower()
        if ascii_only:
            slug_parts.append(ascii_only)
        else:
            digest = hashlib.sha1(part.encode("utf-8")).hexdigest()[:8]
            slug_parts.append(f"doc-{digest}")

    candidate = "--".join(slug_parts) if slug_parts else "document"
    return candidate


def _format_mtime(path: Path) -> str:
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def discover_manuscripts(repo_root: Path) -> list[dict[str, Any]]:
    """Discover all Markdown files under `outputs/**/*.md`."""
    root = repo_root.resolve()
    outputs_dir = root / "outputs"
    if not outputs_dir.is_dir():
        return []

    items: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for md_file in sorted(outputs_dir.rglob("*.md")):
        if not md_file.is_file():
            continue
        if any(part.startswith(".") for part in md_file.relative_to(outputs_dir).parts):
            continue
        try:
            content = md_file.read_text(encoding="utf-8")
        except OSError:
            continue
        rel = md_file.resolve().relative_to(root)
        base_id = _make_manuscript_id(rel)
        manuscript_id = base_id
        if manuscript_id in used_ids:
            suffix = hashlib.sha1(rel.as_posix().encode("utf-8")).hexdigest()[:6]
            manuscript_id = f"{base_id}-{suffix}"
        used_ids.add(manuscript_id)

        title = extract_title(content, md_file.stem)
        rel_posix = rel.as_posix()
        category = _classify_manuscript(rel_posix, title)
        display_badge = _derive_display_badge(rel_posix, md_file.name, category)
        items.append(
            {
                "id": manuscript_id,
                "title": title,
                "filename": md_file.name,
                "display_badge": display_badge,
                "path": rel_posix,
                "word_count": count_words(content),
                "updated_at": _format_mtime(md_file),
                "category": category,
            }
        )
    return items


def is_safe_identifier(value: str) -> bool:
    """Reject empty values or path traversal characters in API path identifiers."""
    if not value or len(value) > 200:
        return False
    if "\x00" in value or "/" in value or "\\" in value or ".." in value:
        return False
    return True


def get_manuscript_by_id(repo_root: Path, manuscript_id: str) -> dict[str, Any] | None:
    """Return full manuscript detail by ID, or None if not found."""
    if not is_safe_identifier(manuscript_id):
        raise ValueError("Invalid manuscript identifier")

    root = repo_root.resolve()
    outputs_root = (root / "outputs").resolve()
    for item in discover_manuscripts(root):
        if item["id"] == manuscript_id:
            target = (root / item["path"]).resolve()
            if not target.is_relative_to(outputs_root):
                raise ValueError("Resolved path escapes outputs directory")
            content = target.read_text(encoding="utf-8")
            return {
                "id": item["id"],
                "title": item["title"],
                "filename": item["filename"],
                "display_badge": item["display_badge"],
                "path": item["path"],
                "word_count": item["word_count"],
                "content": content,
                "headings": extract_headings(content),
            }
    return None
