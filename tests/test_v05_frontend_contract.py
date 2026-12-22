"""Static frontend contract tests for Report Paper Studio v0.5.0.

Verifies:
- Sidebar colophon bumped to v0.5.0
- web/app.js passes `node --check` syntax validation
- Zero hardcoded http:// or https:// URLs across web/ (100% offline-first)
- Zero native alert/confirm/prompt dialogs across web/
- All v0.5.0 data-testid hooks and core UI contracts exist across web/index.html,
  web/app.js, and web/styles.css
"""

from __future__ import annotations

import re
import subprocess
import unittest
from pathlib import Path

from report_paper import __version__

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = REPO_ROOT / "web"
INDEX_HTML = WEB_DIR / "index.html"
STYLES_CSS = WEB_DIR / "styles.css"
APP_JS = WEB_DIR / "app.js"

REQUIRED_V05_TESTIDS = (
    "tp-global-timer",
    "tp-segment-timer",
    "tp-drift-badge",
    "btn-tp-next-section",
    "btn-export-rehearsal-timing",
    "btn-export-presenter-html",
    "rehearsal-drift-badge",
    "btn-open-flow-cards",
)


class TestV05FrontendContract(unittest.TestCase):
    """Pure Python static contract tests for Studio v0.5.0 frontend deliverables."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.index_html = INDEX_HTML.read_text(encoding="utf-8")
        cls.styles_css = STYLES_CSS.read_text(encoding="utf-8")
        cls.app_js = APP_JS.read_text(encoding="utf-8")
        cls.web_files = sorted(
            p for p in WEB_DIR.rglob("*") if p.is_file()
        )

    def test_sidebar_colophon_bumped_to_v050(self) -> None:
        self.assertIn(f"v{__version__}", self.index_html)
        self.assertIn(f"v{__version__} · Local", self.index_html)

    def test_app_js_passes_node_syntax_check(self) -> None:
        proc = subprocess.run(
            ["node", "--check", str(APP_JS)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"node --check failed on {APP_JS}:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )

    def test_zero_hardcoded_http_or_https_urls_in_web(self) -> None:
        pattern = re.compile(r"https?://", re.IGNORECASE)
        offenders: list[str] = []
        for path in self.web_files:
            text = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    offenders.append(f"{path.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")
        self.assertEqual(
            offenders,
            [],
            "Hardcoded http(s):// URLs found in web/:\n" + "\n".join(offenders),
        )

    def test_zero_native_browser_dialogs_in_web(self) -> None:
        window_dialog_re = re.compile(r"\bwindow\.(alert|confirm|prompt)\s*\(")
        bare_dialog_re = re.compile(r"(?<![.\w$])(alert|confirm|prompt)\s*\(")
        offenders: list[str] = []
        for path in self.web_files:
            if path.suffix not in {".js", ".html"}:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for lineno, line in enumerate(text.splitlines(), start=1):
                if window_dialog_re.search(line) or bare_dialog_re.search(line):
                    offenders.append(f"{path.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")
        self.assertEqual(
            offenders,
            [],
            "Native alert/confirm/prompt calls found in web/:\n" + "\n".join(offenders),
        )

    def test_all_v05_data_testid_hooks_exist(self) -> None:
        combined = self.index_html + "\n" + self.app_js
        for testid in REQUIRED_V05_TESTIDS:
            token = f'data-testid="{testid}"'
            self.assertIn(
                token,
                combined,
                f"Missing required v0.5.0 hook {token} in web/index.html or web/app.js",
            )

    def test_teleprompter_dual_timer_and_timing_export_contract(self) -> None:
        for html_token in (
            'data-testid="tp-global-timer"',
            'data-testid="tp-segment-timer"',
            'data-testid="tp-drift-badge"',
            'data-testid="btn-tp-next-section"',
            'data-testid="btn-export-rehearsal-timing"',
            "下一章节 (Next)",
            "导出试讲计时 JSON",
        ):
            self.assertIn(html_token, self.index_html)

        for js_token in (
            "超时预警 · 建议压缩次要案例",
            "rehearsal_timing.json",
            "exportTeleprompterTimingJson",
            "advanceTeleprompterSection",
            "updateTeleprompterTimersUI",
        ):
            self.assertIn(js_token, self.app_js)

        for css_token in (
            ".tp-dual-timer",
            ".tp-clock-chip",
            ".tp-drift-badge",
            ".tp-drift-badge.is-overrun",
        ):
            self.assertIn(css_token, self.styles_css)

    def test_single_file_presenter_html_export_contract(self) -> None:
        for token in (
            'data-testid="btn-export-presenter-html"',
            "导出单文件离线演示页 (.html)",
            "/api/export/presenter-html",
            "exportManuscriptPresenterHtml",
            "triggerHtmlDownload",
        ):
            self.assertIn(token, self.app_js)

    def test_rehearsal_drift_badge_and_flow_cards_contract(self) -> None:
        for token in (
            'data-testid="rehearsal-drift-badge"',
            "环境基线一致 · CLEAN",
            "检测到环境漂移 · 需重验",
            "环境监测待接入",
            "REVALIDATION_REQUIRED",
            'data-testid="btn-open-flow-cards"',
            'href="/fallback/flow-cards.html"',
            "打印离线流程纸卡",
        ):
            self.assertIn(token, self.app_js)

        for css_token in (
            ".rehearsal-drift-badge",
            ".revalidation-policy-banner.is-drift-detected",
            ".btn-flow-cards-link",
        ):
            self.assertIn(css_token, self.styles_css)


if __name__ == "__main__":
    unittest.main()
