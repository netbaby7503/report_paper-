"""Marp-compatible offline presenter bundle exporter (zero-dependency stdlib).

Converts a timed lecture manuscript into a single-file Marp Markdown slide deck
with embedded `<!-- speaker notes -->`, provenance boundaries, and offline demo
fallback quick cards (modeled after marp-team/marp-cli + Slidev presenter cues).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import (
    HEADING_RE,
    STAGE_CUE_RE,
    audit_budget_markdown,
    audit_rehearsal,
    audit_sources,
    get_git_commit_sha,
)
from report_paper.roles_registry import (
    discover_manuscripts,
    extract_title,
    get_manuscript_by_id,
    is_safe_identifier,
)

RANGE_HEADER_RE = re.compile(
    r"(?P<start>\d{1,3})\s*(?:–|—|-|至|~|～)\s*"
    r"(?P<end>\d{1,3})\s*(?:分钟|分|min(?:utes?)?|m\b)",
    re.IGNORECASE,
)


def _sanitize_html_comment(text: str) -> str:
    """Prevent accidental termination of HTML speaker-note comments."""
    return text.replace("-->", "—>").replace("<!--", "<—").strip()


def _resolve_manuscript_source(
    repo_root: Path,
    manuscript: str | Path | None = None,
) -> tuple[str, str, str, str]:
    """Resolve manuscript argument into (manuscript_id, rel_path, title, content)."""
    root = repo_root.resolve()
    outputs_root = (root / "outputs").resolve()

    if manuscript is None or str(manuscript).strip() == "":
        preferred = [
            root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
            root / "outputs" / "ai-history-lecture" / "讲座成稿_重庆赛课优化版.md",
        ]
        for candidate in preferred:
            if candidate.is_file():
                rel = candidate.resolve().relative_to(root).as_posix()
                content = candidate.read_text(encoding="utf-8")
                mid = next(
                    (m["id"] for m in discover_manuscripts(root) if m["path"] == rel),
                    "lecture-manuscript",
                )
                return mid, rel, extract_title(content, candidate.stem), content

        discovered = discover_manuscripts(root)
        if not discovered:
            raise FileNotFoundError("No lecture manuscript found under outputs/")
        first = discovered[0]
        detail = get_manuscript_by_id(root, first["id"])
        if detail is None:
            raise FileNotFoundError(f"Manuscript not found: {first['id']}")
        return detail["id"], detail["path"], detail["title"], detail["content"]

    raw_ref = str(manuscript).strip()

    # 1. Try lookup by discovered manuscript ID first (API-safe path).
    if is_safe_identifier(raw_ref):
        detail = get_manuscript_by_id(root, raw_ref)
        if detail is not None:
            return detail["id"], detail["path"], detail["title"], detail["content"]

    # 2. Try direct filesystem path (CLI usage).
    path_candidate = Path(raw_ref)
    if not path_candidate.is_absolute():
        repo_candidate = (root / path_candidate).resolve()
        cwd_candidate = (Path.cwd() / path_candidate).resolve()
        target = repo_candidate if repo_candidate.is_file() else cwd_candidate
    else:
        target = path_candidate.resolve()

    if not target.is_file():
        raise FileNotFoundError(f"Manuscript not found: {raw_ref}")

    try:
        rel_path = target.relative_to(root).as_posix()
    except ValueError:
        rel_path = target.name

    content = target.read_text(encoding="utf-8")
    mid = raw_ref
    if target.is_relative_to(outputs_root):
        for item in discover_manuscripts(root):
            if item["path"] == rel_path:
                mid = item["id"]
                break
    else:
        mid = re.sub(r"[^a-zA-Z0-9_-]+", "-", target.stem).strip("-").lower() or "manuscript"

    return mid, rel_path, extract_title(content, target.stem), content


def _split_top_sections(markdown: str) -> list[dict[str, Any]]:
    """Split manuscript into slide sections based on H2 headings."""
    lines = markdown.splitlines()
    h2_positions: list[tuple[int, str]] = []
    in_fence = False

    for idx, line in enumerate(lines):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if match and len(match.group(1)) == 2:
            h2_positions.append((idx, match.group(2).strip()))

    if not h2_positions:
        return [
            {
                "heading": extract_title(markdown, "主体内容"),
                "time_badge": "",
                "subheadings": [],
                "cues": [],
                "highlights": [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")][:4],
                "speaker_excerpt": markdown[:600].strip(),
            }
        ]

    sections: list[dict[str, Any]] = []
    for pos_idx, (line_no, title) in enumerate(h2_positions):
        end_line = h2_positions[pos_idx + 1][0] if pos_idx + 1 < len(h2_positions) else len(lines)
        body_lines = lines[line_no + 1 : end_line]
        body_text = "\n".join(body_lines).strip()

        range_match = RANGE_HEADER_RE.search(title)
        time_badge = ""
        if range_match:
            start_m = int(range_match.group("start"))
            end_m = int(range_match.group("end"))
            time_badge = f"{start_m}–{end_m} 分钟（{end_m - start_m} 分钟）"

        subheadings: list[str] = []
        paragraphs: list[str] = []
        current_para: list[str] = []
        in_sec_fence = False

        for b_line in body_lines:
            if b_line.lstrip().startswith(("```", "~~~")):
                in_sec_fence = not in_sec_fence
                continue
            if in_sec_fence:
                continue
            h_match = HEADING_RE.match(b_line)
            if h_match and len(h_match.group(1)) >= 3:
                if current_para:
                    paragraphs.append(" ".join(current_para).strip())
                    current_para = []
                subheadings.append(h_match.group(2).strip())
                continue
            stripped = b_line.strip()
            if not stripped:
                if current_para:
                    paragraphs.append(" ".join(current_para).strip())
                    current_para = []
                continue
            if stripped.startswith(("|", "---", "***")):
                continue
            clean_line = re.sub(r"^[-*+]\s+", "", stripped)
            clean_line = re.sub(r"^>\s*", "", clean_line)
            current_para.append(clean_line)

        if current_para:
            paragraphs.append(" ".join(current_para).strip())

        cues = [cue.strip() for cue in STAGE_CUE_RE.findall(body_text) if cue.strip()][:5]

        highlights: list[str] = []
        for sub in subheadings[:4]:
            highlights.append(sub)
        if not highlights:
            for para in paragraphs[:3]:
                compact = STAGE_CUE_RE.sub("", para).strip()
                compact = re.sub(r"\s+", " ", compact)
                if compact:
                    highlights.append(compact[:96] + ("…" if len(compact) > 96 else ""))

        excerpt_chunks: list[str] = []
        char_budget = 0
        for para in paragraphs:
            if char_budget >= 420:
                break
            excerpt_chunks.append(para)
            char_budget += len(para)
        speaker_excerpt = "\n\n".join(excerpt_chunks).strip() or "（本节为现场互动或中场缓冲环节）"

        sections.append(
            {
                "heading": title,
                "time_badge": time_badge,
                "subheadings": subheadings,
                "cues": cues,
                "highlights": highlights or ["围绕本节核心主张推进论证与现场互动"],
                "speaker_excerpt": speaker_excerpt,
            }
        )
    return sections


def build_presenter_bundle(
    repo_root: Path,
    *,
    manuscript: str | Path | None = None,
    target_minutes: int = 150,
) -> dict[str, Any]:
    """Build a Marp-compatible Markdown slide + speaker-note deck and provenance summary."""
    root = repo_root.resolve()
    manuscript_id, rel_path, title, content = _resolve_manuscript_source(root, manuscript)

    budget = audit_budget_markdown(content, target_minutes=target_minutes, source_label=rel_path)
    sources = audit_sources(root)
    rehearsal = audit_rehearsal(root)
    commit_sha = get_git_commit_sha(root)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    sections = _split_top_sections(content)

    verified_ids = [
        s["source_id"]
        for s in sources["sources"]
        if str(s.get("status", "")).lower().startswith("verified") or str(s.get("status", "")).lower() in {"pass", "confirmed"}
    ]
    pending_ids = [s["source_id"] for s in sources["sources"] if s["source_id"] not in verified_ids]

    slides: list[str] = []
    speaker_note_count = 0

    # Frontmatter + Slide 1 (Cover & Control Summary)
    frontmatter = "\n".join(
        [
            "---",
            "marp: true",
            "theme: default",
            "paginate: true",
            f'header: "{title.replace(chr(34), chr(39))}"',
            f'footer: "Report Paper Studio v{__version__} · Offline Presenter Deck"',
            "---",
        ]
    )

    cover_note = _sanitize_html_comment(
        "\n".join(
            [
                f"讲者封面提示｜主讲稿：{rel_path}",
                f"时间预算核验：{budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟，共 {len(budget['sections'])} 段）",
                f"来源核验概览：已核验 {sources['verified']}/{sources['total']}，待核 {sources['pending']}，结构错误 {sources['errors']}",
                "纪律提醒：未核实（needs_verification）条目不得在口播中升级为已核实史实；断网时按末页降级卡片无缝切换。",
            ]
        )
    )
    speaker_note_count += 1
    slides.append(
        "\n".join(
            [
                f"# {title}",
                "",
                "> 离线单文件 Marp 演讲与提词交付包（Report Paper Studio）",
                "",
                f"- **主讲稿来源**：`{rel_path}`",
                f"- **时长预算**：`{budget['computed_minutes']}/{budget['target_minutes']} 分钟`（状态：`{budget['status']}`）",
                f"- **溯源台账**：共 `{sources['total']}` 条（已核验 `{sources['verified']}` / 待核 `{sources['pending']}` / 错误 `{sources['errors']}`）",
                f"- **仓库基线**：`{commit_sha[:12]}` · 导出时间 `{generated_at}`",
                "",
                "<!--",
                cover_note,
                "-->",
            ]
        )
    )

    # Slide 2..N: One slide per timed/H2 section
    for idx, sec in enumerate(sections, start=1):
        bullet_lines = [f"- {point}" for point in sec["highlights"][:5]]
        note_lines = [
            f"第 {idx}/{len(sections)} 节｜{sec['heading']}",
        ]
        if sec["time_badge"]:
            note_lines.append(f"时间预算：{sec['time_badge']}")
        if sec["cues"]:
            note_lines.append(f"舞台/互动提示：{' '.join(sec['cues'])}")
        note_lines.extend(
            [
                "",
                "口播提词摘录：",
                sec["speaker_excerpt"],
            ]
        )
        note_body = _sanitize_html_comment("\n".join(note_lines))
        speaker_note_count += 1

        slide_lines = [f"## {sec['heading']}"]
        if sec["time_badge"]:
            slide_lines.append("")
            slide_lines.append(f"**节奏锚点**：{sec['time_badge']}")
        slide_lines.append("")
        slide_lines.extend(bullet_lines)
        slide_lines.extend(["", "<!--", note_body, "-->"])
        slides.append("\n".join(slide_lines))

    # Provenance Summary Slide
    prov_lines = [
        "## 溯源核验与证明边界摘要（Provenance Summary）",
        "",
        f"- **来源总数**：`{sources['total']}` 条｜**已核验**：`{sources['verified']}` 条｜**待核**：`{sources['pending']}` 条｜**错误**：`{sources['errors']}` 条",
        f"- **已公开可定位**：{', '.join(f'`{sid}`' for sid in verified_ids) if verified_ids else '暂无'}",
        f"- **待补证/限制边界（口播不得外推）**：{', '.join(f'`{sid}`' for sid in pending_ids[:8]) if pending_ids else '无'}"
        + (f" 等共 {len(pending_ids)} 项" if len(pending_ids) > 8 else ""),
        "",
        "> 原则：所有 `needs_verification` 来源仅作个人经验或待核线索说明，严禁升级为已证实事实。",
    ]
    prov_note = _sanitize_html_comment(
        "溯源提醒：问答环节如听众追问史料出处或代码版本，请直接对照 sources.yaml 证明边界（can_prove / cannot_prove）诚实作答。"
    )
    speaker_note_count += 1
    prov_lines.extend(["", "<!--", prov_note, "-->"])
    slides.append("\n".join(prov_lines))

    # Offline Rehearsal & Fallback Deck Slide
    cases = rehearsal.get("cases") or []
    fb_lines = [
        "## 现场演示与断网降级速查卡（Offline Fallback Deck）",
        "",
    ]
    if cases:
        for case in cases:
            fb_lines.append(
                f"- **{case['name']}**（状态：`{case['status']}`）：{case['fallback_plan']}"
            )
    else:
        fb_lines.append("- 本讲稿未关联外部实机演示，如遇投影故障请直接切换纸面阅读与板书推理。")

    fb_note = _sanitize_html_comment(
        "应急降级口播：若现场网络中断、加载项未响应或权限受阻，不现场排错超过 15 秒，直接切入离线高清录屏或静态步骤卡片并继续核心教学论证。"
    )
    speaker_note_count += 1
    fb_lines.extend(["", "<!--", fb_note, "-->"])
    slides.append("\n".join(fb_lines))

    full_markdown = frontmatter + "\n\n" + "\n\n---\n\n".join(slides) + "\n"

    return {
        "format": "marp-markdown",
        "manuscript_id": manuscript_id,
        "manuscript_path": rel_path,
        "title": title,
        "generated_at": generated_at,
        "commit_sha": commit_sha,
        "slide_count": len(slides),
        "speaker_note_count": speaker_note_count,
        "budget_summary": {
            "status": budget["status"],
            "target_minutes": budget["target_minutes"],
            "computed_minutes": budget["computed_minutes"],
            "sections_count": len(budget["sections"]),
        },
        "provenance_summary": {
            "total": sources["total"],
            "verified": sources["verified"],
            "pending": sources["pending"],
            "errors": sources["errors"],
            "verified_ids": verified_ids,
            "pending_ids": pending_ids,
        },
        "markdown": full_markdown,
    }


def export_presenter_bundle(
    repo_root: Path,
    *,
    manuscript: str | Path | None = None,
    out_path: str | Path | None = None,
    target_minutes: int = 150,
) -> dict[str, Any]:
    """Build and write a Marp-compatible offline presenter bundle to disk."""
    root = repo_root.resolve()
    bundle = build_presenter_bundle(root, manuscript=manuscript, target_minutes=target_minutes)

    if out_path is None:
        target = (root / "outputs" / "ai-history-lecture" / "exports" / "marp-presenter-sample.md").resolve()
    else:
        candidate = Path(out_path)
        target = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(bundle["markdown"], encoding="utf-8")

    try:
        saved_rel = target.relative_to(root).as_posix()
    except ValueError:
        saved_rel = str(target)

    bundle["out_path"] = saved_rel
    bundle["bytes_written"] = len(bundle["markdown"].encode("utf-8"))
    return bundle
