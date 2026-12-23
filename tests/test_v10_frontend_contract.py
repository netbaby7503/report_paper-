"""Static frontend contract tests for Report Paper Studio v1.0.0.

Verifies:
- Sidebar colophon bumped to v1.0.0 · Local
- web/index.html includes nav-stories, badge-stories, view-stories,
  btn-open-command-palette, command-palette, and /modules/v10-workbench.js
- web/app.js and web/modules/v10-workbench.js both pass `node --check`
- Zero hardcoded http:// or https:// URLs across all files under web/
- Zero native alert/confirm/prompt dialogs across all .js/.html files under web/
- All v1.0.0 data-testid hooks and core UI contracts exist across web/
"""

from __future__ import annotations

import re
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from report_paper import __version__  # noqa: E402
WEB_DIR = REPO_ROOT / "web"
INDEX_HTML = WEB_DIR / "index.html"
STYLES_CSS = WEB_DIR / "styles.css"
APP_JS = WEB_DIR / "app.js"
V10_WORKBENCH_JS = WEB_DIR / "modules" / "v10-workbench.js"

REQUIRED_V10_EXACT_TESTIDS = (
    # Sidebar & Topbar
    "nav-stories",
    "badge-stories",
    "view-stories",
    "btn-open-command-palette",
    # Story & Evidence Card Bank (Role 4)
    "input-stories-search",
    "stories-tag-bar",
    "stories-grid",
    "story-create-form",
    "input-story-title",
    "input-story-scenario",
    "input-story-narrative",
    "input-story-source-id",
    "input-story-boundary",
    "btn-create-story",
    # Live Text-Master Linter (Role 5)
    "btn-lint-manuscript",
    "select-lint-mode",
    "btn-run-text-lint",
    "text-lint-panel",
    "text-lint-score",
    "text-lint-cliches",
    "text-lint-long-sentences",
    "text-lint-suggestions",
    # Global Command Palette
    "command-palette",
    "command-palette-input",
    "command-palette-list",
    "btn-close-command-palette",
)

REQUIRED_V10_PREFIX_TESTIDS = (
    "story-card-",
    "btn-insert-story-",
    "btn-delete-story-",
)


class TestV10FrontendContract(unittest.TestCase):
    """Pure Python static contract tests for Studio v1.0.0 frontend deliverables."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.index_html = INDEX_HTML.read_text(encoding="utf-8")
        cls.styles_css = STYLES_CSS.read_text(encoding="utf-8")
        cls.app_js = APP_JS.read_text(encoding="utf-8")
        cls.v10_js = V10_WORKBENCH_JS.read_text(encoding="utf-8")
        cls.web_files = sorted(p for p in WEB_DIR.rglob("*") if p.is_file())

    def test_index_html_v10_shell_and_module_script(self) -> None:
        for token in (
            f"v{__version__}",
            f"v{__version__} · Local",
            'data-testid="nav-stories"',
            'data-view="stories"',
            'data-testid="badge-stories"',
            'id="view-stories"',
            'data-testid="view-stories"',
            'data-testid="btn-open-command-palette"',
            'src="/modules/v10-workbench.js"',
        ):
            self.assertIn(token, self.index_html)

        app_pos = self.index_html.index('src="/app.js"')
        mod_pos = self.index_html.index('src="/modules/v10-workbench.js"')
        self.assertLess(
            app_pos,
            mod_pos,
            "/modules/v10-workbench.js must be loaded after /app.js",
        )

    def test_js_files_pass_node_syntax_check(self) -> None:
        for js_path in (APP_JS, V10_WORKBENCH_JS):
            proc = subprocess.run(
                ["node", "--check", str(js_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"node --check failed on {js_path}:\nstdout={proc.stdout}\nstderr={proc.stderr}",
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

    def test_all_v10_data_testid_hooks_exist(self) -> None:
        combined = "\n".join([self.index_html, self.app_js, self.v10_js])
        for testid in REQUIRED_V10_EXACT_TESTIDS:
            token = f'data-testid="{testid}"'
            self.assertIn(
                token,
                combined,
                f"Missing required v1.0.0 hook {token} across web/",
            )
        for prefix in REQUIRED_V10_PREFIX_TESTIDS:
            token = f'data-testid="{prefix}'
            self.assertIn(
                token,
                combined,
                f"Missing required v1.0.0 prefix hook {token} across web/",
            )

    def test_story_bank_contract(self) -> None:
        for token in (
            "/api/stories",
            "内置实证",
            "自定义",
            "插入到写作草稿",
            "insertStoryIntoStudioDraft",
            "createCustomStory",
            "deleteCustomStory",
            "project-editor-textarea",
        ):
            self.assertIn(token, self.v10_js)

        for css_token in (
            ".stories-grid",
            ".story-card",
            ".story-boundary-box",
            ".story-filter-pill",
        ):
            self.assertIn(css_token, self.styles_css)

    def test_text_master_linter_contract(self) -> None:
        for token in (
            "/api/tools/lint-text",
            "lecture_spoken",
            "academic_paper",
            "executeTextLint",
            'data-testid="text-lint-panel"',
            'data-testid="text-lint-score"',
            'data-testid="text-lint-cliches"',
            'data-testid="text-lint-long-sentences"',
            'data-testid="text-lint-suggestions"',
        ):
            self.assertIn(token, self.v10_js)

        for token in (
            'data-testid="btn-lint-manuscript"',
            'data-testid="select-lint-mode"',
            'data-testid="btn-run-text-lint"',
        ):
            self.assertIn(token, self.app_js)

        for css_token in (
            ".text-lint-panel",
            ".text-lint-grid",
            ".lint-block",
        ):
            self.assertIn(css_token, self.styles_css)

    def test_command_palette_contract(self) -> None:
        for token in (
            "/api/verify-all",
            "runVerifyAllCommand",
            "openCommandPalette",
            "closeCommandPalette",
            "全量品控审计",
            "平台全量总检 (verify-all)",
            "一键打包 U 盘交付包 (.zip)",
            "exportDeliveryZipBundle",
        ):
            self.assertIn(token, self.v10_js)

        for css_token in (
            ".cmd-palette-overlay",
            ".cmd-palette-dialog",
            ".cmd-palette-item",
            ".cmd-trigger-btn",
        ):
            self.assertIn(css_token, self.styles_css)


if __name__ == "__main__":
    unittest.main()
