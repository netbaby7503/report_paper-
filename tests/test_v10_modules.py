"""Comprehensive v1.0.0 backend tests: Role-4 Story Bank, Role-5 Text-Master Linter, Verify-All, nested /modules/*.js, and 0-cycle AST DAG."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from report_paper import (
    __version__,
    audit_engine,
    cli,
    pipeline,
    storage,
    story_bank,
    text_master_linter,
    verify_all,
)
from report_paper.server import create_server

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_PKG_DIR = REPO_ROOT / "src" / "report_paper"


def _collect_internal_import_graph(pkg_dir: Path) -> dict[str, set[str]]:
    """Collect ALL top-level and function-scoped/conditional intra-package imports via AST."""
    module_names = {p.stem for p in pkg_dir.glob("*.py")}
    graph: dict[str, set[str]] = {name: set() for name in sorted(module_names)}

    for py_file in sorted(pkg_dir.glob("*.py")):
        mod = py_file.stem
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        deps: set[str] = set()

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "report_paper":
                        deps.add("__init__")
                    elif alias.name.startswith("report_paper."):
                        target = alias.name.split(".")[1]
                        if target in module_names:
                            deps.add(target)
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    if node.module:
                        target = node.module.split(".")[0]
                        if target in module_names:
                            deps.add(target)
                    else:
                        for alias in node.names:
                            if alias.name in module_names:
                                deps.add(alias.name)
                            else:
                                deps.add("__init__")
                elif node.module == "report_paper":
                    for alias in node.names:
                        if alias.name in module_names:
                            deps.add(alias.name)
                        else:
                            deps.add("__init__")
                elif node.module and node.module.startswith("report_paper."):
                    target = node.module.split(".")[1]
                    if target in module_names:
                        deps.add(target)

        deps.discard(mod)
        graph[mod] = deps

    return graph


def _detect_cycles(graph: dict[str, set[str]]) -> list[list[str]]:
    cycles: list[list[str]] = []
    seen: set[tuple[str, ...]] = set()
    state: dict[str, int] = {}

    def dfs(node: str, stack: list[str]) -> None:
        state[node] = 1
        for nxt in sorted(graph.get(node, ())):
            nxt_state = state.get(nxt, 0)
            if nxt_state == 1:
                idx = stack.index(nxt)
                cycle = stack[idx:] + [nxt]
                key = tuple(cycle)
                if key not in seen:
                    seen.add(key)
                    cycles.append(cycle)
            elif nxt_state == 0:
                dfs(nxt, stack + [nxt])
        state[node] = 2

    for mod in sorted(graph):
        if state.get(mod, 0) == 0:
            dfs(mod, [mod])
    return cycles


def _http_json(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class V10BackendModulesTests(unittest.TestCase):
    """End-to-end verification for Report Paper Studio v1.0.0 backend modules."""

    def test_version_1_0_0_and_zero_ast_circular_imports(self) -> None:
        self.assertTrue(__version__.startswith("1.0."), f"Expected v1.0.x version, got {__version__}")
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject_text)

        # Reserved story_cards.json guard in storage
        self.assertIn("story_cards.json", storage.RESERVED_PROJECT_FILENAMES)
        self.assertIn("story_cards.json", storage.RESERVED_PROJECT_FILES)
        self.assertIn("story_cards", storage.RESERVED_PROJECT_IDS)

        # Strict 0-cycle AST check across ALL modules in src/report_paper/
        graph = _collect_internal_import_graph(SRC_PKG_DIR)
        cycles = _detect_cycles(graph)
        self.assertEqual(
            cycles,
            [],
            f"Axiom-1 violation: circular imports detected in src/report_paper/: {cycles}",
        )

        # Strict layering assertions for new v1.0.0 modules
        self.assertEqual(graph["text_master_linter"], {"text_utils"})
        self.assertEqual(graph["story_bank"], {"storage", "roles_registry"})
        self.assertTrue(
            graph["verify_all"].issubset(
                {
                    "__init__",
                    "audit_engine",
                    "doctor",
                    "quality_scorer",
                    "rehearsal_service",
                    "roles_registry",
                    "story_bank",
                }
            ),
            f"Unexpected imports in verify_all.py: {graph['verify_all']}",
        )

    def test_text_master_linter_cliches_long_sentences_modes_and_cli(self) -> None:
        # 56-char Chinese sentence: exceeds lecture_spoken (48) but fits academic_paper (75)
        medium_long = (
            "我们在课堂里组织学生反复对比两份不同立场的史料文本时，"
            "往往需要先明确材料出处和作者写作时代再引导他们讨论核心差异。"
        )
        sample = (
            "各位老师好，请问1776年宣言上的日期为什么不是所有人的签字日？\n"
            "总而言之，值得注意的是，我们要以AI赋能课堂，找准抓手并打通底层逻辑和闭环。\n"
            f"{medium_long}\n"
            "> 「史料是证据，不是装饰。」数据表明有60%的课堂卡在证据辨析。\n"
        )

        spoken = text_master_linter.lint_text(sample, mode="lecture_spoken")
        academic = text_master_linter.lint_text(sample, mode="academic_paper")

        self.assertEqual(spoken["mode"], "lecture_spoken")
        self.assertEqual(spoken["threshold_chars"], 48)
        self.assertEqual(academic["mode"], "academic_paper")
        self.assertEqual(academic["threshold_chars"], 75)

        # Clichés on exact 1-based line 2
        found_phrases = [c["phrase"] for c in spoken["cliches"]]
        for expected in ("总而言之", "值得注意的是", "赋能", "抓手", "底层逻辑", "闭环"):
            self.assertIn(expected, found_phrases)
        for hit in spoken["cliches"]:
            self.assertEqual(hit["line"], 2)
            self.assertTrue(hit["replacement"])
            self.assertTrue(hit["context"])

        # Long sentence flagged in lecture_spoken (line 3), NOT in academic_paper
        self.assertEqual(len(spoken["long_sentences"]), 1)
        self.assertEqual(spoken["long_sentences"][0]["line"], 3)
        self.assertGreater(spoken["long_sentences"][0]["length"], 48)
        self.assertEqual(academic["long_sentences"], [])

        # Engagement & density metrics
        metrics = spoken["metrics"]
        self.assertGreater(spoken["char_count"], 0)
        self.assertEqual(spoken["char_count"], metrics["char_count"])
        self.assertEqual(spoken["estimated_minutes"], round(spoken["char_count"] / 220.0, 1))
        self.assertGreaterEqual(metrics["question_count"], 1)
        self.assertGreaterEqual(metrics["data_anchor_count"], 2)  # 1776年 + 60%
        self.assertGreaterEqual(metrics["quote_count"], 2)  # blockquote + 「...」
        self.assertIn(spoken["grade"], {"A", "B", "C"})
        self.assertGreaterEqual(spoken["style_score"], 0)
        self.assertLessEqual(spoken["style_score"], 100)
        self.assertTrue(spoken["suggestions"])

        # Clean spoken text achieves Grade A
        clean_sample = (
            "各位老师，大家看这份1776年的档案，有没有发现日期和签名其实不是同一天？\n"
            "「把通过、誊清、签署拆开看」，就能减少80%的误读。\n"
        )
        clean_res = text_master_linter.lint_text(clean_sample, mode="lecture_spoken")
        self.assertEqual(clean_res["cliches"], [])
        self.assertEqual(clean_res["long_sentences"], [])
        self.assertEqual(clean_res["grade"], "A")
        self.assertGreaterEqual(clean_res["style_score"], 88)

        # Validation errors
        with self.assertRaises(ValueError):
            text_master_linter.lint_text("   ", mode="lecture_spoken")
        with self.assertRaises(ValueError):
            text_master_linter.lint_text("正常测试句子。", mode="unknown_mode")

        # CLI `lint --file ... --json`
        with tempfile.TemporaryDirectory() as tmp:
            draft = Path(tmp) / "draft.md"
            draft.write_text(sample, encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(["lint", "--file", str(draft), "--mode", "lecture_spoken", "--json"])
            self.assertEqual(rc, 0)
            cli_data = json.loads(buf.getvalue())
            self.assertEqual(cli_data["mode"], "lecture_spoken")
            self.assertEqual(cli_data["metrics"]["cliche_count"], len(spoken["cliches"]))

    def test_story_bank_builtin_custom_crud_and_zero_project_pollution(self) -> None:
        # 1. Real repository builtin stories parsed cleanly
        live = story_bank.list_stories(REPO_ROOT)
        self.assertGreaterEqual(live["builtin_count"], 4)
        self.assertEqual(live["total"], live["builtin_count"] + live["custom_count"])
        ids = [s["id"] for s in live["stories"] if s["origin"] == "builtin"]
        for expected_id in ("S1", "S2", "S3", "S4"):
            self.assertIn(expected_id, ids)
        s1 = next(s for s in live["stories"] if s["id"] == "S1")
        self.assertEqual(s1["origin"], "builtin")
        self.assertIn("A01", s1["source_id"])
        self.assertEqual(s1["duration_min"], 3)
        self.assertTrue(s1["markdown_snippet"])
        self.assertTrue(live["tags"])

        # 2. Isolated workspace CRUD + zero pollution of list_projects()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dst_examples = root / "roles" / "story-evidence-curator" / "examples"
            dst_examples.mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / story_bank.BUILTIN_STORIES_REL_PATH,
                dst_examples / "ai-history-stories.md",
            )
            (root / "projects").mkdir(parents=True)

            created = story_bank.create_story(
                root,
                {
                    "title": "重庆中学史料对比微案例",
                    "scenario": "导入环节演示双史料互证",
                    "narrative": "课堂上展示同一事件的两种不同记载，请学生先圈画时间与立场，再用 AI 整理差异表。",
                    "source_id": "CQ-DEMO-01",
                    "boundary": "仅用于方法示范，不代表全市教学统计。",
                    "duration_min": 4,
                    "tags": ["重庆赛课", "史料辨析"],
                },
            )
            self.assertEqual(created["origin"], "custom")
            self.assertTrue(created["id"].startswith("custom-"))
            self.assertTrue((root / "projects" / "story_cards.json").is_file())

            # Zero pollution of projects list & project count
            self.assertEqual(pipeline.list_projects(root), [])
            self.assertEqual(audit_engine._count_saved_projects(root), 0)
            self.assertIsNone(pipeline.get_project(root, "story_cards"))

            # Query & tag filters
            by_tag = story_bank.list_stories(root, tag="重庆赛课")
            self.assertEqual(by_tag["total"], 1)
            self.assertEqual(by_tag["custom_count"], 1)
            self.assertEqual(by_tag["stories"][0]["id"], created["id"])

            by_q = story_bank.list_stories(root, q="福琼")
            self.assertEqual(by_q["total"], 1)
            self.assertEqual(by_q["stories"][0]["id"], "S3")

            # Reject path leaks & empty required fields
            with self.assertRaises(ValueError):
                story_bank.create_story(
                    root,
                    {"title": "路径泄露", "narrative": "位于 /Users/alice/secret.md 的资料"},
                )
            with self.assertRaises(ValueError):
                story_bank.create_story(root, {"title": "", "narrative": "有效内容"})
            with self.assertRaises(ValueError):
                story_bank.create_story(root, {"title": "有效标题", "narrative": "  "})

            # Reject deleting builtin story
            with self.assertRaises(ValueError):
                story_bank.delete_story(root, "S1")

            # Delete custom story succeeds
            deleted, remaining_total = story_bank.delete_story(root, created["id"])
            self.assertTrue(deleted)
            self.assertEqual(remaining_total, 4)

            # Deleting again returns False (not found)
            deleted_again, _ = story_bank.delete_story(root, created["id"])
            self.assertFalse(deleted_again)

    def test_verify_all_api_cli_and_http_endpoints(self) -> None:
        # 1. Direct verify-all + CLI `verify-all --json`
        direct = verify_all.run_verify_all(REPO_ROOT)
        self.assertEqual(direct["version"], __version__)
        self.assertIn(direct["overall"], {"PASS", "WARN", "FAIL"})
        self.assertGreaterEqual(direct["gates_total"], 7)
        self.assertEqual(len(direct["gates"]), direct["gates_total"])
        gate_ids = {g["id"] for g in direct["gates"]}
        for expected in ("doctor", "roles", "budget", "sources", "code_baseline", "rehearsal", "quality", "story_bank"):
            self.assertIn(expected, gate_ids)

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cli.main(["verify-all", "--repo-root", str(REPO_ROOT), "--json"])
        self.assertIn(rc, (0, 1))
        cli_verify = json.loads(buf.getvalue())
        self.assertEqual(cli_verify["version"], __version__)
        self.assertEqual(cli_verify["gates_total"], direct["gates_total"])

        # 2. HTTP endpoints on isolated copy for safe mutation + nested /modules/*.js serving
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Minimal web/ with nested /modules/v10-workbench.js + outside target for symlink escape test
            modules_dir = root / "web" / "modules"
            modules_dir.mkdir(parents=True)
            (root / "web" / "index.html").write_text("<!doctype html><html><body>Studio</body></html>", encoding="utf-8")
            js_payload = "export const V10_WORKBENCH = 'ready';\n"
            (modules_dir / "v10-workbench.js").write_text(js_payload, encoding="utf-8")
            (modules_dir / ".hidden.js").write_text("secret", encoding="utf-8")
            outside_secret = root / "secret.txt"
            outside_secret.write_text("TOP_SECRET", encoding="utf-8")
            try:
                (modules_dir / "escape.js").symlink_to(outside_secret)
                symlink_created = True
            except OSError:
                symlink_created = False

            # Builtin stories copy
            dst_examples = root / "roles" / "story-evidence-curator" / "examples"
            dst_examples.mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / story_bank.BUILTIN_STORIES_REL_PATH,
                dst_examples / "ai-history-stories.md",
            )
            (root / "projects").mkdir(parents=True)

            server = create_server("127.0.0.1", 0, root)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"

                # Nested /modules/v10-workbench.js -> 200 OK with JS MIME
                with urlopen(f"{base}/modules/v10-workbench.js", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(
                        resp.headers.get("Content-Type"),
                        "application/javascript; charset=utf-8",
                    )
                    self.assertEqual(resp.read().decode("utf-8"), js_payload)

                # Traversal & hidden file rejection -> 403
                for bad_path in (
                    "/modules/../../secret.txt",
                    "/%2e%2e/secret.txt",
                    "/modules/.hidden.js",
                ):
                    with self.assertRaises(HTTPError) as ctx:
                        urlopen(f"{base}{bad_path}", timeout=10)
                    self.assertEqual(ctx.exception.code, 403, f"Expected 403 for {bad_path}")

                if symlink_created:
                    with self.assertRaises(HTTPError) as ctx:
                        urlopen(f"{base}/modules/escape.js", timeout=10)
                    self.assertEqual(ctx.exception.code, 403)

                # POST /api/tools/lint-text -> 200 OK & 400 on invalid inputs
                status, lint_res = _http_json(
                    f"{base}/api/tools/lint-text",
                    method="POST",
                    payload={"text": "总而言之，赋能历史课堂需要找准抓手。", "mode": "lecture_spoken"},
                )
                self.assertEqual(status, 200)
                self.assertGreaterEqual(lint_res["metrics"]["cliche_count"], 3)

                with self.assertRaises(HTTPError) as ctx_empty:
                    _http_json(f"{base}/api/tools/lint-text", method="POST", payload={"text": ""})
                self.assertEqual(ctx_empty.exception.code, 400)

                with self.assertRaises(HTTPError) as ctx_mode:
                    _http_json(
                        f"{base}/api/tools/lint-text",
                        method="POST",
                        payload={"text": "测试句子。", "mode": "podcast"},
                    )
                self.assertEqual(ctx_mode.exception.code, 400)

                # GET / POST / DELETE /api/stories
                status, stories_init = _http_json(f"{base}/api/stories")
                self.assertEqual(status, 200)
                self.assertEqual(stories_init["builtin_count"], 4)
                self.assertEqual(stories_init["custom_count"], 0)

                status, created_resp = _http_json(
                    f"{base}/api/stories",
                    method="POST",
                    payload={
                        "title": "AI 史料边界小故事",
                        "scenario": "中段承转",
                        "narrative": "用两份不同年代的教材叙述对比，展示 AI 容易混淆年份的边界。",
                        "source_id": "CUSTOM-01",
                        "boundary": "仅做教学演示。",
                        "duration_min": 2,
                        "tags": ["边界示范"],
                    },
                )
                self.assertEqual(status, 201)
                self.assertEqual(created_resp["status"], "created")
                custom_id = created_resp["story"]["id"]

                # Filter by tag over HTTP
                status, filtered_resp = _http_json(f"{base}/api/stories?tag={quote('边界示范')}")
                self.assertEqual(status, 200)
                self.assertEqual(filtered_resp["total"], 1)
                self.assertEqual(filtered_resp["stories"][0]["id"], custom_id)

                # Reject host path leak with 400
                with self.assertRaises(HTTPError) as ctx_leak:
                    _http_json(
                        f"{base}/api/stories",
                        method="POST",
                        payload={"title": "泄露", "narrative": "读自 /Users/dev/notes.md"},
                    )
                self.assertEqual(ctx_leak.exception.code, 400)

                # Reject builtin delete with 400
                with self.assertRaises(HTTPError) as ctx_builtin:
                    _http_json(f"{base}/api/stories/S1", method="DELETE")
                self.assertEqual(ctx_builtin.exception.code, 400)

                # Delete custom story -> 200 OK
                status, del_resp = _http_json(f"{base}/api/stories/{custom_id}", method="DELETE")
                self.assertEqual(status, 200)
                self.assertEqual(del_resp["status"], "deleted")
                self.assertEqual(del_resp["id"], custom_id)
                self.assertEqual(del_resp["total"], 4)

                # Deleting missing story -> 404
                with self.assertRaises(HTTPError) as ctx_missing:
                    _http_json(f"{base}/api/stories/{custom_id}", method="DELETE")
                self.assertEqual(ctx_missing.exception.code, 404)

                # Confirm /api/projects has zero pollution
                status, projects_resp = _http_json(f"{base}/api/projects")
                self.assertEqual(status, 200)
                self.assertEqual(projects_resp["projects"], [])

            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

        # 3. Live GET /api/verify-all on real repository
        live_server = create_server("127.0.0.1", 0, REPO_ROOT)
        live_port = live_server.server_address[1]
        live_thread = threading.Thread(target=live_server.serve_forever, daemon=True)
        live_thread.start()
        try:
            status, live_verify = _http_json(f"http://127.0.0.1:{live_port}/api/verify-all")
            self.assertEqual(status, 200)
            self.assertEqual(live_verify["version"], __version__)
            self.assertIn(live_verify["overall"], {"PASS", "WARN", "FAIL"})
            self.assertEqual(live_verify["gates_total"], len(live_verify["gates"]))
        finally:
            live_server.shutdown()
            live_server.server_close()
            live_thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
