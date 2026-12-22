"""Marp-compatible offline presenter bundle exporter (zero-dependency stdlib).

Converts a timed lecture manuscript into a single-file Marp Markdown slide deck
with embedded `<!-- speaker notes -->`, provenance boundaries, and offline demo
fallback quick cards (modeled after marp-team/marp-cli + Slidev presenter cues).
"""

from __future__ import annotations

import html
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


def _render_offline_presenter_html(
    *,
    title: str,
    rel_path: str,
    commit_sha: str,
    generated_at: str,
    target_minutes: int,
    slide_records: list[dict[str, Any]],
) -> str:
    """Render a zero-CDN, single-file editorial dark/paper presenter HTML document."""
    esc = lambda value: html.escape(str(value), quote=True)
    total_slides = len(slide_records)

    slide_sections_html: list[str] = []
    jump_options_html: list[str] = []
    for idx, slide in enumerate(slide_records):
        active_cls = " is-active" if idx == 0 else ""
        hidden_attr = "" if idx == 0 else " hidden"
        kicker = esc(slide.get("kicker") or f"SLIDE {idx + 1:02d}")
        heading = esc(slide.get("heading") or "")
        time_badge = str(slide.get("time_badge") or "").strip()
        lead = str(slide.get("lead") or "").strip()
        bullets = slide.get("bullets") or []
        cues = slide.get("cues") or []
        meta_cards = slide.get("meta_cards") or []
        callout = str(slide.get("callout") or "").strip()
        note_text = str(slide.get("speaker_note") or "").strip()

        parts: list[str] = [
            f'<section class="slide{active_cls}" data-slide-index="{idx}" data-testid="presenter-slide-{idx}"{hidden_attr}>',
            '  <div class="slide-header">',
            f'    <span class="slide-kicker">{kicker}</span>',
        ]
        if time_badge:
            parts.append(f'    <span class="slide-time-pill">{esc(time_badge)}</span>')
        parts.append("  </div>")
        parts.append(f'  <h1 class="slide-title">{heading}</h1>')
        if lead:
            parts.append(f'  <p class="slide-lead">{esc(lead)}</p>')

        if meta_cards:
            parts.append('  <div class="meta-grid">')
            for card in meta_cards:
                parts.append(
                    '    <div class="meta-card">'
                    f'<span class="meta-label">{esc(card.get("label") or "")}</span>'
                    f'<strong class="meta-value">{esc(card.get("value") or "")}</strong>'
                    "</div>"
                )
            parts.append("  </div>")

        if bullets:
            parts.append('  <ul class="slide-bullets">')
            for bullet in bullets:
                parts.append(f"    <li>{esc(bullet)}</li>")
            parts.append("  </ul>")

        if cues:
            parts.append('  <div class="cue-strip">')
            for cue in cues:
                parts.append(f'    <span class="cue-chip">{esc(cue)}</span>')
            parts.append("  </div>")

        if callout:
            parts.append(f'  <blockquote class="slide-callout">{esc(callout)}</blockquote>')

        parts.append(f'  <div class="slide-note-source" hidden>{esc(note_text)}</div>')
        parts.append("</section>")
        slide_sections_html.append("\n".join(parts))

        short_label = str(slide.get("heading") or f"Slide {idx + 1}")
        if len(short_label) > 36:
            short_label = short_label[:35] + "…"
        jump_options_html.append(
            f'<option value="{idx}">{idx + 1:02d}. {esc(short_label)}</option>'
        )

    safe_title = esc(title)
    safe_path = esc(rel_path)
    safe_commit = esc(commit_sha[:12])
    safe_gen = esc(generated_at)
    safe_ver = esc(__version__)
    initial_global = f"{int(target_minutes):02d}:00"
    target_seconds = int(target_minutes) * 60
    slides_markup = "\n".join(slide_sections_html)
    options_markup = "\n".join(jump_options_html)

    return f"""<!doctype html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{safe_title} · Offline Presenter (Report Paper Studio v{safe_ver})</title>
  <style>
    :root {{
      --bg-canvas: #121418;
      --bg-surface: #1b1f27;
      --bg-elevated: #232834;
      --border-subtle: rgba(244, 241, 234, 0.12);
      --text-primary: #f4f1ea;
      --text-secondary: #b7b3a8;
      --text-muted: #8b877d;
      --accent: #e09f3e;
      --accent-soft: rgba(224, 159, 62, 0.15);
      --ok: #52b788;
      --warn: #f4a261;
      --danger: #e76f51;
      --shadow: 0 22px 48px rgba(0, 0, 0, 0.42);
      --font-sans: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      --font-serif: "Songti SC", "STSong", "Noto Serif SC", Georgia, serif;
      --font-mono: "JetBrains Mono", "SFMono-Regular", Menlo, Monaco, Consolas, monospace;
    }}
    html[data-theme="paper"] {{
      --bg-canvas: #f3efe6;
      --bg-surface: #fbf9f4;
      --bg-elevated: #efe9dc;
      --border-subtle: rgba(36, 33, 28, 0.14);
      --text-primary: #221f1a;
      --text-secondary: #534d42;
      --text-muted: #7b7365;
      --accent: #a65c14;
      --accent-soft: rgba(166, 92, 20, 0.11);
      --ok: #2d6a4f;
      --warn: #b45309;
      --danger: #b91c1c;
      --shadow: 0 18px 40px rgba(34, 31, 26, 0.09);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      height: 100%;
      background: var(--bg-canvas);
      color: var(--text-primary);
      font-family: var(--font-sans);
      -webkit-font-smoothing: antialiased;
    }}
    body {{
      display: flex;
      flex-direction: column;
      min-height: 100vh;
    }}
    .progress-track {{
      height: 4px;
      width: 100%;
      background: var(--bg-elevated);
      flex-shrink: 0;
    }}
    .progress-fill {{
      height: 100%;
      width: 0%;
      background: var(--accent);
      transition: width 0.2s ease;
    }}
    .hud-bar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      padding: 0.75rem 1.5rem;
      background: var(--bg-surface);
      border-bottom: 1px solid var(--border-subtle);
      flex-wrap: wrap;
    }}
    .hud-brand {{
      display: flex;
      align-items: baseline;
      gap: 0.75rem;
      min-width: 0;
    }}
    .hud-badge {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--accent);
      background: var(--accent-soft);
      padding: 0.2rem 0.55rem;
      border-radius: 999px;
      white-space: nowrap;
    }}
    .hud-title {{
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--text-primary);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      max-width: 36vw;
    }}
    .hud-controls {{
      display: flex;
      align-items: center;
      gap: 0.65rem;
      flex-wrap: wrap;
    }}
    .dual-timer {{
      display: flex;
      align-items: center;
      gap: 0.5rem;
      background: var(--bg-elevated);
      border: 1px solid var(--border-subtle);
      border-radius: 10px;
      padding: 0.3rem 0.65rem;
      font-family: var(--font-mono);
    }}
    .timer-block {{
      display: flex;
      flex-direction: column;
      line-height: 1.15;
      padding: 0 0.35rem;
    }}
    .timer-block + .timer-block {{
      border-left: 1px solid var(--border-subtle);
      padding-left: 0.65rem;
    }}
    .timer-label {{
      font-size: 0.65rem;
      color: var(--text-muted);
      letter-spacing: 0.04em;
    }}
    .timer-value {{
      font-size: 0.98rem;
      font-weight: 700;
      color: var(--text-primary);
    }}
    .timer-value.is-warn {{ color: var(--warn); }}
    .timer-value.is-over {{ color: var(--danger); }}
    .btn {{
      appearance: none;
      border: 1px solid var(--border-subtle);
      background: var(--bg-elevated);
      color: var(--text-primary);
      font-family: var(--font-sans);
      font-size: 0.82rem;
      font-weight: 500;
      padding: 0.42rem 0.78rem;
      border-radius: 8px;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease;
    }}
    .btn:hover {{
      border-color: var(--accent);
      background: var(--accent-soft);
    }}
    .btn.is-active {{
      border-color: var(--accent);
      color: var(--accent);
      background: var(--accent-soft);
    }}
    .workspace {{
      flex: 1;
      display: grid;
      grid-template-columns: minmax(0, 1fr) 360px;
      gap: 1.25rem;
      padding: 1.4rem 1.5rem;
      max-width: 1520px;
      width: 100%;
      margin: 0 auto;
      min-height: 0;
    }}
    .workspace.notes-collapsed {{
      grid-template-columns: minmax(0, 1fr);
    }}
    .workspace.notes-collapsed .notes-pane {{
      display: none;
    }}
    .stage-wrap {{
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 0;
    }}
    .slide {{
      width: 100%;
      max-width: 1040px;
      min-height: min(68vh, 620px);
      background: var(--bg-surface);
      border: 1px solid var(--border-subtle);
      border-radius: 18px;
      box-shadow: var(--shadow);
      padding: 2.5rem 3rem;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 1.25rem;
    }}
    .slide[hidden] {{ display: none; }}
    .slide-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      flex-wrap: wrap;
    }}
    .slide-kicker {{
      font-family: var(--font-mono);
      font-size: 0.78rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--accent);
    }}
    .slide-time-pill {{
      font-family: var(--font-mono);
      font-size: 0.8rem;
      color: var(--text-primary);
      background: var(--accent-soft);
      border: 1px solid var(--accent);
      border-radius: 999px;
      padding: 0.22rem 0.75rem;
    }}
    .slide-title {{
      margin: 0;
      font-family: var(--font-serif);
      font-size: clamp(1.65rem, 2.8vw, 2.55rem);
      line-height: 1.28;
      letter-spacing: -0.01em;
      color: var(--text-primary);
    }}
    .slide-lead {{
      margin: 0;
      font-size: 1.05rem;
      line-height: 1.65;
      color: var(--text-secondary);
    }}
    .meta-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 0.85rem;
    }}
    .meta-card {{
      background: var(--bg-elevated);
      border: 1px solid var(--border-subtle);
      border-radius: 12px;
      padding: 0.85rem 1rem;
      display: flex;
      flex-direction: column;
      gap: 0.3rem;
    }}
    .meta-label {{
      font-size: 0.75rem;
      color: var(--text-muted);
    }}
    .meta-value {{
      font-size: 0.96rem;
      color: var(--text-primary);
      word-break: break-word;
    }}
    .slide-bullets {{
      margin: 0;
      padding: 0;
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 0.8rem;
    }}
    .slide-bullets li {{
      position: relative;
      padding: 0.85rem 1.1rem 0.85rem 2.1rem;
      background: var(--bg-elevated);
      border: 1px solid var(--border-subtle);
      border-radius: 12px;
      font-size: 1.05rem;
      line-height: 1.55;
      color: var(--text-primary);
    }}
    .slide-bullets li::before {{
      content: "";
      position: absolute;
      left: 0.9rem;
      top: 1.28rem;
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--accent);
    }}
    .cue-strip {{
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
    }}
    .cue-chip {{
      font-size: 0.8rem;
      color: var(--accent);
      background: var(--accent-soft);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 0.28rem 0.65rem;
    }}
    .slide-callout {{
      margin: 0;
      padding: 0.9rem 1.15rem;
      border-left: 3px solid var(--accent);
      background: var(--accent-soft);
      border-radius: 0 10px 10px 0;
      font-size: 0.94rem;
      line-height: 1.6;
      color: var(--text-secondary);
    }}
    .notes-pane {{
      background: var(--bg-surface);
      border: 1px solid var(--border-subtle);
      border-radius: 16px;
      padding: 1.15rem 1.25rem;
      display: flex;
      flex-direction: column;
      gap: 0.85rem;
      max-height: calc(100vh - 156px);
      overflow: hidden;
    }}
    .notes-header {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid var(--border-subtle);
      padding-bottom: 0.65rem;
    }}
    .notes-title {{
      margin: 0;
      font-size: 0.95rem;
      font-weight: 600;
      color: var(--accent);
    }}
    .notes-meta {{
      font-family: var(--font-mono);
      font-size: 0.74rem;
      color: var(--text-muted);
    }}
    .notes-body {{
      margin: 0;
      flex: 1;
      overflow-y: auto;
      white-space: pre-wrap;
      font-family: var(--font-sans);
      font-size: 0.92rem;
      line-height: 1.72;
      color: var(--text-secondary);
    }}
    .footer-nav {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 1rem;
      padding: 0.75rem 1.5rem;
      background: var(--bg-surface);
      border-top: 1px solid var(--border-subtle);
      flex-wrap: wrap;
    }}
    .nav-group {{
      display: flex;
      align-items: center;
      gap: 0.6rem;
    }}
    .slide-counter {{
      font-family: var(--font-mono);
      font-size: 0.86rem;
      color: var(--text-secondary);
      min-width: 4.5rem;
      text-align: center;
    }}
    .slide-select {{
      background: var(--bg-elevated);
      color: var(--text-primary);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 0.4rem 0.6rem;
      font-size: 0.82rem;
      max-width: 280px;
    }}
    .shortcut-hint {{
      font-size: 0.78rem;
      color: var(--text-muted);
    }}
    .shortcut-hint kbd {{
      font-family: var(--font-mono);
      font-size: 0.72rem;
      background: var(--bg-elevated);
      border: 1px solid var(--border-subtle);
      border-radius: 4px;
      padding: 0.1rem 0.35rem;
      color: var(--text-primary);
    }}
    @media (max-width: 960px) {{
      .workspace {{
        grid-template-columns: 1fr;
      }}
      .slide {{
        padding: 1.6rem 1.4rem;
        min-height: 52vh;
      }}
      .notes-pane {{
        max-height: 34vh;
      }}
    }}
  </style>
</head>
<body>
  <div class="progress-track" aria-hidden="true">
    <div id="progress-fill" class="progress-fill"></div>
  </div>

  <header class="hud-bar" data-testid="presenter-hud">
    <div class="hud-brand">
      <span class="hud-badge">Offline Presenter · v{safe_ver}</span>
      <span class="hud-title" title="{safe_title}">{safe_title}</span>
    </div>
    <div class="hud-controls">
      <div class="dual-timer" data-testid="dual-timer" aria-label="Slidev-style dual presenter timer">
        <div class="timer-block">
          <span class="timer-label">总倒计时 (Global)</span>
          <span id="global-timer" class="timer-value">{initial_global}</span>
        </div>
        <div class="timer-block">
          <span class="timer-label">本页计时 (Slide)</span>
          <span id="slide-timer" class="timer-value">00:00</span>
        </div>
        <button id="timer-toggle" class="btn" type="button" title="开始或暂停计时 (T)">开始 (T)</button>
        <button id="timer-reset" class="btn" type="button" title="重置计时器 (R)">重置</button>
      </div>
      <button id="notes-toggle" class="btn is-active" type="button" title="展开/收起讲者提词备注 (N)">讲者提词 (N)</button>
      <button id="theme-toggle" class="btn" type="button" title="切换暗色/纸面主题 (P)">纸面模式 (P)</button>
    </div>
  </header>

  <main id="workspace" class="workspace">
    <div class="stage-wrap" data-testid="presenter-stage">
{slides_markup}
    </div>

    <aside id="speaker-notes-pane" class="notes-pane" data-testid="speaker-notes-pane" aria-label="讲者提词备注">
      <div class="notes-header">
        <h2 class="notes-title">讲者提词备注 (Speaker Notes)</h2>
        <span id="notes-slide-badge" class="notes-meta">01 / {total_slides:02d}</span>
      </div>
      <pre id="speaker-notes-body" class="notes-body"></pre>
    </aside>
  </main>

  <footer class="footer-nav">
    <div class="nav-group">
      <button id="btn-prev" class="btn" type="button">← 上一页</button>
      <span id="slide-counter" class="slide-counter">01 / {total_slides:02d}</span>
      <button id="btn-next" class="btn" type="button">下一页 →</button>
      <select id="slide-jump" class="slide-select" aria-label="跳转至指定幻灯片">
{options_markup}
      </select>
    </div>
    <div class="shortcut-hint">
      快捷键：<kbd>←</kbd> <kbd>→</kbd> <kbd>Space</kbd> 翻页 · <kbd>N</kbd> 讲者提词 · <kbd>T</kbd> 计时启停 · <kbd>R</kbd> 重置 · <kbd>P</kbd> 暗色/纸面 · 源码 <code>{safe_path}</code> @ <code>{safe_commit}</code> ({safe_gen})
    </div>
  </footer>

  <script>
    (function () {{
      "use strict";
      var TARGET_SECONDS = {target_seconds};
      var slides = Array.prototype.slice.call(document.querySelectorAll(".slide"));
      var total = slides.length;
      var current = 0;

      var progressFill = document.getElementById("progress-fill");
      var slideCounter = document.getElementById("slide-counter");
      var notesBadge = document.getElementById("notes-slide-badge");
      var notesBody = document.getElementById("speaker-notes-body");
      var slideJump = document.getElementById("slide-jump");
      var workspace = document.getElementById("workspace");
      var notesToggle = document.getElementById("notes-toggle");
      var themeToggle = document.getElementById("theme-toggle");
      var globalTimerEl = document.getElementById("global-timer");
      var slideTimerEl = document.getElementById("slide-timer");
      var timerToggleBtn = document.getElementById("timer-toggle");
      var timerResetBtn = document.getElementById("timer-reset");

      var timerRunning = false;
      var globalElapsed = 0;
      var slideElapsed = 0;
      var timerHandle = null;

      function pad2(n) {{
        return (n < 10 ? "0" : "") + String(n);
      }}

      function formatClock(totalSecs) {{
        var neg = totalSecs < 0;
        var abs = Math.abs(Math.floor(totalSecs));
        var mins = Math.floor(abs / 60);
        var secs = abs % 60;
        return (neg ? "-" : "") + pad2(mins) + ":" + pad2(secs);
      }}

      function renderTimers() {{
        var remaining = TARGET_SECONDS - globalElapsed;
        globalTimerEl.textContent = formatClock(remaining);
        globalTimerEl.classList.remove("is-warn", "is-over");
        if (remaining < 0) {{
          globalTimerEl.classList.add("is-over");
        }} else if (remaining <= 900) {{
          globalTimerEl.classList.add("is-warn");
        }}
        slideTimerEl.textContent = formatClock(slideElapsed);
      }}

      function toggleTimer() {{
        timerRunning = !timerRunning;
        timerToggleBtn.textContent = timerRunning ? "暂停 (T)" : "开始 (T)";
        timerToggleBtn.classList.toggle("is-active", timerRunning);
        if (timerRunning && !timerHandle) {{
          timerHandle = window.setInterval(function () {{
            globalElapsed += 1;
            slideElapsed += 1;
            renderTimers();
          }}, 1000);
        }} else if (!timerRunning && timerHandle) {{
          window.clearInterval(timerHandle);
          timerHandle = null;
        }}
      }}

      function resetTimers() {{
        globalElapsed = 0;
        slideElapsed = 0;
        renderTimers();
      }}

      function toggleNotes() {{
        var collapsed = workspace.classList.toggle("notes-collapsed");
        notesToggle.classList.toggle("is-active", !collapsed);
      }}

      function toggleTheme() {{
        var htmlEl = document.documentElement;
        var next = htmlEl.getAttribute("data-theme") === "paper" ? "dark" : "paper";
        htmlEl.setAttribute("data-theme", next);
        themeToggle.textContent = next === "paper" ? "暗色模式 (P)" : "纸面模式 (P)";
      }}

      function showSlide(index, resetSlideClock) {{
        if (total === 0) return;
        var clamped = Math.max(0, Math.min(total - 1, index));
        current = clamped;
        slides.forEach(function (el, idx) {{
          var active = idx === current;
          el.classList.toggle("is-active", active);
          el.hidden = !active;
        }});
        var label = pad2(current + 1) + " / " + pad2(total);
        slideCounter.textContent = label;
        notesBadge.textContent = label;
        slideJump.value = String(current);
        progressFill.style.width = (((current + 1) / total) * 100).toFixed(2) + "%";

        var noteSource = slides[current].querySelector(".slide-note-source");
        notesBody.textContent = noteSource ? noteSource.textContent : "";

        if (resetSlideClock) {{
          slideElapsed = 0;
          renderTimers();
        }}
        if (window.history && window.history.replaceState) {{
          window.history.replaceState(null, "", "#slide-" + (current + 1));
        }}
      }}

      document.getElementById("btn-prev").addEventListener("click", function () {{
        showSlide(current - 1, true);
      }});
      document.getElementById("btn-next").addEventListener("click", function () {{
        showSlide(current + 1, true);
      }});
      slideJump.addEventListener("change", function (evt) {{
        showSlide(parseInt(evt.target.value, 10) || 0, true);
      }});
      notesToggle.addEventListener("click", toggleNotes);
      themeToggle.addEventListener("click", toggleTheme);
      timerToggleBtn.addEventListener("click", toggleTimer);
      timerResetBtn.addEventListener("click", resetTimers);

      document.addEventListener("keydown", function (evt) {{
        var tag = evt.target && evt.target.tagName ? evt.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "textarea" || tag === "select") {{
          return;
        }}
        if (evt.key === "ArrowRight" || evt.key === "PageDown" || evt.key === " " || evt.code === "Space") {{
          evt.preventDefault();
          showSlide(current + 1, true);
        }} else if (evt.key === "ArrowLeft" || evt.key === "PageUp") {{
          evt.preventDefault();
          showSlide(current - 1, true);
        }} else if (evt.key === "Home") {{
          evt.preventDefault();
          showSlide(0, true);
        }} else if (evt.key === "End") {{
          evt.preventDefault();
          showSlide(total - 1, true);
        }} else if (evt.key === "n" || evt.key === "N") {{
          evt.preventDefault();
          toggleNotes();
        }} else if (evt.key === "t" || evt.key === "T") {{
          evt.preventDefault();
          toggleTimer();
        }} else if (evt.key === "r" || evt.key === "R") {{
          evt.preventDefault();
          resetTimers();
        }} else if (evt.key === "p" || evt.key === "P") {{
          evt.preventDefault();
          toggleTheme();
        }}
      }});

      var hashMatch = /^#slide-(\\d+)$/.exec(window.location.hash || "");
      var startIdx = hashMatch ? (parseInt(hashMatch[1], 10) - 1) : 0;
      renderTimers();
      showSlide(startIdx, false);
    }})();
  </script>
</body>
</html>
"""


def export_offline_presenter_html(
    repo_root: Path,
    manuscript_id: str | None = None,
    target_minutes: int = 150,
) -> dict[str, Any]:
    """Build a 100% self-contained, zero-CDN, single-file offline HTML presenter."""
    if isinstance(target_minutes, bool) or not isinstance(target_minutes, int) or target_minutes <= 0:
        raise ValueError("target_minutes must be a positive integer")

    root = repo_root.resolve()
    resolved_id, rel_path, title, content = _resolve_manuscript_source(root, manuscript_id)

    budget = audit_budget_markdown(content, target_minutes=target_minutes, source_label=rel_path)
    sources = audit_sources(root)
    rehearsal = audit_rehearsal(root)
    commit_sha = get_git_commit_sha(root)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sections = _split_top_sections(content)

    verified_ids = [
        s["source_id"]
        for s in sources["sources"]
        if str(s.get("status", "")).lower().startswith("verified")
        or str(s.get("status", "")).lower() in {"pass", "confirmed"}
    ]
    pending_ids = [s["source_id"] for s in sources["sources"] if s["source_id"] not in verified_ids]

    slide_records: list[dict[str, Any]] = []

    # Slide 1: Cover & Control Summary
    slide_records.append(
        {
            "kicker": "COVER · 零依赖单文件离线演讲台",
            "heading": title,
            "time_badge": f"{budget['computed_minutes']}/{budget['target_minutes']} 分钟 · {budget['status']}",
            "lead": "离线单文件 HTML 演讲与提词交付包（支持断网放映、Slidev 双计时器与讲者备注面板）。",
            "meta_cards": [
                {"label": "主讲稿来源", "value": rel_path},
                {
                    "label": "时间预算核验",
                    "value": f"{budget['computed_minutes']}/{budget['target_minutes']} 分钟（{len(budget['sections'])} 段 · {budget['status']}）",
                },
                {
                    "label": "来源溯源台账",
                    "value": f"已核验 {sources['verified']}/{sources['total']}（待核 {sources['pending']} · 错误 {sources['errors']}）",
                },
                {"label": "仓库基线与生成时间", "value": f"{commit_sha[:12]} · {generated_at}"},
            ],
            "bullets": [],
            "cues": [],
            "callout": "操作提示：按 → / Space 翻页，按 N 展开/收起讲者提词备注，按 T 启动/暂停双计时器，按 P 切换暗色/纸面主题。",
            "speaker_note": "\n".join(
                [
                    f"讲者封面提示｜主讲稿：{rel_path}",
                    f"时间预算核验：{budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟，共 {len(budget['sections'])} 段）",
                    f"来源核验概览：已核验 {sources['verified']}/{sources['total']}，待核 {sources['pending']}，结构错误 {sources['errors']}",
                    "纪律提醒：未核实（needs_verification）条目不得在口播中升级为已核实史实；断网时按末页降级卡片无缝切换。",
                ]
            ),
        }
    )

    # Slides 2..N+1: One slide per lecture heading
    for idx, sec in enumerate(sections, start=1):
        note_lines = [f"第 {idx}/{len(sections)} 节｜{sec['heading']}"]
        if sec["time_badge"]:
            note_lines.append(f"时间预算：{sec['time_badge']}")
        if sec["cues"]:
            note_lines.append(f"舞台/互动提示：{' '.join(sec['cues'])}")
        note_lines.extend(["", "口播提词摘录：", sec["speaker_excerpt"]])
        slide_records.append(
            {
                "kicker": f"SECTION {idx:02d} / {len(sections):02d}",
                "heading": sec["heading"],
                "time_badge": sec["time_badge"],
                "lead": "",
                "meta_cards": [],
                "bullets": list(sec["highlights"][:5]),
                "cues": list(sec["cues"][:4]),
                "callout": "",
                "speaker_note": "\n".join(note_lines),
            }
        )

    # Provenance Summary Slide
    verified_preview = ", ".join(verified_ids) if verified_ids else "暂无"
    pending_preview = (
        (", ".join(pending_ids[:8]) + (f" 等共 {len(pending_ids)} 项" if len(pending_ids) > 8 else ""))
        if pending_ids
        else "无（全部来源均已完成核验）"
    )
    slide_records.append(
        {
            "kicker": "PROVENANCE · 溯源核验摘要",
            "heading": f"溯源核验与证明边界摘要（{sources['verified']}/{sources['total']}）",
            "time_badge": f"已核验 {sources['verified']}/{sources['total']}",
            "lead": "严格区分可证明事实（can_prove）与不可外推边界（cannot_prove），保障问答环节诚实可复核。",
            "meta_cards": [
                {"label": "来源总数", "value": f"{sources['total']} 条"},
                {"label": "已核验来源", "value": f"{sources['verified']}/{sources['total']}"},
                {"label": "待复核来源", "value": f"{sources['pending']} 条"},
                {"label": "结构校验错误", "value": f"{sources['errors']} 条"},
            ],
            "bullets": [
                f"已公开可定位来源：{verified_preview}",
                f"待补证 / 限制边界条目：{pending_preview}",
            ],
            "cues": [],
            "callout": "原则：所有 needs_verification 来源仅作个人经验或待核线索说明，严禁升级为已证实史实。",
            "speaker_note": (
                f"溯源提醒：当前来源台账已核验 {sources['verified']}/{sources['total']}（结构错误 {sources['errors']}）。"
                "问答环节如听众追问史料出处或代码版本，请直接对照 sources.yaml 的证明边界诚实作答。"
            ),
        }
    )

    # Offline Fallback Guidance Slide
    cases = rehearsal.get("cases") or []
    fallback_bullets: list[str] = []
    if cases:
        for case in cases:
            fallback_bullets.append(
                f"{case['name']}（状态：{case['status']}）：{case['fallback_plan']}"
            )
    else:
        fallback_bullets.append("本讲稿未关联外部实机演示，如遇投影或网络故障请直接切换纸面阅读与板书推理。")

    drift_status = str(rehearsal.get("drift_status") or "UNKNOWN")
    flow_cards_url = rehearsal.get("flow_cards_url")
    fb_meta: list[dict[str, str]] = [
        {"label": "现场演练场景数", "value": f"{len(cases)} 个"},
        {"label": "版本漂移状态", "value": drift_status},
    ]
    if flow_cards_url:
        fb_meta.append({"label": "离线流程纸卡", "value": str(flow_cards_url)})

    slide_records.append(
        {
            "kicker": "OFFLINE FALLBACK · 断网与实机降级指南",
            "heading": "现场演示与断网降级速查卡（Offline Fallback Deck）",
            "time_badge": "15 秒止损切换原则",
            "lead": "本文件零外部 CDN、零后端依赖，可直接在任意浏览器离线打开；实机演示异常时立即按以下预案切入。",
            "meta_cards": fb_meta,
            "bullets": fallback_bullets,
            "cues": [],
            "callout": "应急口播纪律：若现场网络中断、加载项未响应或权限受阻，现场排错不超过 15 秒，直接切入离线静态演示页/流程纸卡并保持核心教学论证不断档。",
            "speaker_note": (
                "应急降级口播：若现场网络中断、加载项未响应或系统权限弹窗受阻，不现场排错超过 15 秒，"
                "直接切入离线高清录屏或静态步骤卡片并继续核心教学论证。"
            ),
        }
    )

    html_doc = _render_offline_presenter_html(
        title=title,
        rel_path=rel_path,
        commit_sha=commit_sha,
        generated_at=generated_at,
        target_minutes=target_minutes,
        slide_records=slide_records,
    )

    if manuscript_id is None or not str(manuscript_id).strip():
        filename = "presenter-offline.html"
    else:
        safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", resolved_id).strip("-")
        filename = f"{safe_slug}-presenter-offline.html" if safe_slug else "presenter-offline.html"

    html_bytes = len(html_doc.encode("utf-8"))
    return {
        "format": "presenter-html",
        "filename": filename,
        "manuscript_id": resolved_id,
        "manuscript_path": rel_path,
        "title": title,
        "generated_at": generated_at,
        "commit_sha": commit_sha,
        "slide_count": len(slide_records),
        "speaker_note_count": len(slide_records),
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
        "html": html_doc,
        "bytes": html_bytes,
    }
