"""Comprehensive unit and integration tests for Report Paper Studio backend."""

from __future__ import annotations

import http.client
import json
import os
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
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from report_paper import __version__
from report_paper.audit_engine import audit_budget_markdown, audit_sources
from report_paper.cli import main as cli_main
from report_paper.pipeline import generate_project
from report_paper.server import StudioHTTPServer, create_server


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _build_full_fixture(root: Path) -> None:
    """Populate a realistic self-contained repository fixture."""
    # Roles (5 canonical + 1 extra)
    roles_spec = [
        ("intent-auditor", "意图审计师", "澄清需求并把关候选放行闸门。"),
        ("corpus-curator", "本体知识库搜集整理师", "内部个人语料优先检索与冲突标注。"),
        ("talk-lecture-architect", "演讲与讲座架构师", "将主题与证据转化为时间可控的讲座架构。"),
        ("story-evidence-curator", "故事与素材搜集大师", "围绕论点搜集并限定故事证明边界。"),
        ("text-master", "文本大师", "精修可朗读、有锚点句的讲座口语稿。"),
        ("visual-slide-director", "视觉演示导演", "辅助课堂视觉呈现。"),
    ]
    for role_id, title, desc in roles_spec:
        _write_text(
            root / "roles" / role_id / "SKILL.md",
            f"---\nname: {role_id}\ndescription: {desc}\n---\n\n# {title}\n\n{desc}\n",
        )
        _write_text(root / "roles" / role_id / "templates" / "default.md", f"# {title}模板\n")
        _write_text(root / "roles" / role_id / "checklists.md", f"# {title}检查清单\n")
        _write_text(root / "roles" / role_id / "examples" / "sample.md", f"# {title}示例\n")

    # Manuscripts under outputs/ai-history-lecture/
    _write_text(
        root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        """# 应用为王：AI 如何走进历史教学

## 0–10分钟｜开场：从一件真实的教学难题开始

各位历史老师大家好，我们先从一个具体的备课难题谈起。[停顿 2秒]

## 10–40分钟｜认知磨合与四个追问

技术培训之后，真正决定成败的是日常教研中的判断力。

## 40–65分钟｜核心立场：以人为本，应用为王，育人为先

教师在场，学生在思，AI 在侧。

## 65–70分钟｜中场休息

[休息 5分钟]

## 70–95分钟｜案例一：lsflow.net，把备课判断放进流程

演示 11 步状态机确认闸门。

## 95–115分钟｜案例二：WPS 网页课件加载项，让呈现少一点摩擦

演示本地互动史料页无缝内嵌。

## 115–135分钟｜案例三：豆包独立对话助手原型，如何让回答进入讨论

先独立思考，再对 AI 回答挑刺。

## 135–145分钟｜迁移任务：把自己的问题变成一次小应用

现场填写微应用处方卡。

## 145–150分钟｜问答与收束

回到历史学科育人原点。
""",
    )
    _write_text(
        root / "outputs" / "ai-history-lecture" / "来源与成稿审计.md",
        """# 来源与成稿审计

- 来源记录 ID：`nara-declaration-timeline`
- 来源记录 ID：`lesson-plan-workflow-steps`
""",
    )
    _write_text(
        root / "outputs" / "ai-history-lecture" / "演示演练证据.md",
        """# 三类现场演示的版本与演练证据

## 1. 当前可定位的代码快照

| 案例 | 本地代码库 | HEAD | 声明版本 | 工作区状态 | 当前能支持的结论 |
|---|---|---|---|---|---|
| `lsflow.net` 备课流程 | `lesson-plan-web-2` | `813093146e895024b499f64500be3a1ca5e2fd9c` | `0.1.0` | clean | 定义 0-10 步骤 |
| WPS 互动网页加载项 | `wps` | `b3a266e82fbcc69c72703f2b0ef0d8a405a097c2` | `0.1.8` | 有未提交修改 | 本地工作区有修改 |
| 豆包放映窗口原型 | `m1-mac-native` | `1d7bf05bbce2d84aa664741e9cf5e7d04509e53d` | `1.0.22-native-preview` | 有未提交修改 | 需屏幕录制权限 |

## 2. 逐案例演练记录

| 案例 | 现场前置条件 | 应观察到的结果 | 本次结果 | 证据位置 |
|---|---|---|---|---|
| `lsflow.net` | 指定演示账号；可访问环境；缓存就绪 | 未确认不可推进；断网切离线材料 | **未运行**。只定位到本地步骤定义 | 待补：录屏与日志 |
| WPS 网页课件加载项 | 记录 WPS 版本；本地测试课件；加载项注册状态 | 翻页先推进网页内部状态；故障时切静态备用材料 | **未运行**。未实测 | 待补：脱敏录屏 |
| 豆包放映窗口 | 屏幕录制权限；辅助功能授权；加载项连接状态 | 放映时定位预期区域；异常显示可诊断状态 | **未运行**。未真机验证 | 待补：权限截图与录屏 |
""",
    )
    _write_text(
        root / "outputs" / "ai-history-lecture" / "演示与现场任务.md",
        """# 演示、史料包与现场任务全案

## 二、 三大案例现场演示逐分钟执行脚本

### 案例一：lsflow.net 备课工作流平台（70–95分钟）
- **70–75 分钟｜展示单轮生成痛点**：投屏对比套路化教案。
- **75–90 分钟｜演示 11 步状态机确认闸门**：教师点击确认后推进。
- **90–95 分钟｜突发故障与降级预案**：备用方案：断网时立即切离线架构图与录屏。

### 案例二：WPS 网页课件互动加载项（95–115分钟）
- **95–100 分钟｜窗口切换痛点对比**：模拟 Alt+Tab 割裂感。
- **100–110 分钟｜插入本地互动史料网页并全屏放映**：演示焦点接管。
- **110–115 分钟｜故障降级演练**：备用方案：切换静态高分辨率史料图页。

### 案例三：豆包独立对话助手原型（115–135分钟）
- **115–125 分钟｜唤起独立浮窗并固定对读版面**：左史料右对话。
- **125–132 分钟｜三步教学法实操**：学生先思再挑刺。
- **132–135 分钟｜故障降级演练**：备用方案：使用预置文本卡片展示 AI 常见误判。
""",
    )

    # JSON-compatible YAML sources.yaml (exact real repo format)
    sources_manifest = {
        "schema_version": 1,
        "generated_at": "2026-11-30",
        "sources": [
            {
                "id": "nara-declaration-timeline",
                "title": "National Archives Declaration Timeline",
                "kind": "primary_web",
                "status": "verified_primary_web",
                "verification_scope": "public_web",
                "locator": {"type": "url", "url": "https://www.archives.gov/founding-docs/timeline"},
                "revision": {"commit": None, "retrieved_at": "2026-11-30", "working_tree": None},
                "claims": ["1776年7月4日通过，8月2日大多数代表签署"],
                "boundary": "仅支持上述日期顺序，不支持未提供出处的其他引语。",
                "used_in": ["outputs/ai-history-lecture/讲座成稿.md"],
            },
            {
                "id": "lesson-plan-workflow-steps",
                "title": "lesson-plan-web 备课工作流步骤",
                "kind": "external_repository",
                "status": "needs_verification",
                "verification_scope": "local_checkout_only_unverified",
                "locator": {
                    "type": "external_local_checkout",
                    "repository_alias": "lesson-plan-web-2",
                    "paths": [{"path": "worker/lib/steps.ts", "lines": "12-24"}],
                },
                "revision": {
                    "base_commit": "813093146e895024b499f64500be3a1ca5e2fd9c",
                    "retrieved_at": "2026-11-30",
                    "working_tree": "dirty_untracked",
                },
                "claims": ["步骤定义从0到10共11步"],
                "boundary": "工作树含未跟踪文件，尚未在干净 release 上核验。",
                "used_in": ["outputs/ai-history-lecture/讲座成稿.md"],
            },
        ],
    }
    _write_text(root / "sources.yaml", json.dumps(sources_manifest, ensure_ascii=False, indent=2))

    # Static web assets
    _write_text(root / "web" / "index.html", "<!doctype html><html><body><h1>Studio UI</h1></body></html>")
    _write_text(root / "web" / "styles.css", "body { margin: 0; }")
    _write_text(root / "web" / "app.js", "console.log('Report Paper Studio');")
    # Secret file outside web/ for path traversal test
    _write_text(root / "secret.txt", "TOP_SECRET_MUST_NOT_LEAK")


class LiveServerMixin:
    """Helper to start/stop StudioHTTPServer on an ephemeral port (port=0)."""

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

    def request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
        raw_body: bytes | None = None,
    ) -> tuple[int, dict[str, str], Any]:
        url = f"{self.base_url}{path}"
        data = raw_body
        headers: dict[str, str] = {}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        req = Request(url, data=data, headers=headers, method=method)
        try:
            with urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, dict(resp.headers.items()), json.loads(body) if body else None
        except HTTPError as err:
            body = err.read().decode("utf-8")
            parsed = json.loads(body) if body else None
            return err.code, dict(err.headers.items()), parsed


class TestStudioAPIFullFixture(LiveServerMixin, unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_full_fixture(self.root)
        self.start_server(self.root)

    def tearDown(self) -> None:
        self.stop_server()
        self.tmpdir.cleanup()

    def test_health_and_cors(self) -> None:
        status, headers, data = self.request_json("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), "*")
        self.assertIn("application/json", headers.get("Content-Type", ""))
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["version"], __version__)
        self.assertEqual(Path(data["repo_root"]).resolve(), self.root.resolve())
        self.assertIsInstance(data["commit_sha"], str)

        # OPTIONS preflight
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("OPTIONS", "/api/projects/generate")
            resp = conn.getresponse()
            self.assertEqual(resp.status, 204)
            self.assertEqual(resp.getheader("Access-Control-Allow-Origin"), "*")
        finally:
            conn.close()

    def test_overview_contract(self) -> None:
        status, _, data = self.request_json("GET", "/api/overview")
        self.assertEqual(status, 200)
        self.assertEqual(data["project_name"], "讲座报告书写助手 · Report Paper Studio")
        summary = data["summary"]
        self.assertEqual(summary["roles_count"], 6)
        self.assertEqual(summary["manuscripts_count"], 4)
        self.assertEqual(summary["sources_total"], 2)
        self.assertEqual(summary["sources_verified"], 1)
        self.assertEqual(summary["sources_pending"], 1)
        self.assertEqual(summary["budget_status"], "PASS")
        self.assertEqual(summary["rehearsal_cases"], 3)
        self.assertEqual(summary["projects_count"], 0)

        issue_ids = [item["id"] for item in data["issues_progress"]]
        self.assertEqual(issue_ids, [1, 7, 9, 11])
        stage_ids = [s["id"] for s in data["pipeline_stages"]]
        self.assertEqual(stage_ids, ["intent", "corpus", "blueprint", "evidence", "text", "audit"])

    def test_roles_discovery_and_ordering(self) -> None:
        status, _, data = self.request_json("GET", "/api/roles")
        self.assertEqual(status, 200)
        roles = data["roles"]
        self.assertEqual(len(roles), 6)
        self.assertEqual(
            [r["id"] for r in roles[:5]],
            [
                "intent-auditor",
                "corpus-curator",
                "talk-lecture-architect",
                "story-evidence-curator",
                "text-master",
            ],
        )
        self.assertEqual([r["stage_order"] for r in roles], [1, 2, 3, 4, 5, 6])
        first = roles[0]
        self.assertEqual(first["skill_path"], "roles/intent-auditor/SKILL.md")
        self.assertTrue(first["templates"])
        self.assertTrue(first["checklists"])
        self.assertTrue(first["examples"])
        self.assertIn("意图审计师", first["skill_markdown"])

    def test_manuscripts_list_detail_and_404(self) -> None:
        status, _, data = self.request_json("GET", "/api/manuscripts")
        self.assertEqual(status, 200)
        manuscripts = data["manuscripts"]
        self.assertEqual(len(manuscripts), 4)
        categories = {m["category"] for m in manuscripts}
        self.assertEqual(categories, {"manuscript", "demo", "audit"})

        first_id = manuscripts[0]["id"]
        d_status, _, detail = self.request_json("GET", f"/api/manuscripts/{first_id}")
        self.assertEqual(d_status, 200)
        self.assertEqual(detail["id"], first_id)
        self.assertGreater(detail["word_count"], 0)
        self.assertTrue(detail["headings"])
        self.assertIn("content", detail)

        nf_status, _, nf_body = self.request_json("GET", "/api/manuscripts/does-not-exist")
        self.assertEqual(nf_status, 404)
        self.assertIn("error", nf_body)

    def test_audit_budget_sources_rehearsal_and_run(self) -> None:
        b_status, _, budget = self.request_json("GET", "/api/audit/budget")
        self.assertEqual(b_status, 200)
        self.assertEqual(budget["status"], "PASS")
        self.assertEqual(budget["target_minutes"], 150)
        self.assertEqual(budget["computed_minutes"], 150.0)
        self.assertEqual(len(budget["sections"]), 9)
        self.assertAlmostEqual(sum(s["minutes"] for s in budget["sections"]), 150.0)

        s_status, _, sources = self.request_json("GET", "/api/audit/sources")
        self.assertEqual(s_status, 200)
        self.assertEqual(sources["total"], 2)
        self.assertEqual(sources["verified"], 1)
        self.assertEqual(sources["pending"], 1)
        self.assertEqual(sources["errors"], 0)
        for src in sources["sources"]:
            for key in ("source_id", "type", "status", "claim", "location", "version", "can_prove", "cannot_prove"):
                self.assertIn(key, src)

        r_status, _, rehearsal = self.request_json("GET", "/api/rehearsal")
        self.assertEqual(r_status, 200)
        cases = rehearsal["cases"]
        self.assertEqual(len(cases), 3)
        self.assertEqual([c["name"] for c in cases], ["lsflow.net", "WPS 网页课件加载项", "豆包放映窗口"])
        for case in cases:
            self.assertTrue(case["prerequisites"])
            self.assertTrue(case["steps"])
            self.assertTrue(case["fallback_plan"])
            self.assertTrue(case["evidence_status"])
        self.assertIn("三类现场演示", rehearsal["raw_markdown"])

        run_status, _, run_data = self.request_json("POST", "/api/audit/run", payload={})
        self.assertEqual(run_status, 200)
        self.assertEqual(run_data["rehearsal_count"], 3)
        self.assertIn(run_data["overall"], ("PASS", "WARN", "FAIL"))
        self.assertEqual(run_data["overall"], "WARN")  # pending source & unverified rehearsal

    def test_project_generation_budget_summation_and_listing(self) -> None:
        for duration, cases in [
            (30, ["单案例实操"]),
            (60, ["lsflow.net", "WPS 加载项"]),
            (90, ["lsflow.net", "WPS 加载项", "豆包放映窗口"]),
            (120, ["案例A", "案例B", "案例C"]),
            (150, ["案例一", "案例二", "案例三", "案例四"]),
            (180, []),
        ]:
            status, _, resp = self.request_json(
                "POST",
                "/api/projects/generate",
                payload={
                    "title": f"历史课堂微应用 {duration} 分钟工作坊",
                    "audience": "中学历史教研组",
                    "duration_minutes": duration,
                    "tone": "沉稳务实、可朗读",
                    "core_thesis": "以学科真实问题驱动小应用落地",
                    "key_cases": cases,
                },
            )
            self.assertEqual(status, 201)
            self.assertEqual(resp["status"], "created")
            project = resp["project"]
            sections = project["stages"]["blueprint"]["sections"]
            self.assertEqual(sum(s["minutes"] for s in sections), duration)
            self.assertEqual(sections[0]["start_minute"], 0)
            self.assertEqual(sections[-1]["end_minute"], duration)
            self.assertEqual(project["stages"]["quality_gate"]["budget_status"], "PASS")
            self.assertEqual(project["stages"]["quality_gate"]["computed_minutes"], float(duration))

            json_file = self.root / project["artifacts"]["json_path"]
            md_file = self.root / project["artifacts"]["blueprint_path"]
            self.assertTrue(json_file.is_file())
            self.assertTrue(md_file.is_file())

        list_status, _, listed = self.request_json("GET", "/api/projects")
        self.assertEqual(list_status, 200)
        self.assertEqual(len(listed["projects"]), 6)

    def test_security_path_traversal_and_validation_errors(self) -> None:
        # 1. Encoded traversal in manuscript ID
        st1, _, err1 = self.request_json("GET", "/api/manuscripts/..%2F..%2Fsecret.txt")
        self.assertEqual(st1, 400)
        self.assertIn("error", err1)

        # 2. Raw traversal in manuscript ID (use raw HTTPConnection so client doesn't normalize ..)
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            conn.request("GET", "/api/manuscripts/../../secret.txt")
            resp = conn.getresponse()
            body = resp.read().decode("utf-8")
            self.assertIn(resp.status, (400, 403, 404))
            self.assertNotIn("TOP_SECRET", body)

            # 3. Raw static traversal
            conn.request("GET", "/../secret.txt")
            resp2 = conn.getresponse()
            body2 = resp2.read().decode("utf-8")
            self.assertIn(resp2.status, (400, 403, 404))
            self.assertNotIn("TOP_SECRET", body2)

            conn.request("GET", "/%2e%2e/secret.txt")
            resp3 = conn.getresponse()
            body3 = resp3.read().decode("utf-8")
            self.assertIn(resp3.status, (400, 403, 404))
            self.assertNotIn("TOP_SECRET", body3)
        finally:
            conn.close()

        # 4. Malicious title in generate stays safely inside projects/
        st_mal, _, data_mal = self.request_json(
            "POST",
            "/api/projects/generate",
            payload={"title": "../../etc/passwd", "duration_minutes": 45},
        )
        self.assertEqual(st_mal, 201)
        slug = data_mal["project"]["slug"]
        self.assertNotIn("..", slug)
        self.assertNotIn("/", slug)
        bp_path = (self.root / data_mal["project"]["artifacts"]["blueprint_path"]).resolve()
        self.assertTrue(bp_path.is_relative_to((self.root / "projects").resolve()))

        # 5. Unknown API route -> 404 JSON
        st404, _, err404 = self.request_json("GET", "/api/nonexistent-endpoint")
        self.assertEqual(st404, 404)
        self.assertIn("error", err404)

        # 6. Malformed JSON / invalid payload -> 400 JSON
        st_bad_json, _, _ = self.request_json("POST", "/api/projects/generate", raw_body=b"{not-json")
        self.assertEqual(st_bad_json, 400)

        st_missing_title, _, _ = self.request_json(
            "POST", "/api/projects/generate", payload={"duration_minutes": 60}
        )
        self.assertEqual(st_missing_title, 400)

        st_bad_dur, _, _ = self.request_json(
            "POST", "/api/projects/generate", payload={"title": "Test", "duration_minutes": 5}
        )
        self.assertEqual(st_bad_dur, 400)

    def test_static_files_served(self) -> None:
        for path, expected_sub, expected_ct in [
            ("/", "Studio UI", "text/html"),
            ("/styles.css", "margin: 0", "text/css"),
            ("/app.js", "Report Paper Studio", "application/javascript"),
        ]:
            with urlopen(f"{self.base_url}{path}", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn(expected_ct, resp.headers.get("Content-Type", ""))
                self.assertIn(expected_sub, resp.read().decode("utf-8"))


class TestParsersGracefulDegradationAndCLI(LiveServerMixin, unittest.TestCase):
    def test_duration_marker_budget_and_block_yaml_sources(self) -> None:
        md = """# 轻量级讲座

## 开场破冰 (15分钟)
这是开场白。

## 深度案例剖析（45分钟）
这是案例剖析正文。

## Workshop Practice (30 min)
Hands-on exercise text.
"""
        report = audit_budget_markdown(md, target_minutes=90, source_label="unit-test")
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["computed_minutes"], 90.0)
        self.assertEqual([s["minutes"] for s in report["sections"]], [15.0, 45.0, 30.0])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_text(
                root / "sources.yaml",
                """sources:
  - source_id: block-src-1
    type: primary_web
    status: verified
    claim: 官方档案支持 1776 年 8 月签署顺序
    location: https://example.org/archive
    version: retrieved:2026-12-01
    can_prove: 日期时间线
    cannot_prove: 个体回忆措辞
  - source_id: block-src-2
    type: private_note
    status: pending
    claims:
      - 课堂个案观察
      - 教师反馈摘录
    boundary: 单一课堂样本，不可外推
""",
            )
            src_report = audit_sources(root)
            self.assertEqual(src_report["total"], 2)
            self.assertEqual(src_report["verified"], 1)
            self.assertEqual(src_report["pending"], 1)
            self.assertEqual(src_report["errors"], 0)
            self.assertEqual(src_report["sources"][0]["source_id"], "block-src-1")
            self.assertIn("课堂个案观察", src_report["sources"][1]["claim"])

    def test_empty_repo_graceful_degradation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty_root = Path(tmp)
            self.start_server(empty_root)
            try:
                for endpoint in (
                    "/api/health",
                    "/api/overview",
                    "/api/roles",
                    "/api/manuscripts",
                    "/api/audit/budget",
                    "/api/audit/sources",
                    "/api/rehearsal",
                    "/api/projects",
                ):
                    st, _, body = self.request_json("GET", endpoint)
                    self.assertEqual(st, 200, f"Expected 200 for {endpoint} on empty repo")
                    self.assertIsInstance(body, dict)
                with urlopen(f"{self.base_url}/", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("Report Paper Studio", resp.read().decode("utf-8"))
            finally:
                self.stop_server()

    def test_real_repo_root_readonly_endpoints(self) -> None:
        self.start_server(REPO_ROOT)
        try:
            st_h, _, health = self.request_json("GET", "/api/health")
            self.assertEqual(st_h, 200)
            self.assertEqual(health["status"], "ok")
            self.assertNotEqual(health["commit_sha"], "unknown")

            st_o, _, overview = self.request_json("GET", "/api/overview")
            self.assertEqual(st_o, 200)
            self.assertGreaterEqual(overview["summary"]["roles_count"], 1)

            st_r, _, roles = self.request_json("GET", "/api/roles")
            self.assertEqual(st_r, 200)
            self.assertTrue(any(r["id"] == "talk-lecture-architect" for r in roles["roles"]))

            st_run, _, audit = self.request_json("POST", "/api/audit/run", payload={})
            self.assertEqual(st_run, 200)
            self.assertIn(audit["overall"], ("PASS", "WARN", "FAIL"))
        finally:
            self.stop_server()

    def test_cli_audit_and_generate_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_full_fixture(root)

            env = dict(os.environ)
            env["PYTHONPATH"] = str(SRC_DIR)

            # 1. CLI `audit` (JSON)
            proc_audit = subprocess.run(
                [sys.executable, "-m", "report_paper", "audit", "--repo-root", str(root)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_audit.returncode, 0, proc_audit.stderr)
            audit_json = json.loads(proc_audit.stdout)
            self.assertEqual(audit_json["budget"]["status"], "PASS")
            self.assertEqual(audit_json["rehearsal_count"], 3)

            # 2. CLI `audit --format summary`
            proc_summary = subprocess.run(
                [sys.executable, "-m", "report_paper", "audit", "--repo-root", str(root), "--format", "summary"],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_summary.returncode, 0, proc_summary.stderr)
            self.assertIn("Report Paper Studio Audit", proc_summary.stdout)

            # 3. CLI `generate`
            proc_gen = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "report_paper",
                    "generate",
                    "--repo-root",
                    str(root),
                    "--title",
                    "AI 历史教研工作坊",
                    "--audience",
                    "高中历史教研员",
                    "--duration",
                    "90",
                    "--tone",
                    "清晰务实、可朗读",
                    "--cases",
                    "lsflow.net",
                    "WPS 加载项",
                ],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_gen.returncode, 0, proc_gen.stderr)
            gen_json = json.loads(proc_gen.stdout)
            self.assertEqual(gen_json["status"], "created")
            self.assertEqual(gen_json["duration_minutes"], 90)
            self.assertEqual(gen_json["computed_minutes"], 90.0)
            self.assertEqual(gen_json["budget_status"], "PASS")
            self.assertTrue((root / gen_json["artifacts"]["blueprint_path"]).is_file())
            self.assertTrue((root / gen_json["artifacts"]["json_path"]).is_file())

            # 4. In-process CLI validation error returns non-zero
            rc_err = cli_main(["generate", "--repo-root", str(root), "--title", "Bad", "--duration", "5"])
            self.assertEqual(rc_err, 2)

            # 5. Direct generate_project sanity check
            proj = generate_project(root, {"title": "Direct API Test", "duration_minutes": 75})
            self.assertEqual(sum(s["minutes"] for s in proj["stages"]["blueprint"]["sections"]), 75)


if __name__ == "__main__":
    unittest.main()
