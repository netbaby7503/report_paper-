"""Static frontend contract tests for Report Paper Studio v0.6.0.

Verifies:
- Sidebar colophon bumped to v0.6.0
- web/app.js passes `node --check` syntax validation
- Zero hardcoded http:// or https:// URLs across web/ (100% offline-first)
- Zero native alert/confirm/prompt dialogs across web/
- All v0.6.0 data-testid hooks and core UI contracts exist across web/index.html,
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

REQUIRED_V06_EXACT_TESTIDS = (
    "btn-export-handout",
    "btn-export-zip",
    "btn-toggle-compare",
    "manuscript-compare-panel",
    "select-compare-left",
    "select-compare-right",
    "btn-run-compare",
    "compare-result-summary",
    "compare-diff-view",
    "select-rehearsal-mode",
    "input-rehearsal-artifact",
    "btn-export-rehearsal-cert",
)

REQUIRED_V06_PREFIX_TESTIDS = (
    "btn-delete-rehearsal-log-",
)


class TestV06FrontendContract(unittest.TestCase):
    """Pure Python static contract tests for Studio v0.6.0 frontend deliverables."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.index_html = INDEX_HTML.read_text(encoding="utf-8")
        cls.styles_css = STYLES_CSS.read_text(encoding="utf-8")
        cls.app_js = APP_JS.read_text(encoding="utf-8")
        cls.web_files = sorted(
            p for p in WEB_DIR.rglob("*") if p.is_file()
        )

    def test_sidebar_colophon_bumped_to_v060(self) -> None:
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

    def test_all_v06_data_testid_hooks_exist(self) -> None:
        combined = self.index_html + "\n" + self.app_js
        for testid in REQUIRED_V06_EXACT_TESTIDS:
            token = f'data-testid="{testid}"'
            self.assertIn(
                token,
                combined,
                f"Missing required v0.6.0 hook {token} in web/index.html or web/app.js",
            )
        for prefix in REQUIRED_V06_PREFIX_TESTIDS:
            token = f'data-testid="{prefix}'
            self.assertIn(
                token,
                combined,
                f"Missing required v0.6.0 prefix hook {token} in web/index.html or web/app.js",
            )

    def test_print_handout_and_usb_zip_bundle_contract(self) -> None:
        for token in (
            'data-testid="btn-export-handout"',
            "导出打印讲义 (.html)",
            "/api/export/handout-html",
            "exportManuscriptHandoutHtml",
            'data-testid="btn-export-zip"',
            "一键全量打包 (.zip)",
            "/api/export/zip",
            "report-paper-delivery-bundle.zip",
            "exportDeliveryZipBundle",
            "triggerBlobDownload",
        ):
            self.assertIn(token, self.app_js)

        for css_token in (
            ".manuscript-actions-bar",
            ".btn-zip-bundle",
        ):
            self.assertIn(css_token, self.styles_css)

    def test_multi_version_manuscript_comparator_contract(self) -> None:
        for token in (
            'data-testid="btn-toggle-compare"',
            "双版本对比",
            'data-testid="manuscript-compare-panel"',
            "文稿双版本差异对比面板",
            'data-testid="select-compare-left"',
            'data-testid="select-compare-right"',
            'data-testid="btn-run-compare"',
            "开始对比",
            "/api/manuscripts/compare?",
            'data-testid="compare-result-summary"',
            'data-testid="compare-diff-view"',
            "runManuscriptComparison",
            "renderManuscriptComparePanel",
        ):
            self.assertIn(token, self.app_js)

        for css_token in (
            ".compare-panel",
            ".compare-result-summary",
            ".compare-diff-view",
            ".diff-line-add",
            ".diff-line-del",
            ".diff-line-hunk",
            ".diff-line-meta",
        ):
            self.assertIn(css_token, self.styles_css)

    def test_rehearsal_v2_and_certificate_export_contract(self) -> None:
        for token in (
            'data-testid="select-rehearsal-mode"',
            "offline_fallback",
            "离线降级演练",
            "live_hardware",
            "真机现场实测",
            'data-testid="input-rehearsal-artifact"',
            "rehearsal_mode",
            "artifact_path",
            "真机实测",
            "离线演练",
            'data-testid="btn-delete-rehearsal-log-',
            "/api/rehearsal/logs/",
            "deleteRehearsalLogEntry",
            'data-testid="btn-export-rehearsal-cert"',
            "导出演练验收单 (.md)",
            "/api/rehearsal/certificate?format=markdown",
            "rehearsal-certificate.md",
            "exportRehearsalCertificate",
        ):
            self.assertIn(token, self.app_js)

        for css_token in (
            ".rehearsal-log-artifact",
            ".btn-delete-log",
        ):
            self.assertIn(css_token, self.styles_css)


if __name__ == "__main__":
    unittest.main()
