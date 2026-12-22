from __future__ import annotations

import sys
import contextlib
import hashlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from audit_lecture_budget import (  # noqa: E402
    BudgetError,
    VARIANT_PATHS,
    analyze_file,
    analyze_markdown,
    count_readable_codepoints,
    main,
    resolve_variants,
)


class CountReadableCodepointsTests(unittest.TestCase):
    def test_removes_headings_formatting_code_and_stage_cues(self) -> None:
        text = """## 0–10分钟｜开场
**可读正文** `豆包` [停顿 30 秒]
```text
do not count this prompt
```
"""
        self.assertEqual(count_readable_codepoints(text), len("可读正文豆包"))

    def test_keeps_markdown_link_label_not_url(self) -> None:
        self.assertEqual(count_readable_codepoints("阅读[史料](https://example.test/path)"), len("阅读史料"))


class AnalyzeMarkdownTests(unittest.TestCase):
    def test_accepts_contiguous_lower_and_upper_style_time_ranges(self) -> None:
        markdown = """# 讲稿
## 0–60分钟｜第一段
甲乙
## 模块二（60–100m）
丙丁戊
## 100-150分钟｜最后一段
己
"""
        segments = analyze_markdown(markdown, chars_per_minute=2)
        self.assertEqual([(s.start_minute, s.end_minute) for s in segments], [(0, 60), (60, 100), (100, 150)])
        self.assertEqual([s.readable_codepoints for s in segments], [2, 3, 1])
        self.assertEqual([s.estimated_reading_minutes for s in segments], [1.0, 1.5, 0.5])

    def test_nested_absolute_subheadings_do_not_split_schedule(self) -> None:
        markdown = """## 模块一（0–20 分钟）
### 0–12 分钟｜讲述
甲乙
### 12–20 分钟｜活动
丙丁
## 模块二（20–150 分钟）
### 20–30 分钟｜讲述
戊
"""
        segments = analyze_markdown(markdown)
        self.assertEqual([(s.start_minute, s.end_minute) for s in segments], [(0, 20), (20, 150)])
        self.assertEqual([s.readable_codepoints for s in segments], [4, 1])

    def test_nonspoken_appendix_at_peer_or_ancestor_level_is_excluded(self) -> None:
        for appendix_heading in (
            "## 讲前核验与作者裁定项（不朗读）",
            "# 附录（不朗读）",
        ):
            with self.subTest(appendix_heading=appendix_heading):
                markdown = f"""## 0–150分钟｜完整讲座
正文
### 模块内小节
子节正文
{appendix_heading}
附录正文不计入讲稿长度
### 附录内标题
更深层的附录内容
"""
                segments = analyze_markdown(markdown)
                self.assertEqual(len(segments), 1)
                self.assertEqual(segments[0].readable_codepoints, len("正文子节正文"))

    def test_rejects_schedule_gap(self) -> None:
        markdown = "## 0–20分钟\n甲\n## 21–150分钟\n乙"
        with self.assertRaisesRegex(BudgetError, "空档"):
            analyze_markdown(markdown)

    def test_rejects_schedule_overlap(self) -> None:
        markdown = "## 0–80分钟\n甲\n## 70–150分钟\n乙"
        with self.assertRaisesRegex(BudgetError, "重叠"):
            analyze_markdown(markdown)

    def test_rejects_wrong_start_or_end(self) -> None:
        with self.assertRaisesRegex(BudgetError, "从 0 分钟开始"):
            analyze_markdown("## 1–150分钟\n甲")
        with self.assertRaisesRegex(BudgetError, "终点应为 150"):
            analyze_markdown("## 0–149分钟\n甲")

    def test_rejects_nonpositive_reading_rate(self) -> None:
        with self.assertRaisesRegex(BudgetError, "大于 0"):
            analyze_markdown("## 0–150分钟\n甲", chars_per_minute=0)


class ResolveVariantTests(unittest.TestCase):
    def test_variants_are_separate_inputs(self) -> None:
        variants = dict(resolve_variants("all"))
        self.assertEqual(set(variants), {"standard", "chongqing"})
        self.assertNotEqual(variants["standard"], variants["chongqing"])

    def test_missing_variant_prints_actionable_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            missing = Path(temporary_directory) / "讲座成稿_重庆赛课优化版.md"
            stderr = io.StringIO()
            with patch.dict(VARIANT_PATHS, {"chongqing": missing}), contextlib.redirect_stderr(stderr):
                result = main(["--variant", "chongqing"])
        self.assertEqual(result, 2)
        self.assertIn("缺少 chongqing 版讲稿", stderr.getvalue())
        self.assertIn("--variant standard", stderr.getvalue())

    def test_file_report_contains_sha_and_rate_assumption(self) -> None:
        markdown = "## 0–150分钟｜完整讲座\n甲乙丙"
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "lecture.md"
            path.write_text(markdown, encoding="utf-8")
            report = analyze_file(path, chars_per_minute=3)
        self.assertEqual(report["input_sha256"], hashlib.sha256(markdown.encode("utf-8")).hexdigest())
        self.assertEqual(report["chars_per_minute_assumption"], 3)
        self.assertEqual(report["readable_codepoints"], 3)
        self.assertTrue(report["counting_convention"])


if __name__ == "__main__":
    unittest.main()
