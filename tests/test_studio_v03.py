"""Comprehensive unit and integration tests for Report Paper Studio v0.3.0."""

from __future__ import annotations

import concurrent.futures
import contextlib
import hashlib
import http.client
import io
import json
import os
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_REPO_ROOT = REPO_ROOT
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import report_paper
from report_paper import __version__
from report_paper.cli import main as cli_main
from report_paper.doctor import run_doctor
from report_paper.roles_registry import discover_manuscripts
from report_paper.server import StudioHTTPServer, create_server


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _build_v03_fixture(root: Path) -> None:
    """Create a complete self-contained fixture covering all v0.3 capabilities."""
    roles_spec = [
        ("intent-auditor", "意图审计师", "澄清需求并把关候选放行闸门。"),
        ("corpus-curator", "本体知识库搜集整理师", "内部个人语料优先检索与冲突标注。"),
        ("talk-lecture-architect", "演讲与讲座架构师", "将主题与证据转化为时间可控的讲座架构。"),
        ("story-evidence-curator", "故事与素材搜集大师", "围绕论点搜集并限定故事证明边界。"),
        ("text-master", "文本大师", "精修可朗读、有锚点句的讲座口语稿。"),
    ]
    manifest_stages = []
    for idx, (role_id, title, desc) in enumerate(roles_spec, start=1):
        _write_text(
            root / "roles" / role_id / "SKILL.md",
            f"---\nname: {role_id}\ndescription: {desc}\n---\n\n# {title}\n\n{desc}\n",
        )
        manifest_stages.append({"stage_id": f"stage-{idx}", "role_id": role_id, "stage_order": idx, "name": title})
    _write_text(
        root / "roles" / "manifest.json",
        json.dumps({"schema_version": 1, "stages": manifest_stages}, ensure_ascii=False, indent=2),
    )

    # Multiple manuscript variants to verify disambiguation badges
    base_lecture = """# 应用为王：AI 如何走进历史教学

## 0–30分钟｜开场与痛点
各位老师大家好，我们先从一个真实教学场景开始。

## 30–90分钟｜核心立场与案例实操
教师在场，学生在思，AI 在侧。

## 90–150分钟｜迁移任务与收束
回到历史学科育人原点。
"""
    _write_text(root / "outputs" / "ai-history-lecture" / "讲座成稿.md", base_lecture)
    _write_text(root / "outputs" / "ai-history-lecture" / "讲座成稿_重庆赛课优化版.md", base_lecture)
    _write_text(root / "outputs" / "ai-history-lecture" / "演示与现场任务.md", "# 演示与现场任务\n")
    _write_text(root / "outputs" / "ai-history-lecture" / "演示演练证据.md", "# 演示演练证据\n")
    _write_text(root / "outputs" / "ai-history-lecture" / "来源与成稿审计.md", "# 来源与成稿审计\n")
    _write_text(root / "outputs" / "ai-history-lecture" / "exports" / "marp-presenter-sample.md", "---\nmarp: true\n---\n# Marp\n")
    _write_text(root / "outputs" / "ai-history-lecture" / "variants" / "agy-20261122" / "讲座成稿.md", base_lecture)
    _write_text(root / "outputs" / "ai-history-lecture" / "variants" / "agy-20261122" / "讲座成稿_重庆赛课优化版.md", base_lecture)
    _write_text(
        root / "outputs" / "ai-history-lecture" / "variants" / "agy-20261122" / "演示与现场任务_重庆赛课配套版.md",
        "# 演示与现场任务（重庆赛课深化配套版）\n",
    )
    _write_text(root / "outputs" / "ai-history-lecture" / "variants" / "codex-7fbaaed" / "讲座成稿.md", base_lecture)

    fallback_dir = root / "outputs" / "ai-history-lecture" / "offline-fallback"
    _write_text(
        fallback_dir / "manifest.json",
        json.dumps(
            {
                "schema_version": 1,
                "decks": [
                    {"id": "lsflow", "file": "lsflow-fallback.html"},
                    {"id": "wps-addin", "file": "wps-addon-fallback.html"},
                    {"id": "doubao-window", "file": "doubao-window-fallback.html"},
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
    )
    _write_text(fallback_dir / "index.html", "<!doctype html><html><body>Fallback Hub</body></html>")
    _write_text(fallback_dir / "lsflow-fallback.html", "<!doctype html><html><body>lsflow</body></html>")
    _write_text(fallback_dir / "wps-addon-fallback.html", "<!doctype html><html><body>wps</body></html>")
    _write_text(fallback_dir / "doubao-window-fallback.html", "<!doctype html><html><body>doubao</body></html>")

    sources_manifest = {
        "schema_version": 1,
        "generated_at": "2026-12-22",
        "sources": [
            {
                "id": "nara-declaration-timeline",
                "title": "National Archives Declaration Timeline",
                "kind": "primary_web",
                "status": "verified_primary_web",
                "locator": {"type": "url", "url": "https://www.archives.gov/founding-docs/timeline"},
                "revision": {"retrieved_at": "2026-11-30"},
                "claims": ["1776年7月4日通过，8月2日大多数代表签署"],
                "boundary": "仅支持上述日期顺序。",
            },
            {
                "id": "lesson-plan-workflow-steps",
                "title": "lesson-plan-web 备课工作流步骤",
                "kind": "external_repository",
                "status": "needs_verification",
                "locator": {"type": "external_local_checkout", "repository_alias": "lesson-plan-web-2"},
                "revision": {"base_commit": "813093146e895024"},
                "claims": ["步骤定义从0到10共11步"],
                "boundary": "待干净 release 核验。",
            },
            {
                "id": "private-classroom-note",
                "title": "个人课堂观察记录",
                "kind": "private_note",
                "status": "needs_verification",
                "locator": {"type": "note", "collection": "Tana"},
                "claims": ["单节课学生提问反馈"],
                "boundary": "单一课堂观察，不可外推。",
            },
        ],
    }
    _write_text(root / "sources.yaml", json.dumps(sources_manifest, ensure_ascii=False, indent=2) + "\n")

    _write_text(root / "web" / "index.html", "<!doctype html><html><body><h1>Studio</h1></body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", "console.log('v0.3.0');")
    _write_text(root / "secret.txt", "SECRET_SHOULD_NEVER_BE_EXPOSED")


class LiveServerTestCase(unittest.TestCase):
    server: StudioHTTPServer
    thread: threading.Thread
    base_url: str

    def start_server(self, repo_root: Path) -> None:
        self.server = create_server("127.0.0.1", 0, repo_root)
        host, port = self.server.server_address[:2]
        self.base_url = f"http://{host}:{port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop_server(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def request_raw(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        url = f"{self.base_url}{path}"
        data = raw_body
        headers: dict[str, str] = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        req = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                return resp.status, dict(resp.headers.items()), resp.read()
        except HTTPError as err:
            return err.code, dict(err.headers.items()), err.read()

    def request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, dict[str, str], Any]:
        status, headers, raw = self.request_raw(method, path, payload=payload, raw_body=raw_body)
        text = raw.decode("utf-8") if raw else ""
        return status, headers, json.loads(text) if text else None


class TestV03EndpointsOnFixture(LiveServerTestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_v03_fixture(self.root)
        self.start_server(self.root)

    def tearDown(self) -> None:
        self.stop_server()
        self.tmpdir.cleanup()

    def test_version_and_cors_methods(self) -> None:
        self.assertEqual(__version__, report_paper.__version__)
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        st, headers, health = self.request_json("GET", "/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(health["version"], report_paper.__version__)
        methods = headers.get("Access-Control-Allow-Methods", "")
        for verb in ("GET", "POST", "PUT", "DELETE", "OPTIONS"):
            self.assertIn(verb, methods)

        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("OPTIONS", "/api/projects/some-id")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 204)
            allow = resp.getheader("Access-Control-Allow-Methods", "")
            self.assertIn("PUT", allow)
            self.assertIn("DELETE", allow)
        finally:
            conn.close()

    def test_manuscript_disambiguation_fields(self) -> None:
        st, _, data = self.request_json("GET", "/api/manuscripts")
        self.assertEqual(st, 200)
        by_path = {m["path"]: m for m in data["manuscripts"]}
        self.assertEqual(len(by_path), 10)

        expected_badges = {
            "outputs/ai-history-lecture/讲座成稿.md": ("讲座成稿.md", "标准版"),
            "outputs/ai-history-lecture/讲座成稿_重庆赛课优化版.md": ("讲座成稿_重庆赛课优化版.md", "重庆赛课版"),
            "outputs/ai-history-lecture/演示与现场任务.md": ("演示与现场任务.md", "演示与现场"),
            "outputs/ai-history-lecture/演示演练证据.md": ("演示演练证据.md", "演练证据"),
            "outputs/ai-history-lecture/来源与成稿审计.md": ("来源与成稿审计.md", "审计报告"),
            "outputs/ai-history-lecture/exports/marp-presenter-sample.md": ("marp-presenter-sample.md", "Marp 导出"),
            "outputs/ai-history-lecture/variants/agy-20261122/讲座成稿.md": ("讲座成稿.md", "AGY · 标准版"),
            "outputs/ai-history-lecture/variants/agy-20261122/讲座成稿_重庆赛课优化版.md": (
                "讲座成稿_重庆赛课优化版.md",
                "AGY · 重庆赛课版",
            ),
            "outputs/ai-history-lecture/variants/agy-20261122/演示与现场任务_重庆赛课配套版.md": (
                "演示与现场任务_重庆赛课配套版.md",
                "AGY · 重庆配套",
            ),
            "outputs/ai-history-lecture/variants/codex-7fbaaed/讲座成稿.md": ("讲座成稿.md", "Codex · 标准版"),
        }
        for path, (exp_file, exp_badge) in expected_badges.items():
            item = by_path[path]
            self.assertEqual(item["filename"], exp_file)
            self.assertEqual(item["display_badge"], exp_badge)

        # Detail endpoint also includes additive filename + display_badge
        target_id = by_path["outputs/ai-history-lecture/讲座成稿_重庆赛课优化版.md"]["id"]
        st_d, _, detail = self.request_json("GET", f"/api/manuscripts/{target_id}")
        self.assertEqual(st_d, 200)
        self.assertEqual(detail["filename"], "讲座成稿_重庆赛课优化版.md")
        self.assertEqual(detail["display_badge"], "重庆赛课版")

    def test_concurrent_bootstrap_burst_no_drops(self) -> None:
        self.assertGreaterEqual(StudioHTTPServer.request_queue_size, 64)
        self.assertTrue(StudioHTTPServer.allow_reuse_address)

        bootstrap_paths = [
            "/api/overview",
            "/api/roles",
            "/api/manuscripts",
            "/api/audit/budget",
            "/api/audit/sources",
            "/api/rehearsal",
            "/api/projects",
            "/api/audit/quality",
            "/api/rehearsal/logs",
        ] * 2
        self.assertEqual(len(bootstrap_paths), 18)

        barrier = threading.Barrier(len(bootstrap_paths))

        def _fetch_one(path: str) -> tuple[str, int]:
            barrier.wait(timeout=5)
            status, _, _ = self.request_raw("GET", path)
            return path, status

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(bootstrap_paths)) as pool:
            futures = [pool.submit(_fetch_one, path) for path in bootstrap_paths]
            results = [fut.result(timeout=15) for fut in futures]

        self.assertEqual(len(results), 18)
        failures = [(path, status) for path, status in results if status != 200]
        self.assertEqual(failures, [], f"Dropped or non-200 responses in concurrent burst: {failures}")

    def test_project_full_crud_and_export_lifecycle(self) -> None:
        # 1. Create
        st_c, _, created = self.request_json(
            "POST",
            "/api/projects/generate",
            payload={
                "title": "AI 赋能初中历史课堂工作坊",
                "audience": "区县历史教研员",
                "duration_minutes": 90,
                "tone": "沉稳务实、可朗读",
                "core_thesis": "以史料实证为底线，把 AI 嵌入课堂追问",
                "key_cases": ["lsflow.net", "WPS 加载项"],
            },
        )
        self.assertEqual(st_c, 201)
        proj = created["project"]
        pid = proj["slug"]

        # 2. GET single project
        st_g, _, got = self.request_json("GET", f"/api/projects/{pid}")
        self.assertEqual(st_g, 200)
        self.assertEqual(got["project"]["slug"], pid)
        self.assertEqual(got["project"]["inputs"]["title"], "AI 赋能初中历史课堂工作坊")

        # 3. PUT update metadata + opening_draft + blueprint_markdown
        custom_bp = """# AI 赋能历史课堂（修订版）

## 0–30分钟｜开场与痛点
各位历史老师大家好，这是修订后的试讲开场稿。

## 30–90分钟｜双案例实操与收束
围绕 lsflow 与 WPS 加载项完成可复现演练与迁移处方卡。
"""
        custom_opening = "各位教研同仁好，今天我们用 90 分钟拆解两个真实课堂小应用。"
        st_u, _, updated_resp = self.request_json(
            "PUT",
            f"/api/projects/{pid}",
            payload={
                "title": "AI 赋能历史课堂（修订版）",
                "audience": "市级历史骨干教师",
                "duration_minutes": 90,
                "tone": "克制清晰、有停顿感",
                "core_thesis": "先立史料判准，再让工具退居二线",
                "opening_draft": custom_opening,
                "blueprint_markdown": custom_bp,
            },
        )
        self.assertEqual(st_u, 200)
        self.assertEqual(updated_resp["status"], "updated")
        updated = updated_resp["project"]
        self.assertEqual(updated["inputs"]["title"], "AI 赋能历史课堂（修订版）")
        self.assertEqual(updated["inputs"]["audience"], "市级历史骨干教师")
        self.assertEqual(updated["stages"]["opening_draft"]["script"], custom_opening)
        expected_chars = sum(1 for ch in custom_bp if not ch.isspace())
        self.assertEqual(updated["word_count"], expected_chars)
        self.assertEqual(updated["estimated_minutes"], round(expected_chars / 220.0, 2))
        self.assertTrue(updated["updated_at"])

        # Verify disk persistence on both JSON and blueprint.md
        disk_bp = (self.root / "projects" / pid / "blueprint.md").read_text(encoding="utf-8")
        self.assertEqual(disk_bp, custom_bp)
        disk_json = json.loads((self.root / "projects" / f"{pid}.json").read_text(encoding="utf-8"))
        self.assertEqual(disk_json["inputs"]["title"], "AI 赋能历史课堂（修订版）")
        self.assertEqual(disk_json["word_count"], expected_chars)

        # 4. Export Markdown
        st_md, hdr_md, raw_md = self.request_raw("GET", f"/api/projects/{pid}/export?format=markdown")
        self.assertEqual(st_md, 200)
        self.assertIn("text/markdown", hdr_md.get("Content-Type", ""))
        self.assertEqual(
            hdr_md.get("Content-Disposition"),
            f'attachment; filename="{pid}-markdown.md"',
        )
        self.assertEqual(raw_md.decode("utf-8"), custom_bp)

        # 5. Export Marp
        st_mp, hdr_mp, raw_mp = self.request_raw("GET", f"/api/projects/{pid}/export?format=marp")
        self.assertEqual(st_mp, 200)
        self.assertIn("text/markdown", hdr_mp.get("Content-Type", ""))
        self.assertEqual(
            hdr_mp.get("Content-Disposition"),
            f'attachment; filename="{pid}-marp.md"',
        )
        marp_text = raw_mp.decode("utf-8")
        self.assertIn("marp: true", marp_text)
        self.assertIn("paginate: true", marp_text)
        self.assertIn("\n---\n", marp_text)
        self.assertIn("<!--", marp_text)
        self.assertIn("-->", marp_text)
        self.assertIn("AI 赋能历史课堂（修订版）", marp_text)
        self.assertIn(custom_opening, marp_text)

        # Invalid export format -> 400
        st_bad_fmt, _, _ = self.request_json("GET", f"/api/projects/{pid}/export?format=pdf")
        self.assertEqual(st_bad_fmt, 400)

        # 6. DELETE project
        st_del, _, del_resp = self.request_json("DELETE", f"/api/projects/{pid}")
        self.assertEqual(st_del, 200)
        self.assertEqual(del_resp, {"status": "deleted", "id": pid})
        self.assertFalse((self.root / "projects" / f"{pid}.json").exists())
        self.assertFalse((self.root / "projects" / pid).exists())

        # Subsequent GET / PUT / DELETE / export -> 404
        self.assertEqual(self.request_json("GET", f"/api/projects/{pid}")[0], 404)
        self.assertEqual(self.request_json("PUT", f"/api/projects/{pid}", payload={"title": "X"})[0], 404)
        self.assertEqual(self.request_json("DELETE", f"/api/projects/{pid}")[0], 404)
        self.assertEqual(self.request_json("GET", f"/api/projects/{pid}/export?format=marp")[0], 404)

    def test_project_crud_security_and_validation(self) -> None:
        # Encoded traversal attempts -> 400
        for method, path in [
            ("GET", "/api/projects/..%2F..%2Fsecret"),
            ("PUT", "/api/projects/..%2F..%2Fsecret"),
            ("DELETE", "/api/projects/..%2F..%2Fsecret"),
            ("GET", "/api/projects/..%2F..%2Fsecret/export?format=markdown"),
        ]:
            payload = {"title": "Hack"} if method == "PUT" else None
            st, _, body = self.request_json(method, path, payload=payload)
            self.assertEqual(st, 400, f"Expected 400 for {method} {path}")
            self.assertIn("error", body)

        # Raw traversal over HTTPConnection
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("GET", "/api/projects/../../secret.txt")
            resp = conn.getresponse()
            raw = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 400)
            self.assertNotIn("SECRET_SHOULD_NEVER_BE_EXPOSED", raw)
        finally:
            conn.close()

        # Validation on PUT
        _, _, created = self.request_json(
            "POST", "/api/projects/generate", payload={"title": "Validation Target", "duration_minutes": 60}
        )
        pid = created["project"]["slug"]
        self.assertEqual(self.request_json("PUT", f"/api/projects/{pid}", payload={"title": "   "})[0], 400)
        self.assertEqual(self.request_json("PUT", f"/api/projects/{pid}", payload={"duration_minutes": 5})[0], 400)
        self.assertEqual(self.request_json("PUT", f"/api/projects/{pid}", raw_body=b"{bad")[0], 400)

    def test_live_speaking_time_estimator(self) -> None:
        # ON_TARGET: 90 min * 220 wpm = 19800 chars -> exact 90.0
        st1, _, r1 = self.request_json(
            "POST",
            "/api/tools/estimate-time",
            payload={"text": "史" * 19800, "target_minutes": 90, "wpm": 220},
        )
        self.assertEqual(st1, 200)
        self.assertEqual(r1["char_count"], 19800)
        self.assertEqual(r1["wpm"], 220)
        self.assertEqual(r1["estimated_minutes"], 90.0)
        self.assertEqual(r1["target_minutes"], 90.0)
        self.assertEqual(r1["delta_minutes"], 0.0)
        self.assertEqual(r1["pace_status"], "ON_TARGET")

        # UNDER + stage cue stripping: "[停顿 2秒]" should not be counted
        st2, _, r2 = self.request_json(
            "POST",
            "/api/tools/estimate-time",
            payload={"text": "[停顿 2秒] " + ("讲" * 2200), "target_minutes": 90, "wpm": 220},
        )
        self.assertEqual(st2, 200)
        self.assertEqual(r2["char_count"], 2200)
        self.assertEqual(r2["estimated_minutes"], 10.0)
        self.assertEqual(r2["delta_minutes"], -80.0)
        self.assertEqual(r2["pace_status"], "UNDER")

        # OVER
        st3, _, r3 = self.request_json(
            "POST",
            "/api/tools/estimate-time",
            payload={"text": "课" * 15000, "target_minutes": 30, "wpm": 200},
        )
        self.assertEqual(st3, 200)
        self.assertEqual(r3["estimated_minutes"], 75.0)
        self.assertEqual(r3["delta_minutes"], 45.0)
        self.assertEqual(r3["pace_status"], "OVER")

        # Within ±5 min tolerance on short lecture (20 min target, 16 min est -> delta -4 -> ON_TARGET)
        st4, _, r4 = self.request_json(
            "POST",
            "/api/tools/estimate-time",
            payload={"text": "字" * (16 * 220), "target_minutes": 20, "wpm": 220},
        )
        self.assertEqual(st4, 200)
        self.assertEqual(r4["pace_status"], "ON_TARGET")

        # Validation errors -> 400
        self.assertEqual(self.request_json("POST", "/api/tools/estimate-time", payload={"text": "hi", "wpm": 0})[0], 400)
        self.assertEqual(self.request_json("POST", "/api/tools/estimate-time", payload={"text": "hi", "target_minutes": -5})[0], 400)
        self.assertEqual(self.request_json("POST", "/api/tools/estimate-time", payload={"text": 12345})[0], 400)

    def test_persistent_rehearsal_logs_and_project_isolation(self) -> None:
        # Empty initial state
        st0, _, empty = self.request_json("GET", "/api/rehearsal/logs")
        self.assertEqual(st0, 200)
        self.assertEqual(empty, {"logs": [], "total_logs": 0})

        # Append first log (default operator = 周老师)
        st1, _, res1 = self.request_json(
            "POST",
            "/api/rehearsal/logs",
            payload={
                "case_id": "lsflow",
                "environment": "macOS 15 + Chrome 131 + 校内 Wi-Fi",
                "result": "PASS",
                "fallback_verified": True,
                "notes": "11步确认闸门全部顺畅通过，断网切离线图耗时 6 秒。",
            },
        )
        self.assertEqual(st1, 201)
        self.assertEqual(res1["status"], "logged")
        self.assertEqual(res1["total_logs"], 1)
        self.assertEqual(res1["entry"]["operator"], "周老师")
        self.assertEqual(res1["entry"]["case_name"], "lsflow.net")
        self.assertTrue(res1["entry"]["id"].startswith("reh-"))
        self.assertTrue(res1["entry"]["timestamp"].endswith("Z"))

        # Append second log
        st2, _, res2 = self.request_json(
            "POST",
            "/api/rehearsal/logs",
            payload={
                "case_id": "wps-addin",
                "case_name": "WPS 网页课件加载项",
                "operator": "教研助理",
                "environment": "WPS 2026 + macOS",
                "result": "FALLBACK_TESTED",
                "fallback_verified": True,
                "notes": "模拟加载项超时，一键切回静态矢量史料图成功。",
            },
        )
        self.assertEqual(st2, 201)
        self.assertEqual(res2["total_logs"], 2)

        # GET returns newest first
        st_list, _, listed = self.request_json("GET", "/api/rehearsal/logs")
        self.assertEqual(st_list, 200)
        self.assertEqual(listed["total_logs"], 2)
        self.assertEqual(listed["logs"][0]["case_id"], "wps-addin")
        self.assertEqual(listed["logs"][1]["case_id"], "lsflow")

        # Verify persisted file exists and is NOT exposed as a project
        self.assertTrue((self.root / "projects" / "rehearsal_logs.json").is_file())
        _, _, projects_resp = self.request_json("GET", "/api/projects")
        self.assertEqual(projects_resp["projects"], [])
        _, _, overview = self.request_json("GET", "/api/overview")
        self.assertEqual(overview["summary"]["projects_count"], 0)
        self.assertEqual(self.request_json("GET", "/api/projects/rehearsal_logs")[0], 404)
        self.assertEqual(self.request_json("DELETE", "/api/projects/rehearsal_logs")[0], 404)

        # Validation errors -> 400
        self.assertEqual(self.request_json("POST", "/api/rehearsal/logs", payload={"result": "PASS"})[0], 400)
        self.assertEqual(
            self.request_json("POST", "/api/rehearsal/logs", payload={"case_id": "lsflow", "result": "MAYBE"})[0],
            400,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/rehearsal/logs",
                payload={"case_id": "lsflow", "result": "PASS", "fallback_verified": "yes"},
            )[0],
            400,
        )

    def test_non_destructive_source_verification_overlay(self) -> None:
        sources_file = self.root / "sources.yaml"
        before_sha = hashlib.sha256(sources_file.read_bytes()).hexdigest()

        # Empty initial overlay
        st0, _, notes0 = self.request_json("GET", "/api/audit/sources/notes")
        self.assertEqual(st0, 200)
        self.assertEqual(notes0, {"notes": {}})

        _, _, src_before = self.request_json("GET", "/api/audit/sources")
        self.assertEqual(src_before["overlay_verified_count"], 0)
        self.assertEqual(src_before["verified"], 1)
        self.assertEqual(src_before["pending"], 2)

        # Save verified overlay for a pending source
        st1, _, saved1 = self.request_json(
            "POST",
            "/api/audit/sources/note",
            payload={
                "source_id": "lesson-plan-workflow-steps",
                "status": "verified",
                "locator": "lesson-plan-web-2 tag v0.2.0 worker/lib/steps.ts:12-24",
                "note": "已在干净 release tag v0.2.0 复核 11 步定义无误。",
            },
        )
        self.assertEqual(st1, 200)
        self.assertEqual(saved1["status"], "saved")
        self.assertEqual(saved1["source_id"], "lesson-plan-workflow-steps")
        self.assertEqual(saved1["record"]["reviewer"], "周老师")

        # Save restricted overlay for private note
        st2, _, saved2 = self.request_json(
            "POST",
            "/api/audit/sources/note",
            payload={
                "source_id": "private-classroom-note",
                "status": "restricted",
                "locator": "Tana 内部笔记（脱敏）",
                "note": "仅作现场口头教学反思，不公开学生姓名。",
                "reviewer": "史学教研审校组",
            },
        )
        self.assertEqual(st2, 200)
        self.assertEqual(saved2["record"]["reviewer"], "史学教研审校组")

        # GET /api/audit/sources/notes returns both
        _, _, notes_after = self.request_json("GET", "/api/audit/sources/notes")
        self.assertEqual(set(notes_after["notes"].keys()), {"lesson-plan-workflow-steps", "private-classroom-note"})

        # GET /api/audit/sources merges overlays and counts overlay_verified_count without mutating sources.yaml
        st_s, _, src_after = self.request_json("GET", "/api/audit/sources")
        self.assertEqual(st_s, 200)
        self.assertEqual(src_after["overlay_verified_count"], 1)
        self.assertEqual(src_after["verified"], 1)  # raw sources.yaml truth preserved
        self.assertEqual(src_after["pending"], 2)

        by_id = {s["source_id"]: s for s in src_after["sources"]}
        merged_lp = by_id["lesson-plan-workflow-steps"]
        self.assertEqual(merged_lp["overlay_status"], "verified")
        self.assertEqual(merged_lp["overlay_locator"], "lesson-plan-web-2 tag v0.2.0 worker/lib/steps.ts:12-24")
        self.assertIn("v0.2.0", merged_lp["verification_note"])
        self.assertEqual(merged_lp["verification_reviewer"], "周老师")
        self.assertTrue(merged_lp["verification_updated_at"].endswith("Z"))

        merged_priv = by_id["private-classroom-note"]
        self.assertEqual(merged_priv["overlay_status"], "restricted")
        self.assertEqual(merged_priv["verification_reviewer"], "史学教研审校组")

        # Raw sources.yaml MUST remain byte-for-byte identical
        after_sha = hashlib.sha256(sources_file.read_bytes()).hexdigest()
        self.assertEqual(before_sha, after_sha)

        # Must NOT pollute /api/projects
        _, _, projects_resp = self.request_json("GET", "/api/projects")
        self.assertEqual(projects_resp["projects"], [])
        self.assertEqual(self.request_json("GET", "/api/projects/source_verifications")[0], 404)

        # Validation errors -> 400
        self.assertEqual(self.request_json("POST", "/api/audit/sources/note", payload={"status": "verified"})[0], 400)
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/audit/sources/note",
                payload={"source_id": "x", "status": "approved_magic"},
            )[0],
            400,
        )


class TestDoctorCLIAndLauncherV03(unittest.TestCase):
    def test_doctor_pass_warn_and_fail_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_v03_fixture(root)

            # 1. Healthy fixture -> PASS (exit 0)
            env = dict(os.environ)
            env["PYTHONPATH"] = str(SRC_DIR)
            proc = subprocess.run(
                [sys.executable, "-m", "report_paper", "doctor", "--json", "--repo-root", str(root), "--port", "8769"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["version"], report_paper.__version__)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["summary"]["total"], 8)
            self.assertEqual(report["summary"]["failed"], 0)
            self.assertEqual(len(report["checks"]), 8)
            self.assertIn("offline_fallback_bundle", {c["id"] for c in report["checks"]})
            # Ensure no probe file left behind
            leftovers = list((root / "projects").glob(".doctor_write_probe*"))
            self.assertEqual(leftovers, [])

            # 2. Busy port -> WARN (still exit 0!)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as holder:
                holder.bind(("127.0.0.1", 0))
                holder.listen(1)
                busy_port = holder.getsockname()[1]
                warn_report = run_doctor(root, port=busy_port)
                self.assertEqual(warn_report["status"], "WARN")
                sock_check = next(c for c in warn_report["checks"] if c["id"] == "local_socket_bind")
                self.assertEqual(sock_check["status"], "WARN")
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc_warn = cli_main(["doctor", "--json", "--repo-root", str(root), "--port", str(busy_port)])
                self.assertEqual(rc_warn, 0)
                self.assertEqual(json.loads(buf.getvalue())["status"], "WARN")

            # 3. Broken fixture (missing web assets & sources.yaml) -> FAIL (exit non-zero)
            broken = Path(tmp) / "broken"
            broken.mkdir()
            proc_fail = subprocess.run(
                [sys.executable, "-m", "report_paper", "doctor", "--json", "--repo-root", str(broken)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_fail.returncode, 0)
            fail_report = json.loads(proc_fail.stdout)
            self.assertEqual(fail_report["status"], "FAIL")
            self.assertGreater(fail_report["summary"]["failed"], 0)

    def test_real_repo_doctor_and_start_script(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC_DIR)
        proc = subprocess.run(
            [sys.executable, "-m", "report_paper", "doctor", "--json", "--repo-root", str(REPO_ROOT)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["version"], report_paper.__version__)
        self.assertIn(report["status"], ("PASS", "WARN"))
        self.assertEqual(report["summary"]["total"], 8)
        self.assertIn("offline_fallback_bundle", {c["id"] for c in report["checks"]})

        script = REPO_ROOT / "scripts" / "start_studio.sh"
        self.assertTrue(script.is_file())
        mode = script.stat().st_mode
        self.assertTrue(bool(mode & stat.S_IXUSR), "scripts/start_studio.sh must be executable")
        syntax = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

    def test_all_real_manuscripts_have_unique_display_labels(self) -> None:
        manuscripts = discover_manuscripts(REAL_REPO_ROOT)
        self.assertGreaterEqual(len(manuscripts), 14)

        for item in manuscripts:
            self.assertTrue(
                isinstance(item.get("display_badge"), str) and item["display_badge"].strip(),
                f"Manuscript missing non-empty display_badge: {item.get('path')}",
            )

        by_path = {m["path"]: m for m in manuscripts}
        self.assertEqual(
            by_path["outputs/ai-history-lecture/variants/agy-20261122/讲座成稿_重庆赛课优化版.md"]["display_badge"],
            "AGY · 重庆赛课版",
        )
        self.assertEqual(
            by_path["outputs/ai-history-lecture/variants/agy-20261122/演示与现场任务_重庆赛课配套版.md"]["display_badge"],
            "AGY · 重庆配套",
        )
        self.assertEqual(
            by_path["outputs/ai-history-lecture/variants/agy-20261122/讲座成稿.md"]["display_badge"],
            "AGY · 标准版",
        )

        label_pairs = [(m["title"], m["display_badge"]) for m in manuscripts]
        self.assertEqual(
            len(set(label_pairs)),
            len(manuscripts),
            f"Duplicate (title, display_badge) pairs found: {label_pairs}",
        )


if __name__ == "__main__":
    unittest.main()
