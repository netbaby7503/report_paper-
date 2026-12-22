"""Unit and integration tests for Studio v0.4.1 Issue #7 code-audit baseline integration & UI."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from report_paper import __version__
from report_paper.audit_engine import audit_code_baseline, build_overview
from report_paper.pm_report import build_pm_report, format_pm_report
from report_paper.server import StudioHTTPServer, create_server


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_issue7_fixture(
    root: Path,
    *,
    with_tool: bool = True,
    primary_status: str = "PASS",
    issue_7_ready: bool = True,
    external_dirty_count: int = 2,
    manifest_present: bool = True,
) -> None:
    """Create an isolated Studio workspace fixture for Issue #7 tests."""
    roles = [
        ("intent-auditor", "意图审计师", 1),
        ("corpus-curator", "本体知识库搜集整理师", 2),
        ("talk-lecture-architect", "演讲与讲座架构师", 3),
        ("story-evidence-curator", "故事与素材搜集大师", 4),
        ("text-master", "文本大师", 5),
    ]
    for role_id, name, order in roles:
        _write_text(
            root / "roles" / role_id / "SKILL.md",
            f"---\nname: {role_id}\ndescription: {name}\n---\n\n# {name}\n",
        )
    _write_text(
        root / "roles" / "manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "stages": [
                    {"stage_id": f"stage-{order}", "stage_order": order, "role_id": rid, "name": name}
                    for rid, name, order in roles
                ],
            },
            ensure_ascii=False,
        ),
    )

    _write_text(
        root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        "\n".join(
            [
                "# AI赋能历史教学讲座成稿",
                "",
                "## 0–50分钟｜第一部分",
                "正文一。",
                "",
                "## 50–100分钟｜第二部分",
                "正文二。",
                "",
                "## 100–150分钟｜第三部分",
                "正文三。",
                "",
            ]
        ),
    )
    _write_text(
        root / "sources.yaml",
        json.dumps(
            {
                "schema_version": 1,
                "sources": [
                    {
                        "source_id": "src-01",
                        "type": "primary_web",
                        "status": "verified_primary_web",
                        "title": "核验示例",
                        "claims": ["示例主张"],
                        "can_prove": "示例范围",
                        "cannot_prove": "不可外推",
                        "locator": {"url": "https://example.test/doc"},
                    }
                ],
            },
            ensure_ascii=False,
        ),
    )

    if with_tool:
        criteria_passed = 4 if issue_7_ready else 2
        criteria_payload = {
            "source_diff_locatable": True,
            "cn_fr_boundary_clear": True,
            "verify_commands_reproducible": issue_7_ready,
            "doc_audit_isolated_from_release": issue_7_ready,
        }
        ext_clean = max(0, 3 - external_dirty_count)
        pinned_summary = {
            "primary": {
                "alias": "report_paper-",
                "product": "Report Paper Studio 主仓库",
                "remote_url": "https://github.com/netbaby7503/report_paper-",
                "pinned_ref": "main",
                "pinned_sha": "7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0",
                "role": "primary",
            },
            "external_repositories": [
                {
                    "alias": "lesson-plan-web",
                    "product": "lsflow.net 备课工作流平台",
                    "remote_url": "https://github.com/netbaby7503/lesson-plan-web",
                    "pinned_ref": "netbaby7503/issue-59-pbt-invariants",
                    "pinned_sha": "09c6c407cfa8bef7646983a64073a574cb28aa54",
                },
                {
                    "alias": "Plug-ins",
                    "product": "WPS 互动网页加载项",
                    "remote_url": "https://github.com/netbaby7503/Plug-ins",
                    "pinned_ref": "v0.3.28",
                    "pinned_sha": "0723982ba5d9266be4d794935c6c709e84e88875",
                },
                {
                    "alias": "doubao_plug-ins",
                    "product": "豆包放映窗口 / SlideTalk",
                    "remote_url": "https://github.com/netbaby7503/doubao_plug-ins",
                    "pinned_ref": "v2.0.20",
                    "pinned_sha": "41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc",
                },
            ],
        }
        payload = {
            "schema_version": 2,
            "issue_ref": "#7",
            "primary_baseline_status": primary_status,
            "external_repos_total": 3,
            "external_repos_present_count": 3,
            "external_repos_clean_count": ext_clean,
            "manifest_present": manifest_present,
            "issue_7_ready": issue_7_ready,
            "issue_7_criteria": criteria_payload,
            "issue_7_criteria_passed": criteria_passed,
            "issue_7_criteria_total": 4,
            "pinned_manifest_summary": pinned_summary,
            "primary_repository": {
                "alias": "report_paper-",
                "status": primary_status,
                "git": {
                    "head_sha": "7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0",
                    "short_sha": "7d95c49",
                    "branch": "main",
                    "working_tree": "clean",
                    "origin_url": "https://github.com/netbaby7503/report_paper-",
                },
            },
            "external_repositories": [
                {
                    "alias": "lesson-plan-web",
                    "product": "lsflow.net 备课工作流平台",
                    "status": "dirty" if external_dirty_count >= 1 else "clean",
                    "git": {"present_on_host": True, "working_tree": "dirty" if external_dirty_count >= 1 else "clean"},
                },
                {
                    "alias": "Plug-ins",
                    "product": "WPS 互动网页加载项",
                    "status": "clean",
                    "git": {"present_on_host": True, "working_tree": "clean"},
                },
                {
                    "alias": "doubao_plug-ins",
                    "product": "豆包放映窗口 / SlideTalk",
                    "status": "dirty" if external_dirty_count >= 2 else "clean",
                    "git": {"present_on_host": True, "working_tree": "dirty" if external_dirty_count >= 2 else "clean"},
                },
            ],
        }
        payload_json_literal = json.dumps(json.dumps(payload, ensure_ascii=False))
        _write_text(
            root / "tools" / "audit_code_baseline.py",
            f"""#!/usr/bin/env python3
import json
from pathlib import Path

PAYLOAD = json.loads({payload_json_literal})

def audit_baseline(repo_root: Path):
    return dict(PAYLOAD)

if __name__ == "__main__":
    print(json.dumps(PAYLOAD, ensure_ascii=False))
""",
        )

    _write_text(root / "web" / "index.html", f"<!doctype html><html><body>Studio v{__version__}</body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", f"console.log('v{__version__}');")


class TestIssue7BackendAndPMReport(unittest.TestCase):
    def test_version_matches_package_version(self) -> None:
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject)

    def test_audit_code_baseline_passes_through_issue7_fields_and_overall_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_issue7_fixture(
                root,
                with_tool=True,
                primary_status="PASS",
                issue_7_ready=True,
                external_dirty_count=2,
                manifest_present=True,
            )

            res = audit_code_baseline(root)
            self.assertTrue(res["available"])
            self.assertEqual(res["primary_baseline_status"], "PASS")
            self.assertTrue(res["manifest_present"])
            self.assertTrue(res["issue_7_ready"])
            self.assertEqual(res["issue_7_criteria_passed"], 4)
            self.assertEqual(res["issue_7_criteria_total"], 4)
            self.assertIsInstance(res["issue_7_criteria"], dict)
            self.assertIsInstance(res["pinned_manifest_summary"], dict)
            # Overall status transitions to PASS while keeping local external_dirty_count transparent
            self.assertEqual(res["overall_status"], "PASS")
            self.assertEqual(res["status"], "PASS")
            self.assertEqual(res["external_dirty_count"], 2)
            self.assertEqual(res["external_dirty"], 2)

    def test_audit_code_baseline_defaults_when_tool_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_issue7_fixture(root, with_tool=False)
            res = audit_code_baseline(root)
            self.assertFalse(res["available"])
            self.assertEqual(res["overall_status"], "UNAVAILABLE")
            self.assertFalse(res["manifest_present"])
            self.assertFalse(res["issue_7_ready"])
            self.assertEqual(res["issue_7_criteria_passed"], 0)
            self.assertEqual(res["issue_7_criteria_total"], 4)
            self.assertEqual(res["issue_7_criteria"], {})
            self.assertEqual(res["pinned_manifest_summary"], {})

    def test_build_overview_issue7_done_vs_in_progress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_ready:
            root_ready = Path(tmp_ready)
            _build_issue7_fixture(
                root_ready,
                primary_status="PASS",
                issue_7_ready=True,
                external_dirty_count=2,
            )
            ov_ready = build_overview(root_ready)
            issue7_ready = next(i for i in ov_ready["issues_progress"] if i["id"] == 7)
            self.assertEqual(issue7_ready["status"], "done")
            self.assertIn("4/4 验收标准通过", issue7_ready["note"])
            self.assertIn("7d95c49", issue7_ready["note"])
            self.assertIn("3 外部组件远端不可变基线已固定", issue7_ready["note"])
            self.assertIn("文档审计与代码放行严格隔离", issue7_ready["note"])
            self.assertIn("预算核验 PASS", issue7_ready["note"])

        with tempfile.TemporaryDirectory() as tmp_pending:
            root_pending = Path(tmp_pending)
            _build_issue7_fixture(
                root_pending,
                primary_status="PASS",
                issue_7_ready=False,
                external_dirty_count=2,
            )
            ov_pending = build_overview(root_pending)
            issue7_pending = next(i for i in ov_pending["issues_progress"] if i["id"] == 7)
            self.assertEqual(issue7_pending["status"], "in_progress")

    def test_pm_report_clears_p0_issue7_blocker_when_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_ready:
            root_ready = Path(tmp_ready)
            _build_issue7_fixture(
                root_ready,
                primary_status="PASS",
                issue_7_ready=True,
                external_dirty_count=2,
            )
            report = build_pm_report(root_ready)
            self.assertEqual(report["version"], __version__)
            self.assertTrue(report["metrics"]["issue_7_ready"])
            self.assertEqual(report["metrics"]["code_baseline_overall_status"], "PASS")

            # [WHAT] reports Issue #7 completed with 4/4 criteria verified
            what_text = "\n".join(report["what"]["bullets"])
            self.assertIn("Issue #7 已完成", what_text)
            self.assertIn("4/4", what_text)

            # [NOW WHAT] has NO [P0 | #7] blocker
            p0_issue7 = [
                act
                for act in report["now_what"]["actions"]
                if act["priority"] == "P0" and act["issue"] == "#7"
            ]
            self.assertEqual(p0_issue7, [])

            # [GUT] mentions local workstation WIP as low-priority hygiene note (not P0 blocker)
            gut_text = "\n".join(report["gut"]["risks"])
            self.assertIn("非 P0", gut_text)
            self.assertIn("2", gut_text)

            formatted = format_pm_report(report)
            self.assertNotIn("[P0 | #7]", formatted)

        with tempfile.TemporaryDirectory() as tmp_pending:
            root_pending = Path(tmp_pending)
            _build_issue7_fixture(
                root_pending,
                primary_status="PASS",
                issue_7_ready=False,
                external_dirty_count=2,
            )
            report_pending = build_pm_report(root_pending)
            p0_issue7_pending = [
                act
                for act in report_pending["now_what"]["actions"]
                if act["priority"] == "P0" and act["issue"] == "#7"
            ]
            self.assertEqual(len(p0_issue7_pending), 1)

    def test_real_repo_live_issue7_integration(self) -> None:
        """Verify live integration with Worker 2's tools/audit_code_baseline.py and manifest."""
        baseline = audit_code_baseline(REPO_ROOT)
        self.assertTrue(baseline["available"])
        self.assertEqual(baseline["primary_baseline_status"], "PASS")
        self.assertTrue(baseline["manifest_present"])
        self.assertTrue(baseline["issue_7_ready"])
        self.assertEqual(baseline["issue_7_criteria_passed"], 4)
        self.assertEqual(baseline["issue_7_criteria_total"], 4)
        self.assertEqual(baseline["overall_status"], "PASS")
        self.assertEqual(baseline["status"], "PASS")

        overview = build_overview(REPO_ROOT)
        issue7 = next(i for i in overview["issues_progress"] if i["id"] == 7)
        self.assertEqual(issue7["status"], "done")
        self.assertIn("4/4 验收标准通过", issue7["note"])

        pm = build_pm_report(REPO_ROOT)
        self.assertTrue(pm["metrics"]["issue_7_ready"])
        p0_issue7 = [
            act
            for act in pm["now_what"]["actions"]
            if act["priority"] == "P0" and act["issue"] == "#7"
        ]
        self.assertEqual(p0_issue7, [])


class TestIssue7HTTPAPI(unittest.TestCase):
    server: StudioHTTPServer
    thread: threading.Thread
    base_url: str

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_issue7_fixture(
            self.root,
            with_tool=True,
            primary_status="PASS",
            issue_7_ready=True,
            external_dirty_count=2,
            manifest_present=True,
        )
        self.server = create_server("127.0.0.1", 0, self.root)
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmpdir.cleanup()

    def _get_json(self, path: str) -> tuple[int, Any]:
        req = Request(f"{self.base_url}{path}", headers={"Accept": "application/json"}, method="GET")
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_api_audit_baseline_overview_and_health(self) -> None:
        st_h, health = self._get_json("/api/health")
        self.assertEqual(st_h, 200)
        self.assertEqual(health["version"], __version__)

        st_b, baseline = self._get_json("/api/audit/baseline")
        self.assertEqual(st_b, 200)
        self.assertEqual(baseline["overall_status"], "PASS")
        self.assertEqual(baseline["primary_baseline_status"], "PASS")
        self.assertTrue(baseline["manifest_present"])
        self.assertTrue(baseline["issue_7_ready"])
        self.assertEqual(baseline["issue_7_criteria_passed"], 4)
        self.assertEqual(baseline["issue_7_criteria_total"], 4)
        self.assertEqual(baseline["external_dirty_count"], 2)
        self.assertIn("pinned_manifest_summary", baseline)

        st_ov, overview = self._get_json("/api/overview")
        self.assertEqual(st_ov, 200)
        issue7 = next(i for i in overview["issues_progress"] if i["id"] == 7)
        self.assertEqual(issue7["status"], "done")


class TestIssue7WebAssets(unittest.TestCase):
    def test_zero_hardcoded_http_urls_and_no_native_dialogs(self) -> None:
        for rel in ("web/index.html", "web/styles.css", "web/app.js"):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotRegex(
                content,
                r"https?://",
                f"Hardcoded external URL found in {rel}",
            )

        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(", app_js))

    def test_v041_and_code_baseline_card_hooks_present(self) -> None:
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")
        styles_css = (REPO_ROOT / "web" / "styles.css").read_text(encoding="utf-8")

        self.assertIn(f"v{__version__}", index_html)
        self.assertIn(".code-baseline-card", styles_css)

        required_tokens = [
            "/api/audit/baseline",
            'data-testid="code-baseline-card"',
            'data-testid="code-baseline-status-badge"',
            'data-testid="issue7-criteria-list"',
            'data-testid="baseline-repos-list"',
            "源码差异可定位",
            "CN/FR 边界明确",
            "验证命令可复核",
            "文档审计与代码放行隔离",
            "基线已锁定",
            "待补齐",
        ]
        for token in required_tokens:
            self.assertIn(token, app_js, f"Missing expected Issue #7 UI token in web/app.js: {token}")

        # Verify /api/audit/baseline is fetched in both bootstrapData and runFullAudit
        self.assertGreaterEqual(app_js.count('apiGet("/api/audit/baseline")'), 2)


if __name__ == "__main__":
    unittest.main()
