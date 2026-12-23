"""Operationalized Role-5 (`text-master`) linter for lecture scripts and academic drafts.

Pure Python stdlib + leaf `report_paper.text_utils` ONLY (strict Axiom-1 DAG leaf).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from report_paper.text_utils import (
    FENCED_BLOCK_RE,
    HEADING_MARKUP_RE,
    HORIZONTAL_RULE_RE,
    count_readable_chars,
    readable_text,
)

ALLOWED_LINT_MODES: tuple[str, ...] = ("lecture_spoken", "academic_paper")

LONG_SENTENCE_THRESHOLDS: dict[str, int] = {
    "lecture_spoken": 48,
    "academic_paper": 75,
}

# (phrase, spoken_replacement, academic_replacement)
AI_CLICHE_RULES: tuple[tuple[str, str, str], ...] = (
    ("总而言之", "把话收回来 / 说到底", "综上，本文认为 / 由此可见"),
    ("综上所述", "前面说了三点，落到一句话", "基于上述分析 / 综合前文证据"),
    ("值得注意的是", "这里有一个容易被忽略的细节", "需要指出的是 / 值得留意的是"),
    ("不仅如此", "往深里走一步 / 还不止这样", "进一步看 / 在此基础上"),
    ("不难发现", "我们看材料就能发现 / 对比一下会看到", "从材料可见 / 证据表明"),
    ("赋能", "助力 / 帮教师做好…… / 支撑", "支持 / 辅助 / 促进（需说明具体机制）"),
    ("抓手", "切入点 / 具体的教学动作", "关键变量 / 操作路径"),
    ("底层逻辑", "背后的判断标准 / 根本原因", "内在机制 / 核心理据"),
    ("闭环", "从设计到复核走通 / 完整链路", "完整流程 / 反馈循环"),
    ("痛点", "具体卡点 / 最难跨过去的一步", "核心困境 / 实践难点"),
    ("降维打击", "明显拉开了差距 / 换了种做法", "结构性优势（避免夸张修辞）"),
    ("生态", "日常教研环境 / 配套条件", "制度环境 / 支撑体系"),
    ("显而易见", "从这个例子能看出", "在给定条件下可推知（避免武断）"),
    ("不可否认", "确实如此 / 必须承认", "诚然 / 需要承认的是"),
)

# Anxiety-selling or absolutist phrases prohibited across both modes
BANNED_TROPE_RULES: tuple[tuple[str, str, str], ...] = (
    ("不学AI就会被淘汰", "改为说明具体场景下 AI 能帮教师省下哪一步工作", "删去焦虑修辞，改以可核查的能力边界表述"),
    ("不用AI就会被淘汰", "改为说明具体场景下 AI 能帮教师省下哪一步工作", "删去焦虑修辞，改以可核查的能力边界表述"),
    ("一键替代教师", "AI 可以起草初稿，判断与核验仍由教师完成", "AI 承担辅助生成，教学决策权仍归属教师"),
    ("彻底取代老师", "AI 可以起草初稿，判断与核验仍由教师完成", "AI 承担辅助生成，教学决策权仍归属教师"),
    ("百分百提分", "删去绝对化承诺，改写为可观察的课堂学习动作", "删去绝对化断言，补充样本与研究限定条件"),
    ("颠覆一切教育", "技术会改变部分备课与呈现方式，但学科内核不变", "限定技术影响的具体范围，避免全称断言"),
)

_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_FENCE_LINE_RE = re.compile(r"^\s*(?:```|~~~)")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")
_TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
_SENTENCE_SPLIT_RE = re.compile(r"([^。！？!?]+[。！？!?]?)")
_DATA_ANCHOR_RE = re.compile(r"(?:(?<!\d)\d{4}\s*年|(?<!\d)\d+(?:\.\d+)?%)")
_QUOTE_SPAN_RE = re.compile(r"(?:「[^」]{2,}」|“[^”]{2,}”)")
_BLOCKQUOTE_LINE_RE = re.compile(r"^\s{0,3}>\s*\S+")
_QUESTION_MARK_RE = re.compile(r"[？?]")


def _strip_comments_preserve_lines(text: str) -> str:
    """Replace HTML comments with equivalent newlines so 1-based line numbers remain exact."""
    return _HTML_COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _snippet_around(line_text: str, start: int, end: int, radius: int = 16) -> str:
    left = max(0, start - radius)
    right = min(len(line_text), end + radius)
    snippet = line_text[left:right].strip()
    if left > 0:
        snippet = f"…{snippet}"
    if right < len(line_text):
        snippet = f"{snippet}…"
    return snippet


def _scan_cliches(clean_lines: list[str], mode: str) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    in_fence = False
    is_spoken = mode == "lecture_spoken"

    for lineno, line in enumerate(clean_lines, start=1):
        if _FENCE_LINE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or not line.strip():
            continue

        line_hits: list[tuple[int, dict[str, Any]]] = []
        for phrase, spoken_rep, academic_rep in AI_CLICHE_RULES:
            for match in re.finditer(re.escape(phrase), line):
                line_hits.append(
                    (
                        match.start(),
                        {
                            "line": lineno,
                            "phrase": phrase,
                            "category": "ai_cliche",
                            "replacement": spoken_rep if is_spoken else academic_rep,
                            "context": _snippet_around(line, match.start(), match.end()),
                        },
                    )
                )

        for phrase, spoken_rep, academic_rep in BANNED_TROPE_RULES:
            for match in re.finditer(re.escape(phrase), line):
                line_hits.append(
                    (
                        match.start(),
                        {
                            "line": lineno,
                            "phrase": phrase,
                            "category": "banned_trope",
                            "replacement": spoken_rep if is_spoken else academic_rep,
                            "context": _snippet_around(line, match.start(), match.end()),
                        },
                    )
                )

        line_hits.sort(key=lambda pair: pair[0])
        hits.extend(item for _, item in line_hits)

    return hits


def _scan_sentences(clean_lines: list[str], threshold: int) -> tuple[list[dict[str, Any]], int, float]:
    """Split prose lines into sentences and flag those exceeding `threshold` readable chars."""
    long_sentences: list[dict[str, Any]] = []
    sentence_lengths: list[int] = []
    in_fence = False

    for lineno, raw_line in enumerate(clean_lines, start=1):
        if _FENCE_LINE_RE.match(raw_line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        stripped = raw_line.strip()
        if not stripped:
            continue
        if HEADING_MARKUP_RE.match(raw_line) or HORIZONTAL_RULE_RE.match(raw_line):
            continue
        if _TABLE_SEP_RE.match(raw_line) or _TABLE_ROW_RE.match(raw_line):
            continue

        prose_line = readable_text(raw_line).strip()
        if not prose_line:
            continue

        for match in _SENTENCE_SPLIT_RE.finditer(prose_line):
            segment = match.group(1).strip()
            if not segment:
                continue
            seg_len = count_readable_chars(segment)
            if seg_len < 4:
                continue
            sentence_lengths.append(seg_len)
            if seg_len > threshold:
                snippet = segment if len(segment) <= 84 else f"{segment[:84].rstrip()}…"
                long_sentences.append(
                    {
                        "line": lineno,
                        "length": seg_len,
                        "threshold": threshold,
                        "snippet": snippet,
                    }
                )

    sentence_count = len(sentence_lengths)
    avg_len = round(sum(sentence_lengths) / sentence_count, 1) if sentence_count else 0.0
    return long_sentences, sentence_count, avg_len


def _count_quotes(clean_lines: list[str]) -> int:
    count = 0
    in_fence = False
    for raw_line in clean_lines:
        if _FENCE_LINE_RE.match(raw_line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if _BLOCKQUOTE_LINE_RE.match(raw_line):
            count += 1
        count += len(_QUOTE_SPAN_RE.findall(raw_line))
    return count


def lint_text(text: str, mode: str = "lecture_spoken") -> dict[str, Any]:
    """Lint lecture or academic prose using Role-5 (`text-master`) rules."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Field 'text' is required and must be a non-empty string")
    if not isinstance(mode, str) or mode.strip() not in ALLOWED_LINT_MODES:
        raise ValueError("Field 'mode' must be 'lecture_spoken' or 'academic_paper'")
    normalized_mode = mode.strip()
    threshold = LONG_SENTENCE_THRESHOLDS[normalized_mode]

    stripped_comments = _strip_comments_preserve_lines(text)
    clean_lines = stripped_comments.splitlines()

    cliches = _scan_cliches(clean_lines, normalized_mode)
    long_sentences, sentence_count, avg_sentence_length = _scan_sentences(clean_lines, threshold)

    prose = readable_text(FENCED_BLOCK_RE.sub("\n", stripped_comments))
    char_count = count_readable_chars(stripped_comments)
    estimated_minutes = round(char_count / 220.0, 1)
    question_count = len(_QUESTION_MARK_RE.findall(prose))
    data_anchor_count = len(_DATA_ANCHOR_RE.findall(prose))
    quote_count = _count_quotes(clean_lines)

    ai_cliche_hits = [item for item in cliches if item["category"] == "ai_cliche"]
    banned_trope_hits = [item for item in cliches if item["category"] == "banned_trope"]

    # Deterministic scoring (0..100)
    score = 100.0
    score -= min(30.0, len(banned_trope_hits) * 12.0)
    score -= min(28.0, len(ai_cliche_hits) * 4.5)

    if long_sentences:
        long_ratio = len(long_sentences) / max(1, sentence_count)
        long_penalty = min(25.0, long_ratio * 75.0 + min(len(long_sentences), 5) * 1.5)
        score -= long_penalty

    suggestions: list[str] = []

    if banned_trope_hits:
        phrases = "、".join(dict.fromkeys(h["phrase"] for h in banned_trope_hits))
        suggestions.append(
            f"【高优先级·禁语清零】检测到 {len(banned_trope_hits)} 处焦虑营销/绝对化表述（{phrases}），请立刻改为有证据边界的克制表述。"
        )

    if ai_cliche_hits:
        top_phrases = "、".join(list(dict.fromkeys(h["phrase"] for h in ai_cliche_hits))[:5])
        suggestions.append(
            f"【去 AI 味】检测到 {len(ai_cliche_hits)} 处高频套话（{top_phrases}），建议替换为具体动词或自然口播过渡。"
        )

    if long_sentences:
        max_len = max(item["length"] for item in long_sentences)
        suggestions.append(
            f"【断句节奏】共 {len(long_sentences)} 句超过 {threshold} 字阈值（最长 {max_len} 字），"
            + (
                "建议按“一气呵成 20–38 字”拆成短句，避免台上换气困难。"
                if normalized_mode == "lecture_spoken"
                else "建议拆分多层定语长句，使主干与限定条件各自清晰。"
            )
        )

    if char_count >= 120:
        if normalized_mode == "lecture_spoken":
            if question_count == 0:
                score -= 5.0
                suggestions.append("【现场互动】当前文本未检测到问句（？），建议补充 1–2 处面向听众的设问或追问以拉回注意力。")
            if data_anchor_count == 0 and quote_count == 0:
                score -= 4.0
                suggestions.append("【锚点密度】缺少具体年份/比例（如 1776年、60%）或金句引语，建议增加 1–2 个可记忆锚点。")
        else:
            if sentence_count >= 6 and (question_count / sentence_count) > 0.15:
                score -= 5.0
                suggestions.append("【学术语体】问句占比偏高，学术模式建议以审慎陈述句与限定条件表达论断。")
            if data_anchor_count == 0 and quote_count == 0:
                score -= 4.0
                suggestions.append("【实证锚点】未检测到具体年代、统计比例或引语，建议补充可定位文献与量化坐标。")

    if not suggestions:
        suggestions.append(
            "文本干净利落：无高频 AI 套话与禁语，句长节奏与锚点密度均符合当前模式要求。"
        )

    style_score = int(round(max(0.0, min(100.0, score))))
    if style_score >= 88:
        grade = "A"
    elif style_score >= 72:
        grade = "B"
    else:
        grade = "C"

    metrics: dict[str, Any] = {
        "char_count": char_count,
        "estimated_minutes": estimated_minutes,
        "sentence_count": sentence_count,
        "avg_sentence_length": avg_sentence_length,
        "question_count": question_count,
        "data_anchor_count": data_anchor_count,
        "quote_count": quote_count,
        "cliche_count": len(cliches),
        "long_sentence_count": len(long_sentences),
    }

    return {
        "mode": normalized_mode,
        "mode_label": "讲座口播模式" if normalized_mode == "lecture_spoken" else "学术文章模式",
        "threshold_chars": threshold,
        "style_score": style_score,
        "grade": grade,
        "char_count": char_count,
        "estimated_minutes": estimated_minutes,
        "metrics": metrics,
        "cliches": cliches,
        "long_sentences": long_sentences,
        "suggestions": suggestions,
    }


def lint_file(file_path: Path, mode: str = "lecture_spoken") -> dict[str, Any]:
    """Read a UTF-8 text/Markdown file and lint it with `lint_text`."""
    resolved = file_path.expanduser().resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    text = resolved.read_text(encoding="utf-8")
    report = lint_text(text, mode=mode)
    report["file"] = str(file_path)
    return report


def format_lint_report(report: dict[str, Any]) -> str:
    """Format a lint report dict into a concise human-readable terminal summary."""
    metrics = report["metrics"]
    header_file = f" · {report['file']}" if report.get("file") else ""
    lines = [
        f"Text-Master Linter ({report['mode_label']}){header_file}",
        "=" * 72,
        f"Style Score: {report['style_score']}/100 (Grade {report['grade']})",
        (
            f"Metrics: {metrics['char_count']} readable chars (~{metrics['estimated_minutes']} min @ 220 cpm) | "
            f"{metrics['sentence_count']} sentences (avg {metrics['avg_sentence_length']} chars)"
        ),
        (
            f"Anchors: questions={metrics['question_count']}, "
            f"data/years={metrics['data_anchor_count']}, quotes={metrics['quote_count']}"
        ),
        (
            f"Findings: {metrics['cliche_count']} clichés/tropes, "
            f"{metrics['long_sentence_count']} long sentences (>{report['threshold_chars']} chars)"
        ),
    ]

    if report["cliches"]:
        lines.append("-" * 72)
        lines.append("AI Clichés / Banned Tropes (showing up to 12):")
        for hit in report["cliches"][:12]:
            lines.append(
                f"  L{hit['line']:<4} [{hit['phrase']}] -> {hit['replacement']}  ({hit['context']})"
            )

    if report["long_sentences"]:
        lines.append("-" * 72)
        lines.append("Long Sentences (showing up to 10):")
        for item in report["long_sentences"][:10]:
            lines.append(
                f"  L{item['line']:<4} ({item['length']} chars) {item['snippet']}"
            )

    lines.append("-" * 72)
    lines.append("Suggestions:")
    for idx, suggestion in enumerate(report["suggestions"], start=1):
        lines.append(f"  {idx}. {suggestion}")

    return "\n".join(lines)


__all__ = [
    "AI_CLICHE_RULES",
    "ALLOWED_LINT_MODES",
    "BANNED_TROPE_RULES",
    "LONG_SENTENCE_THRESHOLDS",
    "format_lint_report",
    "lint_file",
    "lint_text",
]
