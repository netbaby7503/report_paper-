"""Unit and integration tests for Studio v0.4.3 Issue #9 provenance engine & UI integration."""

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
from report_paper.audit_engine import (
    VERIFIED_STATUSES,
    _split_boundary,
    audit_sources,
    build_overview,
)
from report_paper.pm_report import build_pm_report, format_pm_report
from report_paper.quality_scorer import evaluate_quality
from report_paper.server import StudioHTTPServer, create_server


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_mock_check_sources(
    root: Path,
    payload: dict[str, Any],
    exit_code: int = 0,
) -> None:
    script = "\n".join(
        [
            "#!/usr/bin/env python3",
            "import json, sys",
            f"PAYLOAD = {payload!r}",
            "if '--json' in sys.argv:",
            "    print(json.dumps(PAYLOAD, ensure_ascii=False))",
            "else:",
            "    print(f\"Checked {PAYLOAD.get('total', 0)} sources: {PAYLOAD.get('verified', 0)} verified, {PAYLOAD.get('pending', 0)} pending, {PAYLOAD.get('errors', 0)} errors.\")",
            f"raise SystemExit({exit_code})",
            "",
        ]
    )
    _write_text(root / "tools" / "check_sources.py", script)


def _build_issue9_fixture(
    root: Path,
    *,
    sources_records: list[dict[str, Any]],
    with_audit_doc: bool = True,
    checker_payload: dict[str, Any] | None = None,
    checker_exit_code: int = 0,
) -> None:
    """Create an isolated v0.4.3 workspace fixture for Issue #9 provenance testing."""
    roles = [
        ("intent-auditor", "意图审计师", 1),
        ("corpus-curator", "本体知识库搜集整理师", 2),
        ("talk-lecture-architect", "演讲与讲座架构师", 3),
        ("story-evidence-curator", "故事与素材搜集大师", 4),
        ("text-master", "文本大师", 5),
    ]
    for rid, name, order in roles:
        _write_text(
            root / "roles" / rid / "SKILL.md",
            f"---\nname: {rid}\ndescription: {name}\n---\n\n# {name}\n",
        )
        _write_text(root / "roles" / rid / "checklists.md", f"# {name} 清单\n")

    _write_text(
        root / "roles" / "manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "stages": [
                    {"stage_id": f"stage-{order}", "stage_order": order, "role_id": rid, "name": name}
                    for rid, name, order in roles
                ],
                "governance": {"downstream_isolation": {"auto_transition_allowed": False}},
            },
            ensure_ascii=False,
        ),
    )

    lecture_dir = root / "outputs" / "ai-history-lecture"
    _write_text(
        lecture_dir / "讲座成稿.md",
        "\n".join(
            [
                "# AI赋能历史教学讲座成稿",
                "",
                "## 0–50分钟｜开场与边界声明",
                "正文强调不能证明的边界与备用方案。",
                "",
                "## 50–100分钟｜三大演示",
                "正文强调降级与核验边界。",
                "",
                "## 100–150分钟｜总结",
                "正文收束，控制节奏。",
                "",
            ]
        ),
    )
    if with_audit_doc:
        _write_text(lecture_dir / "来源与成稿审计.md", "# 来源与成稿审计\n")

    _write_text(
        lecture_dir / "演示演练证据.md",
        "\n".join(
            [
                "# 三类现场演示的版本与演练证据",
                "",
                "| 案例 | 现场前置条件 | 应观察到的结果 | 本次结果 | 证据位置 |",
                "|---|---|---|---|---|",
                "| `lsflow.net` | 演示账号 | 断网切离线 | **真机未运行（Pending）** | 离线卡 |",
                "| WPS 网页课件加载项 | WPS 版本 | 故障切静态页 | **真机未运行（Pending）** | 离线卡 |",
                "| 豆包放映窗口 | 屏幕录制授权 | 心跳过期隐藏 | **真机未运行（Pending）** | 离线卡 |",
                "",
            ]
        ),
    )

    fb_dir = lecture_dir / "offline-fallback"
    _write_text(fb_dir / "index.html", "<!doctype html><html><body>Fallback Hub</body></html>")
    _write_text(fb_dir / "lsflow-fallback.html", "<!doctype html><html><body>LSFlow</body></html>")
    _write_text(fb_dir / "wps-addon-fallback.html", "<!doctype html><html><body>WPS</body></html>")
    _write_text(fb_dir / "doubao-window-fallback.html", "<!doctype html><html><body>Doubao</body></html>")
    _write_text(fb_dir / "manifest.json", json.dumps({"schema_version": 2, "offline_ready": True}))

    _write_text(
        root / "sources.yaml",
        json.dumps({"schema_version": 1, "sources": sources_records}, ensure_ascii=False, indent=2),
    )

    if checker_payload is not None:
        _write_mock_check_sources(root, checker_payload, exit_code=checker_exit_code)

    _write_text(root / "web" / "index.html", f"<!doctype html><html><body>v{__version__} · Local</body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", f"console.log('v{__version__}');")


def _sample_verified_records() -> list[dict[str, Any]]:
    return [
        {
            "id": "nara-declaration-timeline",
            "title": "Creating the Declaration: A Timeline",
            "kind": "primary_web_source",
            "status": "verified_primary_web",
            "locator": {"url": "https://www.archives.gov/founding-docs/timeline"},
            "revision": {"retrieved_at": "2026-12-22"},
            "claims": ["1776年7月4日通过并印制", "8月2日大多数代表签署"],
            "can_prove": ["官方签署时间线顺序", "7月4日通过与8月2日正式签署的间隔"],
            "cannot_prove": ["讲稿中未列出原始出处的其他引语", "个体回忆录措辞"],
        },
        {
            "id": "author-framing-industry-trend",
            "title": "作者关于AI赋能教育公开议题的研判框架",
            "kind": "author_framing",
            "status": "verified_author_framing",
            "locator": {"type": "author_statement", "collection": "讲座作者行业观察"},
            "revision": {"retrieved_at": "2026-12-22"},
            "claims": ["讲座根据作者一线教研观察提炼行业痛点"],
            "can_prove": "作者本人的教研问题意识与讲座视角设定",
            "cannot_prove": "特定会议官方议程共识或全国统计比例",
        },
        {
            "id": "legacy-boundary-record",
            "title": "兼容旧版单一 boundary 字段的史料记录",
            "kind": "book_citation",
            "status": "verified_bibliographic",
            "locator": {"author": "梁启超", "title": "李鸿章传"},
            "revision": {"retrieved_at": "2026-12-22"},
            "claims": ["引文章节归属"],
            "boundary": "已核实中华书局合集章节定位；不能证明不同单行本的具体页码。",
        },
    ]


class TestIssue9BackendAndScoring(unittest.TestCase):
    def test_version_bumped_to_043(self) -> None:
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject)
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f"v{__version__} · Local", index_html)

    def test_structured_boundaries_legacy_split_and_author_framing(self) -> None:
        self.assertIn("verified_author_framing", VERIFIED_STATUSES)

        can_legacy, cannot_legacy = _split_boundary(
            "已核实官方时间线日期顺序；不支持讲稿中未注出处的引语。"
        )
        self.assertIn("官方时间线日期顺序", can_legacy)
        self.assertIn("不支持讲稿中未注出处的引语", cannot_legacy)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_issue9_fixture(root, sources_records=_sample_verified_records())
            result = audit_sources(root)

            self.assertEqual(result["total"], 3)
            self.assertEqual(result["verified"], 3)
            self.assertEqual(result["pending"], 0)
            self.assertEqual(result["errors"], 0)
            self.assertTrue(result["strict_ok"])
            self.assertTrue(result["issue_9_ready"])
            self.assertEqual(result["issue_9_criteria_passed"], 4)
            self.assertEqual(result["issue_9_criteria_total"], 4)

            by_id = {item["source_id"]: item for item in result["sources"]}
            # List-form can_prove/cannot_prove joined with full-width semicolon
            self.assertEqual(
                by_id["nara-declaration-timeline"]["can_prove"],
                "官方签署时间线顺序；7月4日通过与8月2日正式签署的间隔",
            )
            self.assertEqual(
                by_id["nara-declaration-timeline"]["cannot_prove"],
                "讲稿中未列出原始出处的其他引语；个体回忆录措辞",
            )
            # String-form + verified_author_framing recognized as verified
            self.assertEqual(by_id["author-framing-industry-trend"]["status"], "verified_author_framing")
            self.assertEqual(
                by_id["author-framing-industry-trend"]["can_prove"],
                "作者本人的教研问题意识与讲座视角设定",
            )
            # Legacy single-string boundary split fallback
            self.assertIn("中华书局合集章节定位", by_id["legacy-boundary-record"]["can_prove"])
            self.assertIn("不能证明不同单行本的具体页码", by_id["legacy-boundary-record"]["cannot_prove"])

    def test_audit_sources_integrates_check_sources_json_telemetry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            records = _sample_verified_records()
            checker_payload = {
                "ok": True,
                "strict_ok": True,
                "total": 3,
                "verified": 3,
                "pending": 0,
                "errors": 0,
                "reference_checks": {
                    "files_scanned": 4,
                    "total_inline_refs": 19,
                    "dangling_refs": [],
                    "missing_backrefs": [],
                    "path_leaks": [],
                },
                "issue_9_criteria": {
                    "claims_traceable": True,
                    "locators_verifiable": True,
                    "boundaries_explicit": True,
                    "broken_refs_fail": True,
                },
                "issue_9_criteria_passed": 4,
                "issue_9_criteria_total": 4,
                "issue_9_ready": True,
            }
            _build_issue9_fixture(root, sources_records=records, checker_payload=checker_payload)

            src = audit_sources(root)
            self.assertTrue(src["strict_ok"])
            self.assertTrue(src["issue_9_ready"])
            self.assertEqual(src["issue_9_criteria_passed"], 4)
            self.assertEqual(src["issue_9_criteria_total"], 4)
            self.assertEqual(src["reference_checks"]["files_scanned"], 4)
            self.assertEqual(src["reference_checks"]["total_inline_refs"], 19)
            self.assertEqual(src["reference_checks"]["dangling_refs"], [])
            self.assertEqual(src["reference_checks"]["path_leaks"], [])

            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}
            self.assertEqual(by_id[9]["status"], "done")
            self.assertIn("来源清单共 3 条：已核验 3/3", by_id[9]["note"])
            self.assertIn("双向引用校验 0 断链、0 路径泄露", by_id[9]["note"])
            self.assertIn("4/4 验收标准通过", by_id[9]["note"])

    def test_overview_and_pm_report_react_to_done_vs_pending_and_broken_refs(self) -> None:
        # Case 1: 4/4 strict pass -> Issue #9 done, quality provenance full 25/25, PM report clears [P1 | #9]
        with tempfile.TemporaryDirectory() as tmp_done:
            root = Path(tmp_done)
            records = _sample_verified_records()
            checker_pass = {
                "ok": True,
                "strict_ok": True,
                "total": 3,
                "verified": 3,
                "pending": 0,
                "errors": 0,
                "reference_checks": {
                    "files_scanned": 5,
                    "total_inline_refs": 24,
                    "dangling_refs": [],
                    "missing_backrefs": [],
                    "path_leaks": [],
                },
                "issue_9_criteria": {
                    "claims_traceable": True,
                    "locators_verifiable": True,
                    "boundaries_explicit": True,
                    "broken_refs_fail": True,
                },
                "issue_9_criteria_passed": 4,
                "issue_9_criteria_total": 4,
                "issue_9_ready": True,
            }
            _build_issue9_fixture(
                root,
                sources_records=records,
                with_audit_doc=False,
                checker_payload=checker_pass,
            )

            quality = evaluate_quality(root)
            self.assertFalse(quality["blocked"])
            prov_dim = next(d for d in quality["dimensions"] if d["id"] == "provenance_integrity")
            self.assertEqual(prov_dim["score"], 25.0)
            self.assertEqual(prov_dim["max_score"], 25)

            pm = build_pm_report(root)
            self.assertTrue(pm["metrics"]["issue_9_ready"])
            self.assertEqual(pm["metrics"]["issue_9_criteria_passed"], 4)
            what_text = "\n".join(pm["what"]["bullets"])
            self.assertIn("Issue #9 已完成", what_text)
            self.assertIn("3/3 已核验，双向引用 0 断链", what_text)
            self.assertFalse(
                any(act.get("issue") == "#9" for act in pm["now_what"]["actions"]),
                f"Expected #9 removed from NOW WHAT actions, got: {pm['now_what']['actions']}",
            )
            formatted = format_pm_report(pm)
            self.assertNotIn("[P1 | #9]", formatted)

        # Case 2: pending > 0 or dangling refs -> Issue #9 stays in_progress and PM keeps #9 action
        with tempfile.TemporaryDirectory() as tmp_pending:
            root = Path(tmp_pending)
            records = _sample_verified_records()
            records.append(
                {
                    "id": "pending-item",
                    "title": "待核验条目",
                    "kind": "book_citation",
                    "status": "needs_verification",
                    "locator": {"title": "待补书目"},
                    "claims": ["待复核主张"],
                    "can_prove": ["待补证明范围"],
                    "cannot_prove": ["未复核前不得外推"],
                }
            )
            checker_fail = {
                "ok": False,
                "strict_ok": False,
                "total": 4,
                "verified": 3,
                "pending": 1,
                "errors": 1,
                "reference_checks": {
                    "files_scanned": 4,
                    "total_inline_refs": 12,
                    "dangling_refs": ["outputs/ai-history-lecture/讲座成稿.md:42 -> unknown-id"],
                    "missing_backrefs": [],
                    "path_leaks": [],
                },
                "issue_9_criteria": {
                    "claims_traceable": False,
                    "locators_verifiable": False,
                    "boundaries_explicit": True,
                    "broken_refs_fail": False,
                },
                "issue_9_criteria_passed": 1,
                "issue_9_criteria_total": 4,
                "issue_9_ready": False,
            }
            _build_issue9_fixture(
                root,
                sources_records=records,
                checker_payload=checker_fail,
                checker_exit_code=1,
            )

            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}
            self.assertEqual(by_id[9]["status"], "in_progress")
            self.assertIn("待复核 1 条", by_id[9]["note"])
            self.assertIn("断链 1 处", by_id[9]["note"])

            pm = build_pm_report(root)
            self.assertFalse(pm["metrics"]["issue_9_ready"])
            self.assertTrue(any(act.get("issue") == "#9" for act in pm["now_what"]["actions"]))


class TestIssue9HTTPContract(unittest.TestCase):
    server: StudioHTTPServer
    thread: threading.Thread
    base_url: str

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        checker_pass = {
            "ok": True,
            "strict_ok": True,
            "total": 3,
            "verified": 3,
            "pending": 0,
            "errors": 0,
            "reference_checks": {
                "files_scanned": 4,
                "total_inline_refs": 16,
                "dangling_refs": [],
                "missing_backrefs": [],
                "path_leaks": [],
            },
            "issue_9_criteria": {
                "claims_traceable": True,
                "locators_verifiable": True,
                "boundaries_explicit": True,
                "broken_refs_fail": True,
            },
            "issue_9_criteria_passed": 4,
            "issue_9_criteria_total": 4,
            "issue_9_ready": True,
        }
        _build_issue9_fixture(
            self.root,
            sources_records=_sample_verified_records(),
            checker_payload=checker_pass,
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

    def test_api_audit_sources_and_overview_expose_issue9_telemetry(self) -> None:
        st_src, src = self._get_json("/api/audit/sources")
        self.assertEqual(st_src, 200)
        self.assertTrue(src["strict_ok"])
        self.assertTrue(src["issue_9_ready"])
        self.assertEqual(src["issue_9_criteria_passed"], 4)
        self.assertEqual(src["issue_9_criteria_total"], 4)
        self.assertEqual(
            src["issue_9_criteria"],
            {
                "claims_traceable": True,
                "locators_verifiable": True,
                "boundaries_explicit": True,
                "broken_refs_fail": True,
            },
        )
        self.assertEqual(src["reference_checks"]["files_scanned"], 4)
        self.assertEqual(src["reference_checks"]["total_inline_refs"], 16)
        self.assertEqual(src["reference_checks"]["dangling_refs"], [])
        self.assertEqual(src["reference_checks"]["missing_backrefs"], [])
        self.assertEqual(src["reference_checks"]["path_leaks"], [])

        st_ov, ov = self._get_json("/api/overview")
        self.assertEqual(st_ov, 200)
        by_id = {item["id"]: item for item in ov["issues_progress"]}
        self.assertEqual(by_id[9]["status"], "done")
        self.assertIn("4/4 验收标准通过", by_id[9]["note"])


class TestIssue9WebAssets(unittest.TestCase):
    def test_web_zero_external_urls_and_no_native_dialogs(self) -> None:
        for rel in ("web/index.html", "web/styles.css", "web/app.js"):
            content = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotRegex(
                content,
                r"https?://",
                f"Hardcoded external URL found in {rel}",
            )

        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(", app_js))

    def test_sources_ref_integrity_bar_and_issue9_hooks_present(self) -> None:
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")
        styles_css = (REPO_ROOT / "web" / "styles.css").read_text(encoding="utf-8")

        self.assertIn(f"v{__version__} · Local", index_html)
        self.assertIn(".sources-ref-integrity-bar", styles_css)
        self.assertIn(".issue9-criteria-grid", styles_css)
        self.assertIn(".issue9-criterion-chip", styles_css)

        required_tokens = [
            'data-testid="sources-ref-integrity-bar"',
            'data-testid="issue9-status-badge"',
            'data-testid="issue9-criterion-',
            "双向引用与来源校验状态条",
            "来源闭环",
            "主张可追溯",
            "位置版本可复核",
            "证明边界明确",
            "断链自动报错",
            "扫描文稿",
            "内联引用",
            "路径泄露",
        ]
        for token in required_tokens:
            self.assertIn(token, app_js, f"Missing expected v0.4.3 UI token in web/app.js: {token}")


if __name__ == "__main__":
    unittest.main()
