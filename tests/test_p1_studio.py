"""Unit and integration tests for Studio v0.4.2 P1 #9 & #11 integration and UI."""

from __future__ import annotations

import http.client
import json
import os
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
from report_paper.audit_engine import audit_rehearsal, build_overview, inspect_offline_fallback
from report_paper.pm_report import build_pm_report, format_pm_report
from report_paper.quality_scorer import evaluate_quality
from report_paper.server import StudioHTTPServer, create_server

# Minimal valid 1x1 transparent PNG
MINIMAL_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _build_p1_fixture(
    root: Path,
    *,
    verified_sources: int = 11,
    total_sources: int = 13,
    with_screenshots: bool = True,
    with_rehearsal_evidence_json: bool = True,
) -> None:
    """Create an isolated v0.4.2 workspace fixture for P1 #9 & #11 testing."""
    _write_text(root / "README.md", "# Private Root README\nShould never be exposed via /fallback.\n")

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
                "## 0–50分钟｜开场与历史课堂边界",
                "正文强调证据边界与降级备用方案。",
                "",
                "## 50–100分钟｜三大现场演示与备课流",
                "正文强调不能证明的边界与教师确认闸门。",
                "",
                "## 100–150分钟｜反思与落地",
                "正文总结，控制节奏。",
                "",
            ]
        ),
    )
    _write_text(lecture_dir / "来源与成稿审计.md", "# 来源与成稿审计\n")
    _write_text(
        lecture_dir / "演示演练证据.md",
        "\n".join(
            [
                "# 三类现场演示的版本与演练证据",
                "",
                "| 案例 | 现场前置条件 | 应观察到的结果 | 本次结果 | 证据位置 |",
                "|---|---|---|---|---|",
                "| `lsflow.net` | 演示账号；浏览器版本 | 未确认不可推进；断网切离线 | **真机未运行（Pending）** | 离线应急卡 |",
                "| WPS 网页课件加载项 | WPS 版本；加载项注册 | 翻页先推网页后切幻灯片；故障切静态页 | **真机未运行（Pending）** | 离线应急卡 |",
                "| 豆包放映窗口 | macOS 屏幕录制与辅助功能授权 | 放映定位浮窗；心跳过期隐藏 | **真机未运行（Pending）** | 离线应急卡 |",
                "",
            ]
        ),
    )

    # Sources manifest (P1 #9)
    sources_list = []
    for idx in range(1, total_sources + 1):
        is_ver = idx <= verified_sources
        sources_list.append(
            {
                "source_id": f"src-{idx:02d}",
                "type": "primary_web" if is_ver else "book",
                "status": "verified_primary_web" if is_ver else "needs_verification",
                "title": f"来源条目 {idx}",
                "claims": [f"关键主张 {idx}"],
                "can_prove": f"可证明范围 {idx}",
                "cannot_prove": f"不可外推边界 {idx}",
                "locator": {"url": f"https://example.test/src-{idx:02d}"},
            }
        )
    _write_text(
        root / "sources.yaml",
        json.dumps({"schema_version": 1, "sources": sources_list}, ensure_ascii=False, indent=2),
    )

    # Offline fallback bundle + optional nested screenshots
    fb_dir = lecture_dir / "offline-fallback"
    _write_text(fb_dir / "index.html", "<!doctype html><html><body>Fallback Hub</body></html>")
    _write_text(fb_dir / "lsflow-fallback.html", "<!doctype html><html><body>LSFlow Deck</body></html>")
    _write_text(fb_dir / "wps-addon-fallback.html", "<!doctype html><html><body>WPS Deck</body></html>")
    _write_text(fb_dir / "doubao-window-fallback.html", "<!doctype html><html><body>Doubao Deck</body></html>")
    # Disallowed extension inside fallback dir for security testing
    _write_text(fb_dir / "secret.py", "print('should not be served')\n")
    _write_text(fb_dir / ".env", "SECRET=1\n")

    manifest_payload: dict[str, Any] = {
        "schema_version": 2,
        "generated_at": "2026-12-22",
        "offline_ready": True,
        "cases": [
            {"id": "case-1-lsflow-gate", "path": "lsflow-fallback.html"},
            {"id": "case-2-wps-addon-handoff", "path": "wps-addon-fallback.html"},
            {"id": "case-3-doubao-window-fallback", "path": "doubao-window-fallback.html"},
        ],
    }

    if with_screenshots:
        shots_dir = fb_dir / "screenshots"
        shot_specs = [
            ("case1-lsflow-live", "lsflow", "lsflow.net 公开页面实测截图", "screenshots/case1-lsflow-live.png", "live"),
            ("case1-lsflow-fallback", "lsflow", "lsflow 11步确认闸门离线卡", "screenshots/case1-lsflow-fallback.png", "offline_fallback"),
            ("case2-wps-fallback", "wps-addin", "WPS 3节拍翻页交接离线卡", "screenshots/case2-wps-fallback.png", "offline_fallback"),
            ("case3-doubao-fallback", "doubao-window", "豆包心跳过期降级状态截图", "screenshots/case3-doubao-fallback.png", "offline_fallback"),
        ]
        manifest_shots = []
        for sid, cid, title, rel_path, kind in shot_specs:
            _write_bytes(fb_dir / rel_path, MINIMAL_PNG_BYTES)
            manifest_shots.append(
                {
                    "id": sid,
                    "case_id": cid,
                    "title": title,
                    "path": rel_path,
                    "kind": kind,
                    "captured_at": "2026-12-22",
                    "bytes": len(MINIMAL_PNG_BYTES),
                }
            )
        manifest_payload["screenshots"] = manifest_shots

    _write_text(
        fb_dir / "manifest.json",
        json.dumps(manifest_payload, ensure_ascii=False, indent=2),
    )

    if with_rehearsal_evidence_json:
        evidence_payload = {
            "schema_version": 1,
            "generated_at": "2026-12-22",
            "revalidation_policy": {
                "mandatory": True,
                "max_validity_days": 14,
                "triggers": [
                    {
                        "id": "source_sha_changed",
                        "title": "源码 SHA 变更",
                        "description": "任意演示组件锁定 commit SHA 发生变化时须重新演练。",
                    },
                    {
                        "id": "os_upgraded",
                        "title": "系统升级",
                        "description": "macOS 或 Windows 操作系统版本升级后须重新核验权限与渲染。",
                    },
                    {
                        "id": "wps_changed",
                        "title": "WPS 变更",
                        "description": "WPS Office 或互动网页加载项更新后须重测翻页交接。",
                    },
                    {
                        "id": "permission_revoked",
                        "title": "权限撤销",
                        "description": "辅助功能或屏幕录制系统授权撤销/重置时须重新验证。",
                    },
                ],
            },
            "environment_snapshot": {
                "os_name": "macOS",
                "os_version": "15.2",
                "accessibility_granted": True,
                "screen_recording_granted": False,
                "wps_office_detected": True,
            },
            "evidence_cases": [
                {
                    "case_id": "lsflow",
                    "status": "public_live_and_offline_verified",
                    "notes": "已完成公开访问实测与离线卡截图留存",
                },
                {
                    "case_id": "wps-addin",
                    "status": "offline_verified_hardware_pending",
                    "notes": "已完成离线卡 3 节拍交接截图留存，待真机 WPS 实测",
                },
                {
                    "case_id": "doubao-window",
                    "status": "offline_verified_hardware_pending",
                    "notes": "已完成离线卡心跳过期降级截图留存，待真机权限实测",
                },
            ],
        }
        _write_text(
            lecture_dir / "rehearsal-evidence.json",
            json.dumps(evidence_payload, ensure_ascii=False, indent=2),
        )

    _write_text(root / "web" / "index.html", "<!doctype html><html><body>v0.4.2 · Local</body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", "console.log('v0.4.2');")


class TestP1BackendAndScoring(unittest.TestCase):
    def test_version_bumped_to_042(self) -> None:
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject)
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn(f"v{__version__} · Local", index_html)

    def test_rehearsal_evidence_and_screenshots_exposed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_p1_fixture(root, with_screenshots=True, with_rehearsal_evidence_json=True)

            fb = inspect_offline_fallback(root)
            self.assertEqual(fb["screenshots_count"], 4)
            self.assertEqual(len(fb["screenshots"]), 4)

            reh = audit_rehearsal(root)
            self.assertEqual(reh["screenshots_count"], 4)
            self.assertEqual(len(reh["screenshots"]), 4)
            first = reh["screenshots"][0]
            self.assertEqual(first["id"], "case1-lsflow-live")
            self.assertEqual(first["case_id"], "lsflow")
            self.assertEqual(first["url"], "/fallback/screenshots/case1-lsflow-live.png")
            self.assertEqual(first["kind"], "live")
            self.assertEqual(first["bytes"], len(MINIMAL_PNG_BYTES))
            self.assertEqual(first["captured_at"], "2026-12-22")

            policy = reh["revalidation_policy"]
            self.assertIsNotNone(policy)
            self.assertTrue(policy["mandatory"])
            self.assertEqual(policy["max_validity_days"], 14)
            self.assertEqual(len(policy["triggers"]), 4)

            env = reh["environment_snapshot"]
            self.assertEqual(env["os_name"], "macOS")
            self.assertEqual(env["os_version"], "15.2")
            self.assertTrue(env["accessibility_granted"])
            self.assertFalse(env["screen_recording_granted"])
            self.assertTrue(env["wps_office_detected"])

            self.assertEqual(len(reh["evidence_cases"]), 3)

    def test_rehearsal_graceful_empty_fallback_when_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_p1_fixture(root, with_screenshots=False, with_rehearsal_evidence_json=False)

            reh = audit_rehearsal(root)
            self.assertEqual(reh["screenshots"], [])
            self.assertEqual(reh["screenshots_count"], 0)
            self.assertIsNone(reh["revalidation_policy"])
            self.assertEqual(reh["environment_snapshot"], {})
            self.assertEqual(reh["evidence_cases"], [])

    def test_overview_dynamic_issue9_and_issue11_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_partial:
            root = Path(tmp_partial)
            _build_p1_fixture(root, verified_sources=11, total_sources=13)
            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}

            self.assertEqual(by_id[9]["status"], "in_progress")
            self.assertIn("已核验 11/13", by_id[9]["note"])
            self.assertIn("待复核 2 条", by_id[9]["note"])
            self.assertIn("错误 0 条", by_id[9]["note"])

            self.assertEqual(by_id[11]["status"], "in_progress")
            self.assertIn("离线备用演示页 3/3 已就绪", by_id[11]["note"])
            self.assertIn("4 张脱敏截图", by_id[11]["note"])
            self.assertIn("已启用重验规则", by_id[11]["note"])

        with tempfile.TemporaryDirectory() as tmp_full:
            root_full = Path(tmp_full)
            _build_p1_fixture(root_full, verified_sources=13, total_sources=13)
            ov_full = build_overview(root_full)
            by_id_full = {item["id"]: item for item in ov_full["issues_progress"]}
            self.assertEqual(by_id_full[9]["status"], "done")
            self.assertIn("已核验 13/13", by_id_full[9]["note"])

    def test_quality_scorer_rewards_screenshots_and_revalidation_policy_within_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_without, tempfile.TemporaryDirectory() as tmp_with:
            root_without = Path(tmp_without)
            root_with = Path(tmp_with)
            _build_p1_fixture(root_without, with_screenshots=False, with_rehearsal_evidence_json=False)
            _build_p1_fixture(root_with, with_screenshots=True, with_rehearsal_evidence_json=True)

            q_without = evaluate_quality(root_without)
            q_with = evaluate_quality(root_with)

            self.assertFalse(q_without["blocked"])
            self.assertFalse(q_with["blocked"])

            dim_without = next(d for d in q_without["dimensions"] if d["id"] == "audience_and_rehearsal_loop")
            dim_with = next(d for d in q_with["dimensions"] if d["id"] == "audience_and_rehearsal_loop")

            self.assertGreater(dim_with["score"], dim_without["score"])
            self.assertLessEqual(dim_with["score"], dim_with["max_score"])
            self.assertAlmostEqual(dim_with["score"] - dim_without["score"], 3.5, places=2)

    def test_pm_report_reflects_p1_source_and_rehearsal_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_p1_fixture(root, verified_sources=13, total_sources=13)
            report = build_pm_report(root)

            self.assertEqual(report["version"], __version__)
            self.assertEqual(report["metrics"]["sources_verified"], 13)
            self.assertEqual(report["metrics"]["sources_total"], 13)
            self.assertEqual(report["metrics"]["rehearsal_screenshots_count"], 4)
            self.assertTrue(report["metrics"]["revalidation_policy_mandatory"])
            self.assertEqual(report["metrics"]["revalidation_triggers_count"], 4)

            what_text = "\n".join(report["what"]["bullets"])
            self.assertIn("13/13", what_text)
            self.assertIn("4 张", what_text)
            self.assertIn("强制重验触发规则", what_text)

            gut_text = "\n".join(report["gut"]["risks"])
            self.assertIn("4 张脱敏截图", gut_text)

            now_text = "\n".join(a["action"] for a in report["now_what"]["actions"])
            self.assertIn("4 张脱敏截图", now_text)

            formatted = format_pm_report(report)
            self.assertIn("[WHAT]", formatted)
            self.assertIn("[GUT]", formatted)
            self.assertIn("[NOW WHAT]", formatted)


class TestP1HTTPStaticAndAPI(unittest.TestCase):
    server: StudioHTTPServer
    thread: threading.Thread
    base_url: str

    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_p1_fixture(self.root, verified_sources=11, total_sources=13)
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

    def _get_raw(self, path: str) -> tuple[int, dict[str, str], bytes]:
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=10)
        try:
            conn.request("GET", path)
            resp = conn.getresponse()
            body = resp.read()
            headers = {k.lower(): v for k, v in resp.getheaders()}
            return resp.status, headers, body
        finally:
            conn.close()

    def test_nested_screenshot_and_top_level_fallback_serving(self) -> None:
        # 1. Nested PNG screenshot
        st_png, hdr_png, body_png = self._get_raw("/fallback/screenshots/case1-lsflow-live.png")
        self.assertEqual(st_png, 200)
        self.assertEqual(hdr_png.get("content-type"), "image/png")
        self.assertEqual(body_png, MINIMAL_PNG_BYTES)

        # 2. Top-level HTML deck
        st_html, hdr_html, body_html = self._get_raw("/fallback/lsflow-fallback.html")
        self.assertEqual(st_html, 200)
        self.assertEqual(hdr_html.get("content-type"), "text/html; charset=utf-8")
        self.assertIn(b"LSFlow Deck", body_html)

        # 3. Manifest JSON
        st_json, hdr_json, body_json = self._get_raw("/fallback/manifest.json")
        self.assertEqual(st_json, 200)
        self.assertEqual(hdr_json.get("content-type"), "application/json; charset=utf-8")
        parsed = json.loads(body_json.decode("utf-8"))
        self.assertEqual(len(parsed["screenshots"]), 4)

    def test_fallback_security_traversal_symlink_and_disallowed_extensions(self) -> None:
        # Raw path traversal via nested screenshots directory
        st_trav, _, _ = self._get_raw("/fallback/screenshots/../../README.md")
        self.assertIn(st_trav, (400, 403, 404))

        # URL-encoded traversal
        st_enc, _, _ = self._get_raw("/fallback/screenshots/%2e%2e/%2e%2e/README.md")
        self.assertIn(st_enc, (400, 403, 404))

        # Hidden dotfile rejected with 400
        st_dot, _, _ = self._get_raw("/fallback/.env")
        self.assertEqual(st_dot, 400)

        # Disallowed extension inside fallback dir rejected with 400
        st_ext, _, _ = self._get_raw("/fallback/secret.py")
        self.assertEqual(st_ext, 400)

        # Missing screenshot returns 404
        st_404, _, _ = self._get_raw("/fallback/screenshots/does-not-exist.png")
        self.assertEqual(st_404, 404)

        # Symlink escaping offline-fallback root must be rejected
        fb_dir = self.root / "outputs" / "ai-history-lecture" / "offline-fallback" / "screenshots"
        escape_link = fb_dir / "escape.png"
        try:
            os.symlink(str(self.root / "README.md"), str(escape_link))
        except OSError:
            self.skipTest("Symlinks not supported in this environment")
        st_sym, _, _ = self._get_raw("/fallback/screenshots/escape.png")
        self.assertIn(st_sym, (400, 403, 404))

    def test_api_rehearsal_and_overview_http_contracts(self) -> None:
        st_r, reh = self._get_json("/api/rehearsal")
        self.assertEqual(st_r, 200)
        self.assertEqual(reh["screenshots_count"], 4)
        self.assertEqual(len(reh["screenshots"]), 4)
        self.assertTrue(reh["revalidation_policy"]["mandatory"])
        self.assertEqual(reh["environment_snapshot"]["os_name"], "macOS")
        self.assertEqual(len(reh["evidence_cases"]), 3)

        st_ov, ov = self._get_json("/api/overview")
        self.assertEqual(st_ov, 200)
        by_id = {item["id"]: item for item in ov["issues_progress"]}
        self.assertEqual(by_id[9]["status"], "in_progress")
        self.assertIn("已核验 11/13", by_id[9]["note"])
        self.assertIn("4 张脱敏截图", by_id[11]["note"])
        self.assertIn("已启用重验规则", by_id[11]["note"])


class TestP1WebAssets(unittest.TestCase):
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

    def test_revalidation_banner_and_screenshots_wall_hooks_present(self) -> None:
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")
        styles_css = (REPO_ROOT / "web" / "styles.css").read_text(encoding="utf-8")

        self.assertIn(f"v{__version__} · Local", index_html)
        self.assertIn(".revalidation-policy-banner", styles_css)
        self.assertIn(".rehearsal-screenshots-grid", styles_css)
        self.assertIn(".screenshot-lightbox", styles_css)

        required_tokens = [
            'data-testid="revalidation-policy-banner"',
            'data-testid="revalidation-env-snapshot"',
            'data-testid="rehearsal-screenshots-grid"',
            'data-testid="rehearsal-screenshot-',
            'data-testid="screenshot-lightbox"',
            'data-testid="btn-close-screenshot-lightbox"',
            "演练版本与权限重验触发规则",
            "脱敏实测与离线备用截图证据墙",
            "公开实测",
            "离线备用",
            "源码 SHA 变更",
            "系统升级",
            "WPS 变更",
            "权限撤销",
        ]
        for token in required_tokens:
            self.assertIn(token, app_js, f"Missing expected v0.4.2 UI token in web/app.js: {token}")


if __name__ == "__main__":
    unittest.main()
