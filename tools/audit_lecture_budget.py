#!/usr/bin/env python3
"""Recalculate lecture timing and readable-text estimates from Markdown.

The script validates schedule intervals, counts text under timed headings, and
estimates speaking time from an explicit characters-per-minute assumption. It
does not measure rehearsal time or claim that the assumed rate is empirical.

Counting convention:
* timed and untimed Markdown headings are excluded;
* fenced code blocks and square-bracketed stage/interaction cues are excluded;
* Markdown link labels are retained, while URLs and Markdown styling are
  removed; list markers and other formatting are not counted;
* the reported count is non-whitespace Unicode code points, not a count of
  Chinese Han characters or a linguistic word count.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence


ROOT = Path(__file__).resolve().parents[1]
LECTURE_DIR = ROOT / "outputs" / "ai-history-lecture"
VARIANT_PATHS = {
    "standard": LECTURE_DIR / "讲座成稿.md",
    "chongqing": LECTURE_DIR / "讲座成稿_重庆赛课优化版.md",
}

HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
RANGE_RE = re.compile(
    r"(?P<start>\d{1,3})\s*(?:–|—|-|至|~|～)\s*"
    r"(?P<end>\d{1,3})\s*(?:分钟|分|m\b)",
    re.IGNORECASE,
)
FENCED_BLOCK_RE = re.compile(r"(?ms)^\s*```[^\n]*\n.*?^\s*```\s*$")
INLINE_LINK_RE = re.compile(r"!?(?:\[([^\]]*)\])\(([^)]*)\)")
HTML_TAG_RE = re.compile(r"</?(?:br|p|div|span|em|strong)(?:\s[^>]*)?>", re.I)
STAGE_CUE_RE = re.compile(r"\[[^\]]*\]", re.S)
HEADING_MARKUP_RE = re.compile(r"^\s{0,3}#{1,6}\s+.*$", re.M)
HORIZONTAL_RULE_RE = re.compile(r"(?m)^\s*(?:[-*_]\s*){3,}$")
LIST_MARKER_RE = re.compile(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+")
BLOCKQUOTE_MARKER_RE = re.compile(r"(?m)^\s{0,3}>\s?")
MARKDOWN_DECORATION_RE = re.compile(r"(?:\*\*|__|~~|`|\*|_)")


@dataclass(frozen=True)
class Segment:
    start_minute: int
    end_minute: int
    title: str
    readable_codepoints: int
    estimated_reading_minutes: float

    @property
    def duration_minutes(self) -> int:
        return self.end_minute - self.start_minute


class BudgetError(ValueError):
    """Raised when a lecture file cannot produce a valid schedule report."""


def readable_text(markdown: str) -> str:
    """Remove structural Markdown and stage directions, retaining prose."""
    text = FENCED_BLOCK_RE.sub("\n", markdown)
    text = INLINE_LINK_RE.sub(lambda match: match.group(1), text)
    text = STAGE_CUE_RE.sub(" ", text)
    text = HEADING_MARKUP_RE.sub("\n", text)
    text = HORIZONTAL_RULE_RE.sub("\n", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = LIST_MARKER_RE.sub("", text)
    text = BLOCKQUOTE_MARKER_RE.sub("", text)
    text = MARKDOWN_DECORATION_RE.sub("", text)
    return text


def count_readable_codepoints(markdown: str) -> int:
    """Count remaining non-whitespace Unicode code points."""
    return sum(not character.isspace() for character in readable_text(markdown))


def _timed_headings(lines: Sequence[str]) -> list[tuple[int, int, int, int, str]]:
    found: list[tuple[int, int, int, int, str]] = []
    for line_number, line in enumerate(lines):
        heading = HEADING_RE.match(line)
        if not heading:
            continue
        time_range = RANGE_RE.search(heading.group(2))
        if not time_range:
            continue
        start = int(time_range.group("start"))
        end = int(time_range.group("end"))
        found.append((len(heading.group(1)), line_number, start, end, heading.group(2).strip()))
    if not found:
        return []
    # A localized manuscript may have timed subheadings for lecture/activity
    # slices inside each module. Use only the shallowest timed heading level
    # as the actual schedule partition; nested ranges remain explanatory text.
    schedule_level = min(item[0] for item in found)
    return [item for item in found if item[0] == schedule_level]


def validate_schedule(segments: Sequence[Segment], expected_minutes: int = 150) -> None:
    if not segments:
        raise BudgetError("未找到带时间区间的 Markdown 标题（例如 ## 0–10分钟｜开场）")

    for index, segment in enumerate(segments):
        if segment.end_minute <= segment.start_minute:
            raise BudgetError(
                f"无效时间区间 {segment.start_minute}–{segment.end_minute}：终点必须大于起点"
            )
        if index:
            previous = segments[index - 1]
            if segment.start_minute < previous.end_minute:
                raise BudgetError(
                    f"时间段重叠：{previous.start_minute}–{previous.end_minute} 后接 "
                    f"{segment.start_minute}–{segment.end_minute}"
                )
            if segment.start_minute > previous.end_minute:
                raise BudgetError(
                    f"时间段有空档：{previous.end_minute}–{segment.start_minute} 分钟未分配"
                )

    if segments[0].start_minute != 0:
        raise BudgetError(f"预算必须从 0 分钟开始，实际从 {segments[0].start_minute} 开始")
    if segments[-1].end_minute != expected_minutes:
        raise BudgetError(
            f"预算终点应为 {expected_minutes} 分钟，实际为 {segments[-1].end_minute} 分钟"
        )
    total = sum(segment.duration_minutes for segment in segments)
    if total != expected_minutes:
        raise BudgetError(f"分段时长合计应为 {expected_minutes} 分钟，实际为 {total} 分钟")


def _segment_body_end(
    lines: Sequence[str],
    *,
    line_number: int,
    schedule_level: int,
    next_timed_line: int | None,
) -> int:
    """Stop a segment at its next partition or an untimed peer/ancestor.

    This excludes non-spoken appendices placed after the final timed section,
    while allowing nested subsections inside the section to remain in scope.
    """
    limit = next_timed_line if next_timed_line is not None else len(lines)
    for candidate_line in range(line_number + 1, limit):
        heading = HEADING_RE.match(lines[candidate_line])
        if heading and len(heading.group(1)) <= schedule_level:
            return candidate_line
    return limit


def analyze_markdown(
    markdown: str,
    *,
    chars_per_minute: float = 220.0,
    expected_minutes: int = 150,
) -> list[Segment]:
    if chars_per_minute <= 0:
        raise BudgetError("chars_per_minute 必须大于 0")

    lines = markdown.splitlines()
    headings = _timed_headings(lines)
    segments: list[Segment] = []
    schedule_level = headings[0][0] if headings else 1
    for index, (_level, line_number, start, end, title) in enumerate(headings):
        body_start = line_number + 1
        next_timed_line = headings[index + 1][1] if index + 1 < len(headings) else None
        body_end = _segment_body_end(
            lines,
            line_number=line_number,
            schedule_level=schedule_level,
            next_timed_line=next_timed_line,
        )
        body = "\n".join(lines[body_start:body_end])
        codepoints = count_readable_codepoints(body)
        segments.append(
            Segment(
                start_minute=start,
                end_minute=end,
                title=title,
                readable_codepoints=codepoints,
                estimated_reading_minutes=round(codepoints / chars_per_minute, 2),
            )
        )

    validate_schedule(segments, expected_minutes=expected_minutes)
    return segments


def analyze_file(
    path: Path,
    *,
    chars_per_minute: float = 220.0,
    expected_minutes: int = 150,
) -> dict[str, object]:
    if not path.is_file():
        raise FileNotFoundError(f"讲稿文件不存在：{path}")
    raw = path.read_bytes()
    try:
        markdown = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BudgetError(f"讲稿不是 UTF-8 编码：{path}") from exc

    segments = analyze_markdown(
        markdown,
        chars_per_minute=chars_per_minute,
        expected_minutes=expected_minutes,
    )
    total_codepoints = sum(segment.readable_codepoints for segment in segments)
    total_estimate = round(total_codepoints / chars_per_minute, 2)
    return {
        "input_file": str(path),
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "expected_minutes": expected_minutes,
        "chars_per_minute_assumption": chars_per_minute,
        "counting_convention": (
            "除所有 Markdown 标题、围栏代码块、方括号舞台/互动指令与格式标记外，"
            "统计正文中非空白 Unicode 码点；非汉字数、非实测朗读时长。"
        ),
        "schedule_start_minute": segments[0].start_minute,
        "schedule_end_minute": segments[-1].end_minute,
        "scheduled_minutes": sum(segment.duration_minutes for segment in segments),
        "readable_codepoints": total_codepoints,
        "estimated_reading_minutes": total_estimate,
        # This residual may include planned interaction/demo/rest time. It is
        # not an activity allocation and must not be read as unplanned time.
        "schedule_minutes_not_estimated_as_reading": round(expected_minutes - total_estimate, 2),
        "segments": [asdict(segment) | {"duration_minutes": segment.duration_minutes} for segment in segments],
    }


def resolve_variants(variant: str) -> list[tuple[str, Path]]:
    if variant == "all":
        return list(VARIANT_PATHS.items())
    return [(variant, VARIANT_PATHS[variant])]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从讲稿 Markdown 重算 150 分钟预算、正文字符数和假设语速下的朗读估算。"
    )
    parser.add_argument(
        "--variant",
        choices=("all", "standard", "chongqing"),
        default="all",
        help="审计标准稿、重庆版稿或两者（默认：all）",
    )
    parser.add_argument(
        "--chars-per-minute",
        type=float,
        default=220.0,
        help="估算用字符/分钟假设，默认 220；不是现场实测值",
    )
    parser.add_argument(
        "--expected-minutes",
        type=int,
        default=150,
        help="目标总时长，默认 150 分钟",
    )
    parser.add_argument(
        "--json-indent",
        type=int,
        default=2,
        help="JSON 缩进，传 0 可输出紧凑 JSON",
    )
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    reports: dict[str, object] = {
        "chars_per_minute_assumption": args.chars_per_minute,
        "expected_minutes": args.expected_minutes,
        "reading_time_is_estimate": True,
        "variants": {},
    }
    try:
        for variant, path in resolve_variants(args.variant):
            if not path.is_file():
                raise FileNotFoundError(
                    f"缺少 {variant} 版讲稿：{path}\n"
                    "请先添加相应讲稿，或使用 --variant standard 仅审计标准版。"
                )
            reports["variants"][variant] = analyze_file(
                path,
                chars_per_minute=args.chars_per_minute,
                expected_minutes=args.expected_minutes,
            )
    except (BudgetError, FileNotFoundError) as exc:
        print(f"预算审计失败：{exc}", file=sys.stderr)
        return 2

    indent = args.json_indent if args.json_indent > 0 else None
    print(json.dumps(reports, ensure_ascii=False, indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
