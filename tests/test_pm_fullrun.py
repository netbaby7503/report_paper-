"""Comprehensive unit and integration tests for Report Paper Studio v0.4.0 Writing PM Full-Run."""

from __future__ import annotations

import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from report_paper import __version__
from report_paper.audit_engine import audit_code_baseline, audit_sources, build_overview
from report_paper.corpus_search import search_internal_corpus
from report_paper.doctor import run_doctor
from report_paper.pipeline import EDITORIAL_STAGE_IDS
from report_paper.pm_report import build_pm_report
from report_paper.server import StudioHTTPServer, create_server


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_fullrun_fixture(
    root: Path,
    *,
    all_sources_verified: bool = False,
    with_fallback_bundle: bool = True,
    with_baseline_tool: bool = False,
    baseline_all_clean: bool = False,
    with_project: bool = True,
) -> None:
    """Create an isolated v0.4.0 workspace fixture."""
    roles = [
        ("intent-auditor", "意图审计师", 1, "明确讲座目标与放行闸门。"),
        ("corpus-curator", "本体知识库搜集整理师", 2, "严格遵循先内后外原则检索本地知识库。"),
        ("talk-lecture-architect", "演讲与讲座架构师", 3, "负责 150 分钟模块拆解与时间预算闭环。"),
        ("story-evidence-curator", "故事与素材搜集大师", 4, "核查史料与案例的能证明与不能证明边界。"),
        ("text-master", "文本大师", 5, "负责口语朗读化打磨与转场锚点句。"),
    ]
    stages = []
    for role_id, name, order, desc in roles:
        _write_text(
            root / "roles" / role_id / "SKILL.md",
            f"---\nname: {role_id}\ndescription: {desc}\n---\n\n# {name}\n\n{desc}\n",
        )
        _write_text(root / "roles" / role_id / "checklists.md", f"# {name} 检查清单\n\n- 核对边界\n")
        stages.append({"stage_id": f"stage-{order}", "stage_order": order, "role_id": role_id, "name": name})

    _write_text(
        root / "roles" / "manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "governance": {"downstream_isolation": {"auto_transition_allowed": False}},
                "stages": stages,
            },
            ensure_ascii=False,
            indent=2,
        ),
    )

    # Lecture manuscript (exact 150 min)
    _write_text(
        root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        "\n".join(
            [
                "# AI赋能历史教学讲座成稿",
                "",
                "## 0–30分钟｜开场锚定：回到历史课堂真实难题",
                "大家好，今天围绕历史史料实证与教师专业判断展开，注意单一案例不能证明普遍提分。",
                "",
                "## 30–90分钟｜lsflow.net 备课流程与史料边界",
                "展示 lsflow.net 互动设计，并明确降级备用方案。",
                "",
                "## 90–150分钟｜WPS 加载项、豆包放映窗口与迁移收束",
                "完成双轨处方卡与断网降级切换演示，所有待核主张均保留边界说明。",
                "",
            ]
        ),
    )
    _write_text(
        root / "outputs" / "ai-history-lecture" / "来源与成稿审计.md",
        "# 来源与成稿审计\n\n核对能证明与不能证明边界。\n",
    )
    _write_text(
        root / "outputs" / "ai-history-lecture" / "演示演练证据.md",
        "\n".join(
            [
                "# 演示演练证据",
                "",
                "| 案例 | 现场前置条件 | 应观察到的结果 | 本次结果 | 证据位置 |",
                "| --- | --- | --- | --- | --- |",
                "| 案例一：`lsflow.net` | 网络正常；备课账号已登录 | 打开 0-10 步骤流并演示切换离线备用页面 | 待执行 | 待补录屏 |",
                "| 案例二：WPS 网页课件加载项 | WPS 加载项已启用 | 嵌入史料卡片并支持断网降级 | 待执行 | 待补录屏 |",
                "| 案例三：豆包放映窗口 | 豆包桌面端就绪 | 实时问答并随时切回静态离线卡片 | 待执行 | 待补录屏 |",
                "",
            ]
        ),
    )

    # Sources YAML testing all `verified*` statuses
    sources_list = [
        {
            "source_id": "src-web-01",
            "type": "primary_web",
            "status": "verified_primary_web",
            "title": "公开官网核验条目",
            "claims": ["官网说明核验通过"],
            "can_prove": "官网功能边界",
            "cannot_prove": "课堂长期效果",
            "locator": {"url": "https://example.test/doc"},
        },
        {
            "source_id": "src-bib-02",
            "type": "bibliographic",
            "status": "verified_bibliographic",
            "title": "出版书目核验条目",
            "claims": ["历史教学法专著引文核验"],
            "can_prove": "原始出版观点",
            "cannot_prove": "全体样本适用",
            "locator": {"author": "某学者", "title": "历史教学论"},
        },
        {
            "source_id": "src-repo-03",
            "type": "code_repo",
            "status": "verified_repo_snapshot",
            "title": "代码快照核验条目",
            "claims": ["lsflow 仓库步骤定义核验"],
            "can_prove": "代码结构",
            "cannot_prove": "线上无故障",
            "locator": {"repository_alias": "lesson-plan-web-2"},
        },
        {
            "source_id": "src-priv-04",
            "type": "private_notes",
            "status": "verified_private_hash",
            "title": "私域笔记哈希核验条目",
            "claims": ["netbaby7503 原始教研笔记摘录"],
            "can_prove": "作者原声观点",
            "cannot_prove": "外部普适规律",
            "locator": {"workspace": "tana-private"},
        },
        {
            "source_id": "src-pending-05",
            "type": "external",
            "status": "verified" if all_sources_verified else "needs_verification",
            "title": "待复核外部条目",
            "claims": ["需复核的外部报告数据"],
            "can_prove": "单一机构报告",
            "cannot_prove": "全国统一结论",
            "locator": {"url": "https://example.test/report"},
        },
    ]
    _write_text(
        root / "sources.yaml",
        json.dumps({"schema_version": 1, "sources": sources_list}, ensure_ascii=False, indent=2),
    )

    if with_fallback_bundle:
        fb_dir = root / "outputs" / "ai-history-lecture" / "offline-fallback"
        _write_text(
            fb_dir / "manifest.json",
            json.dumps(
                {
                    "schema_version": 1,
                    "hub": "index.html",
                    "decks": [
                        "lsflow-fallback.html",
                        "wps-addon-fallback.html",
                        "doubao-window-fallback.html",
                    ],
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        _write_text(fb_dir / "index.html", "<!doctype html><html><body><h1>Offline Hub</h1></body></html>")
        _write_text(fb_dir / "lsflow-fallback.html", "<!doctype html><html><body><h1>LSFlow Fallback</h1></body></html>")
        _write_text(fb_dir / "wps-addon-fallback.html", "<!doctype html><html><body><h1>WPS Addon Fallback</h1></body></html>")
        _write_text(fb_dir / "doubao-window-fallback.html", "<!doctype html><html><body><h1>Doubao Fallback</h1></body></html>")

    if with_baseline_tool:
        ext_state = "clean" if baseline_all_clean else "dirty"
        ext_clean_bool = "True" if baseline_all_clean else "False"
        overall_status = "PASS" if baseline_all_clean else "WARN"
        _write_text(
            root / "tools" / "audit_code_baseline.py",
            f"""#!/usr/bin/env python3
import json
import sys
from pathlib import Path

def audit_baseline(repo_root: Path):
    return {{
        "status": "{overall_status}",
        "primary": {{"status": "PASS", "commit": "aff77b0174d6", "clean": True}},
        "external_repos": [
            {{"name": "lesson-plan-web-2", "exists": True, "working_tree": "{ext_state}", "clean": {ext_clean_bool}}},
            {{"name": "wps-addin-demo", "exists": True, "working_tree": "clean", "clean": True}},
        ],
    }}

if __name__ == "__main__":
    print(json.dumps(audit_baseline(Path.cwd()), ensure_ascii=False))
""",
        )

    if with_project:
        # Write a legacy project WITHOUT stage_reviews to test backward-compatible hydration!
        legacy_proj = {
            "id": "legacy-history-demo",
            "slug": "legacy-history-demo",
            "created_at": "2026-12-20T10:00:00Z",
            "inputs": {
                "title": "历史课堂 AI 协作旧版小样",
                "audience": "高中历史教师",
                "duration_minutes": 90,
                "tone": "讲台口语",
                "core_thesis": "守住史料实证与教师专业判断",
                "key_cases": ["lsflow.net 流程"],
            },
            "stages": {
                "opening_draft": {"script": "各位老师好，这是旧版小样的开场白。"},
                "blueprint": {"sections": []},
                "quality_gate": {"budget_status": "PASS"},
            },
            "blueprint_markdown": "# 历史课堂 AI 协作旧版小样\n\n## 0–90分钟｜主干\n\n包含关键关键词：史料互证与离线兜底。\n",
        }
        _write_text(
            root / "projects" / "legacy-history-demo.json",
            json.dumps(legacy_proj, ensure_ascii=False, indent=2),
        )
        _write_text(
            root / "projects" / "legacy-history-demo" / "blueprint.md",
            legacy_proj["blueprint_markdown"],
        )

    _write_text(root / "web" / "index.html", "<!doctype html><html><body>Studio v0.4.0</body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", "console.log('v0.4.0');")


class _HTTPTestMixin:
    server: StudioHTTPServer
    thread: threading.Thread
    base_url: str

    def start_server(self, root: Path) -> None:
        self.server = create_server("127.0.0.1", 0, root)
        port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop_server(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, str], Any]:
        url = f"{self.base_url}{path}"
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {"Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json; charset=utf-8"
        req = Request(url, data=body, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, dict(resp.headers), json.loads(raw)
        except HTTPError as err:
            raw = err.read().decode("utf-8")
            return err.code, dict(err.headers), json.loads(raw)

    def request_raw(self, path: str) -> tuple[int, dict[str, str], bytes]:
        url = f"{self.base_url}{path}"
        req = Request(url, method="GET")
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except HTTPError as err:
            return err.code, dict(err.headers), err.read()


class TestPMFullRunAPI(_HTTPTestMixin, unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_fullrun_fixture(
            self.root,
            all_sources_verified=False,
            with_fallback_bundle=True,
            with_baseline_tool=True,
            baseline_all_clean=False,
            with_project=True,
        )
        self.start_server(self.root)

    def tearDown(self) -> None:
        self.stop_server()
        self.tmpdir.cleanup()

    def test_version_matches_package_version(self) -> None:
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        st, _, health = self.request_json("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(health["version"], __version__)

    def test_6_stage_editorial_review_state_machine_and_legacy_hydration(self) -> None:
        # 1. Legacy project loads with default stage_reviews safely hydrated
        st_leg, _, leg_data = self.request_json("GET", "/api/projects/legacy-history-demo")
        self.assertEqual(st_leg, 200)
        leg_proj = leg_data["project"]
        self.assertEqual(leg_proj["approved_stages_count"], 0)
        self.assertEqual(leg_proj["editorial_status"], "IN_REVIEW")
        self.assertEqual(set(leg_proj["stage_reviews"].keys()), set(EDITORIAL_STAGE_IDS))
        self.assertEqual(leg_proj["review_history"], [])

        # 2. Newly generated project also starts with default stage_reviews
        st_gen, _, gen_data = self.request_json(
            "POST",
            "/api/projects/generate",
            payload={"title": "六阶段审校测试讲座", "duration_minutes": 90},
        )
        self.assertEqual(st_gen, 201)
        pid = gen_data["project"]["id"]
        self.assertEqual(gen_data["project"]["approved_stages_count"], 0)
        self.assertEqual(gen_data["project"]["editorial_status"], "IN_REVIEW")

        # 3. Approve stage 1 with default reviewer ("周老师")
        st_r1, _, r1 = self.request_json(
            "POST",
            f"/api/projects/{pid}/stage-review",
            payload={"stage_id": "intent", "decision": "approved", "comment": "意图边界清晰"},
        )
        self.assertEqual(st_r1, 200)
        self.assertEqual(r1["status"], "reviewed")
        self.assertEqual(r1["project"]["approved_stages_count"], 1)
        self.assertEqual(r1["project"]["editorial_status"], "IN_REVIEW")
        self.assertEqual(r1["project"]["stage_reviews"]["intent"]["reviewer"], "周老师")
        self.assertEqual(len(r1["project"]["review_history"]), 1)

        # 4. Request revision on corpus -> editorial_status becomes REVISION_REQUESTED
        st_r2, _, r2 = self.request_json(
            "POST",
            f"/api/projects/{pid}/stage-review",
            payload={
                "stage_id": "corpus",
                "decision": "revision_requested",
                "reviewer": "教研组长",
                "comment": "需补本体原始语录",
            },
        )
        self.assertEqual(st_r2, 200)
        self.assertEqual(r2["project"]["approved_stages_count"], 1)
        self.assertEqual(r2["project"]["editorial_status"], "REVISION_REQUESTED")
        self.assertEqual(len(r2["project"]["review_history"]), 2)

        # 5. Approve remaining 5 stages (including corpus) -> 6/6 APPROVED
        for sid in ("corpus", "blueprint", "evidence", "text", "audit"):
            st_ok, _, res_ok = self.request_json(
                "POST",
                f"/api/projects/{pid}/stage-review",
                payload={"stage_id": sid, "decision": "approved", "comment": f"{sid} ok"},
            )
            self.assertEqual(st_ok, 200)
        self.assertEqual(res_ok["project"]["approved_stages_count"], 6)
        self.assertEqual(res_ok["project"]["editorial_status"], "APPROVED")
        self.assertEqual(len(res_ok["project"]["review_history"]), 7)

        # 6. Verify persisted on reload
        st_get, _, got = self.request_json("GET", f"/api/projects/{pid}")
        self.assertEqual(st_get, 200)
        self.assertEqual(got["project"]["editorial_status"], "APPROVED")
        self.assertEqual(got["project"]["approved_stages_count"], 6)

        # 7. Validation & error handling
        self.assertEqual(
            self.request_json(
                "POST",
                f"/api/projects/{pid}/stage-review",
                payload={"stage_id": "unknown", "decision": "approved"},
            )[0],
            400,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                f"/api/projects/{pid}/stage-review",
                payload={"stage_id": "intent", "decision": "maybe"},
            )[0],
            400,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/projects/nonexistent-id/stage-review",
                payload={"stage_id": "intent", "decision": "approved"},
            )[0],
            404,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/projects/..%2Fsecret/stage-review",
                payload={"stage_id": "intent", "decision": "approved"},
            )[0],
            400,
        )

    def test_internal_first_corpus_search_and_secret_exclusion(self) -> None:
        # Plant a secret line inside an output file to verify it is skipped
        _write_text(
            self.root / "outputs" / "ai-history-lecture" / "secret-check.md",
            "# 检索安全测试\n\nAPI_KEY=sk-1234567890abcdef1234567890\n正常可检索关键词：史料互证。\n",
        )

        qs = urlencode({"q": "史料互证", "limit": 10})
        st, _, data = self.request_json("GET", f"/api/corpus/search?{qs}")
        self.assertEqual(st, 200)
        self.assertEqual(data["strategy"], "internal_first")
        self.assertGreaterEqual(data["total_matches"], 2)
        categories = {item["category"] for item in data["results"]}
        self.assertTrue({"manuscript", "project"}.issubset(categories))
        for item in data["results"]:
            self.assertIn("title", item)
            self.assertIn("path", item)
            self.assertIn("line", item)
            self.assertIn("snippet", item)
            self.assertGreater(item["score"], 0)
            self.assertNotIn("sk-1234567890", item["snippet"])

        # Direct query for secret token yields 0 matches
        st_sec, _, sec_data = self.request_json(
            "GET", "/api/corpus/search?q=sk-1234567890abcdef1234567890"
        )
        self.assertEqual(st_sec, 200)
        self.assertEqual(sec_data["total_matches"], 0)

        # Role + source matches
        qs_lsflow = urlencode({"q": "lsflow", "limit": 20})
        st_ls, _, ls_data = self.request_json("GET", f"/api/corpus/search?{qs_lsflow}")
        self.assertEqual(st_ls, 200)
        ls_cats = {item["category"] for item in ls_data["results"]}
        self.assertIn("source", ls_cats)
        self.assertIn("manuscript", ls_cats)

        # Empty query & bad limit
        st_empty, _, empty_data = self.request_json("GET", "/api/corpus/search?q=")
        self.assertEqual(st_empty, 200)
        self.assertEqual(empty_data["total_matches"], 0)
        self.assertEqual(self.request_json("GET", "/api/corpus/search?q=test&limit=abc")[0], 400)
        self.assertEqual(self.request_json("GET", "/api/corpus/search?q=test&limit=999")[0], 400)

    def test_verified_prefix_sources_baseline_fallback_and_dynamic_overview(self) -> None:
        # 1. Sources recognizes all verified_* statuses (4/5 verified, 1 pending, 0 errors)
        st_s, _, src = self.request_json("GET", "/api/audit/sources")
        self.assertEqual(st_s, 200)
        self.assertEqual(src["total"], 5)
        self.assertEqual(src["verified"], 4)
        self.assertEqual(src["pending"], 1)
        self.assertEqual(src["errors"], 0)

        # 2. Code baseline endpoint invokes tools/audit_code_baseline.py
        st_b, _, baseline = self.request_json("GET", "/api/audit/baseline")
        self.assertEqual(st_b, 200)
        self.assertTrue(baseline["available"])
        self.assertEqual(baseline["status"], "WARN")
        self.assertEqual(baseline["external_total"], 2)
        self.assertEqual(baseline["external_clean"], 1)
        self.assertEqual(baseline["external_dirty"], 1)
        self.assertFalse(baseline["all_clean"])

        # 3. Rehearsal exposes offline_fallback and per-case fallback_url
        st_r, _, reh = self.request_json("GET", "/api/rehearsal")
        self.assertEqual(st_r, 200)
        self.assertEqual(reh["offline_fallback"]["decks_ready"], 3)
        self.assertEqual(reh["offline_fallback"]["hub_url"], "/fallback/index.html")
        urls = [c["fallback_url"] for c in reh["cases"]]
        self.assertEqual(
            urls,
            [
                "/fallback/lsflow-fallback.html",
                "/fallback/wps-addon-fallback.html",
                "/fallback/doubao-window-fallback.html",
            ],
        )

        # 4. Static serving of /fallback/* + traversal protection
        st_hub, hdr_hub, body_hub = self.request_raw("/fallback/index.html")
        self.assertEqual(st_hub, 200)
        self.assertIn("text/html", hdr_hub.get("Content-Type", ""))
        self.assertIn(b"Offline Hub", body_hub)

        st_ls, _, body_ls = self.request_raw("/fallback/lsflow-fallback.html")
        self.assertEqual(st_ls, 200)
        self.assertIn(b"LSFlow Fallback", body_ls)

        # Raw traversal blocked with 403
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("GET", "/fallback/../../sources.yaml")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 403)
        finally:
            conn.close()

        st_enc, _, _ = self.request_raw("/fallback/%2e%2e/%2e%2e/sources.yaml")
        self.assertEqual(st_enc, 403)
        st_404, _, _ = self.request_raw("/fallback/missing-page.html")
        self.assertEqual(st_404, 404)

        # 5. Dynamic Overview Milestone Tracker
        st_ov, _, ov = self.request_json("GET", "/api/overview")
        self.assertEqual(st_ov, 200)
        by_id = {item["id"]: item for item in ov["issues_progress"]}
        self.assertEqual(by_id[1]["status"], "done")
        self.assertEqual(by_id[7]["status"], "in_progress")
        self.assertEqual(by_id[9]["status"], "in_progress")
        self.assertIn("已核验 4/5", by_id[9]["note"])
        self.assertEqual(by_id[11]["status"], "in_progress")
        self.assertIn("离线备用演示页 3/3 已就绪", by_id[11]["note"])

    def test_pm_report_endpoint_and_cli(self) -> None:
        st, _, pm = self.request_json("GET", "/api/pm/report")
        self.assertEqual(st, 200)
        self.assertEqual(pm["version"], __version__)
        self.assertEqual(pm["framework"], "What / Gut / So What / Now What")
        for key in ("what", "gut", "so_what", "now_what", "metrics"):
            self.assertIn(key, pm)
        self.assertEqual(len(pm["now_what"]["actions"]), 3)
        self.assertEqual(pm["metrics"]["sources_verified"], 4)
        self.assertEqual(pm["metrics"]["offline_fallback_ready"], 3)

        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC_DIR)
        proc_json = subprocess.run(
            [sys.executable, "-m", "report_paper", "pm-report", "--json", "--repo-root", str(self.root)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_json.returncode, 0, proc_json.stderr)
        cli_data = json.loads(proc_json.stdout)
        self.assertEqual(cli_data["framework"], "What / Gut / So What / Now What")

        proc_text = subprocess.run(
            [sys.executable, "-m", "report_paper", "pm-report", "--repo-root", str(self.root)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_text.returncode, 0, proc_text.stderr)
        for marker in ("[WHAT]", "[GUT]", "[SO WHAT]", "[NOW WHAT]"):
            self.assertIn(marker, proc_text.stdout)


class TestDynamicMilestonesAndDoctorV04(unittest.TestCase):
    def test_all_four_issues_reach_done_when_verified_and_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_fullrun_fixture(
                root,
                all_sources_verified=True,
                with_fallback_bundle=True,
                with_baseline_tool=True,
                baseline_all_clean=True,
                with_project=True,
            )
            # Log PASS + fallback_verified for all 3 rehearsal cases
            from report_paper.storage import append_rehearsal_log

            for cid in ("lsflow", "wps-addin", "doubao-window"):
                append_rehearsal_log(
                    root,
                    {"case_id": cid, "result": "PASS", "fallback_verified": True, "notes": "实机+离线双通过"},
                )

            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}
            self.assertEqual(by_id[1]["status"], "done")
            self.assertEqual(by_id[7]["status"], "done")
            self.assertEqual(by_id[9]["status"], "done")
            self.assertEqual(by_id[11]["status"], "done")

            # Doctor Check 8 -> PASS
            doc = run_doctor(root, port=8791)
            self.assertEqual(doc["version"], __version__)
            self.assertEqual(doc["summary"]["total"], 8)
            fb_check = next(c for c in doc["checks"] if c["id"] == "offline_fallback_bundle")
            self.assertEqual(fb_check["status"], "PASS")

    def test_graceful_degradation_when_baseline_and_fallback_absent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_fullrun_fixture(
                root,
                all_sources_verified=False,
                with_fallback_bundle=False,
                with_baseline_tool=False,
                with_project=False,
            )
            baseline = audit_code_baseline(root)
            self.assertFalse(baseline["available"])
            self.assertEqual(baseline["status"], "UNAVAILABLE")

            # Doctor still exits 0 (WARN due to missing offline-fallback under lecture dir)
            doc = run_doctor(root, port=8792)
            self.assertEqual(doc["summary"]["total"], 8)
            fb_check = next(c for c in doc["checks"] if c["id"] == "offline_fallback_bundle")
            self.assertEqual(fb_check["status"], "WARN")

            # PM report still builds cleanly without baseline tool or projects
            pm = build_pm_report(root)
            self.assertEqual(len(pm["now_what"]["actions"]), 3)

    def test_frontend_hooks_and_offline_policy(self) -> None:
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        app_js = (REPO_ROOT / "web" / "app.js").read_text(encoding="utf-8")

        # Zero external CDN links in index.html
        self.assertNotRegex(index_html, r"""(?:src|href)=["']https?://""")
        self.assertIn(f"v{__version__}", index_html)

        # Zero native alert/confirm/prompt dialogs in app.js
        self.assertIsNone(re.search(r"\b(?:window\.)?(?:alert|confirm|prompt)\s*\(", app_js))

        # Verify all required Wave-2 data-testid hooks exist
        required_hooks = [
            "pm-executive-report",
            "btn-refresh-pm-report",
            "corpus-search-panel",
            "corpus-search-input",
            "btn-corpus-search",
            "corpus-search-results",
            "stage-review-panel",
            "editorial-status-badge",
            "input-stage-review-comment",
            "btn-approve-stage-",
            "btn-revise-stage-",
            "btn-open-fallback-hub",
            "btn-open-fallback-",
        ]
        for hook in required_hooks:
            self.assertIn(hook, app_js, f"Missing required data-testid hook in web/app.js: {hook}")


if __name__ == "__main__":
    unittest.main()
