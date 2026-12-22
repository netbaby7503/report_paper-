"""Internal-first ('先内后外') full-text search across local studio knowledge assets."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from report_paper.roles_registry import extract_title
from report_paper.storage import RESERVED_PROJECT_FILENAMES

MAX_SEARCH_LIMIT = 100
DEFAULT_SEARCH_LIMIT = 20

# Redact/skip lines or fields that look like private credentials or secrets.
SECRET_LINE_RE = re.compile(
    r"(?:api[_-]?key|access[_-]?token|secret[_-]?key|private[_-]?key|bearer\s+[a-z0-9._-]{12,}|sk-[a-z0-9]{16,}|ghp_[a-z0-9]{20,})",
    re.IGNORECASE,
)
SECRET_KEY_RE = re.compile(r"(?:secret|token|password|passwd|api_key|private_key)", re.IGNORECASE)
TOKEN_SPLIT_RE = re.compile(r"[\s,，。；;、/|()（）【】\[\]《》\"'：:]+")

CATEGORY_PRIORITY: dict[str, int] = {
    "role": 4,
    "manuscript": 3,
    "source": 2,
    "project": 1,
}


def _tokenize_query(query: str) -> list[str]:
    """Split a mixed CJK/ASCII query into distinct lowercase search tokens."""
    cleaned = query.strip()
    if not cleaned:
        return []
    tokens: list[str] = []
    seen: set[str] = set()
    for part in TOKEN_SPLIT_RE.split(cleaned):
        tok = part.strip().lower()
        if not tok or tok in seen:
            continue
        seen.add(tok)
        tokens.append(tok)
    if not tokens:
        tokens.append(cleaned.lower())
    return tokens


def _make_snippet(line_text: str, query_lower: str, tokens: list[str], max_len: int = 200) -> str:
    """Create a readable snippet centered around the best query hit."""
    normalized = re.sub(r"\s+", " ", line_text).strip()
    if len(normalized) <= max_len:
        return normalized

    lowered = normalized.lower()
    pos = lowered.find(query_lower)
    if pos < 0:
        for tok in tokens:
            pos = lowered.find(tok)
            if pos >= 0:
                break
    if pos < 0:
        pos = 0

    half = max_len // 2
    start = max(0, pos - half)
    end = min(len(normalized), start + max_len)
    if end - start < max_len:
        start = max(0, end - max_len)

    prefix = "…" if start > 0 else ""
    suffix = "…" if end < len(normalized) else ""
    return f"{prefix}{normalized[start:end].strip()}{suffix}"


def _score_document(
    *,
    title: str,
    rel_path: str,
    category: str,
    lines: list[str],
    query_lower: str,
    tokens: list[str],
) -> dict[str, Any] | None:
    """Score a document and extract its strongest matching line and snippet."""
    title_lower = title.lower()
    path_lower = rel_path.lower()

    title_score = 0
    if query_lower in title_lower:
        title_score += 30
    elif query_lower in path_lower:
        title_score += 18
    for tok in tokens:
        if tok in title_lower:
            title_score += 8
        elif tok in path_lower:
            title_score += 4

    best_line_score = 0
    best_line_no = 1
    best_line_text = ""
    total_hit_lines = 0

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or SECRET_LINE_RE.search(stripped):
            continue
        lowered = stripped.lower()
        line_score = 0
        if query_lower in lowered:
            line_score += 20
        matched_tokens = 0
        for tok in tokens:
            if tok in lowered:
                matched_tokens += 1
                line_score += 5
        if len(tokens) > 1 and matched_tokens == len(tokens):
            line_score += 10

        if line_score > 0:
            total_hit_lines += 1
            if line_score > best_line_score:
                best_line_score = line_score
                best_line_no = idx
                best_line_text = stripped

    if title_score == 0 and best_line_score == 0:
        return None

    # If only the title matched, pick the first non-empty, non-secret line as context snippet.
    if not best_line_text:
        for idx, raw_line in enumerate(lines, start=1):
            stripped = raw_line.strip()
            if stripped and not SECRET_LINE_RE.search(stripped):
                best_line_no = idx
                best_line_text = stripped
                break
        if not best_line_text:
            best_line_text = title

    frequency_bonus = min(15, max(0, total_hit_lines - 1) * 2)
    total_score = int(title_score + best_line_score + frequency_bonus + CATEGORY_PRIORITY.get(category, 0))

    return {
        "title": title,
        "path": rel_path,
        "category": category,
        "line": best_line_no,
        "snippet": _make_snippet(best_line_text, query_lower, tokens),
        "score": total_score,
    }


def _collect_project_lines(data: dict[str, Any]) -> tuple[str, list[str]]:
    """Extract safe searchable text lines from a saved project JSON."""
    inputs = data.get("inputs") if isinstance(data.get("inputs"), dict) else {}
    title = str(inputs.get("title") or data.get("slug") or "未命名项目").strip()
    lines: list[str] = [
        f"标题：{title}",
        f"受众：{inputs.get('audience', '')}",
        f"语体：{inputs.get('tone', '')}",
        f"核心立意：{inputs.get('core_thesis', '')}",
    ]

    key_cases = inputs.get("key_cases")
    if isinstance(key_cases, list) and key_cases:
        lines.append("关键案例：" + "；".join(str(c) for c in key_cases))

    bp_md = data.get("blueprint_markdown")
    if isinstance(bp_md, str) and bp_md.strip():
        lines.extend(bp_md.splitlines())
    else:
        stages = data.get("stages") if isinstance(data.get("stages"), dict) else {}
        opening = stages.get("opening_draft") if isinstance(stages.get("opening_draft"), dict) else {}
        script = opening.get("script")
        if isinstance(script, str) and script.strip():
            lines.extend(script.splitlines())

    safe_lines: list[str] = []
    for line in lines:
        if not SECRET_KEY_RE.search(line) and not SECRET_LINE_RE.search(line):
            safe_lines.append(line)
    return title, safe_lines


def _iter_corpus_documents(repo_root: Path) -> list[tuple[str, str, str, list[str]]]:
    """Collect local internal corpus assets strictly in '先内后外' order."""
    root = repo_root.resolve()
    docs: list[tuple[str, str, str, list[str]]] = []

    # 1. Roles (`roles/**/*.md`)
    roles_dir = root / "roles"
    if roles_dir.is_dir():
        for md_path in sorted(roles_dir.rglob("*.md")):
            if not md_path.is_file():
                continue
            rel_parts = md_path.relative_to(roles_dir).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            try:
                text = md_path.read_text(encoding="utf-8")
            except OSError:
                continue
            rel = md_path.resolve().relative_to(root).as_posix()
            title = extract_title(text, md_path.stem)
            docs.append((title, rel, "role", text.splitlines()))

    # 2. Manuscripts & Outputs (`outputs/**/*.md`)
    outputs_dir = root / "outputs"
    if outputs_dir.is_dir():
        for md_path in sorted(outputs_dir.rglob("*.md")):
            if not md_path.is_file():
                continue
            rel_parts = md_path.relative_to(outputs_dir).parts
            if any(part.startswith(".") for part in rel_parts):
                continue
            try:
                text = md_path.read_text(encoding="utf-8")
            except OSError:
                continue
            rel = md_path.resolve().relative_to(root).as_posix()
            title = extract_title(text, md_path.stem)
            docs.append((title, rel, "manuscript", text.splitlines()))

    # 3. Sources Manifest (`sources.yaml`)
    sources_path = root / "sources.yaml"
    if sources_path.is_file():
        try:
            text = sources_path.read_text(encoding="utf-8")
            docs.append(("来源溯源清单 (sources.yaml)", "sources.yaml", "source", text.splitlines()))
        except OSError:
            pass

    # 4. Saved Projects (`projects/*.json`, excluding reserved & secret-bearing files)
    projects_dir = root / "projects"
    if projects_dir.is_dir():
        for json_path in sorted(projects_dir.glob("*.json")):
            if (
                not json_path.is_file()
                or json_path.name.startswith(".")
                or json_path.name in RESERVED_PROJECT_FILENAMES
            ):
                continue
            try:
                raw = json.loads(json_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(raw, dict) or ("slug" not in raw and "inputs" not in raw):
                continue
            rel = json_path.resolve().relative_to(root).as_posix()
            title, lines = _collect_project_lines(raw)
            docs.append((title, rel, "project", lines))

    return docs


def search_internal_corpus(
    repo_root: Path,
    query: str,
    limit: int = DEFAULT_SEARCH_LIMIT,
) -> dict[str, Any]:
    """Search local internal knowledge assets first ('先内后外') and return ranked matches."""
    if not isinstance(query, str):
        raise ValueError("Query parameter 'q' must be a string")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("Query parameter 'limit' must be an integer")
    if limit < 1 or limit > MAX_SEARCH_LIMIT:
        raise ValueError(f"Query parameter 'limit' must be between 1 and {MAX_SEARCH_LIMIT}")

    cleaned_query = query.strip()
    if not cleaned_query:
        return {
            "query": "",
            "total_matches": 0,
            "strategy": "internal_first",
            "results": [],
        }

    query_lower = cleaned_query.lower()
    tokens = _tokenize_query(cleaned_query)

    scored: list[dict[str, Any]] = []
    for title, rel_path, category, lines in _iter_corpus_documents(repo_root):
        hit = _score_document(
            title=title,
            rel_path=rel_path,
            category=category,
            lines=lines,
            query_lower=query_lower,
            tokens=tokens,
        )
        if hit is not None:
            scored.append(hit)

    scored.sort(key=lambda item: (-item["score"], item["path"], item["line"]))
    return {
        "query": cleaned_query,
        "total_matches": len(scored),
        "strategy": "internal_first",
        "results": scored[:limit],
    }
