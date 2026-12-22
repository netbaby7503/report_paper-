"""Architecture Axiom-1 acyclicity guard, scoring consistency, rehearsal drift, and offline HTML presenter tests."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import tempfile
import threading
import unittest
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import urlopen

from report_paper import __version__, audit_engine, cli, exporter, quality_scorer, scoring_rules, storage, text_utils
from report_paper.server import create_server

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_PKG_DIR = REPO_ROOT / "src" / "report_paper"

EXTERNAL_URL_RE = re.compile(r"^(?:https?:)?//", re.IGNORECASE)
CSS_EXTERNAL_URL_RE = re.compile(
    r"""(?:url\(\s*['"]?|@import\s+(?:url\(\s*)?['"])((?:https?:)?//[^'")\s]+)""",
    re.IGNORECASE,
)
RESOURCE_ATTRS: dict[str, tuple[str, ...]] = {
    "script": ("src",),
    "link": ("href",),
    "img": ("src", "srcset"),
    "iframe": ("src",),
    "source": ("src", "srcset"),
    "audio": ("src",),
    "video": ("src", "poster"),
    "embed": ("src",),
    "object": ("data",),
}


class _CdnLeakInspector(HTMLParser):
    """Strict HTML/CSS external resource leak detector (zero-CDN guarantee)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.leaks: list[str] = []
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower == "style":
            self._in_style = True
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        style_attr = attr_map.get("style", "")
        if style_attr:
            for match in CSS_EXTERNAL_URL_RE.finditer(style_attr):
                self.leaks.append(f"inline-style:{match.group(1)}")

        for attr_name in RESOURCE_ATTRS.get(tag_lower, ()):
            raw_val = attr_map.get(attr_name, "").strip()
            if not raw_val:
                continue
            candidates = (
                [part.strip().split()[0] for part in raw_val.split(",")]
                if attr_name == "srcset"
                else [raw_val]
            )
            for url in candidates:
                if EXTERNAL_URL_RE.match(url):
                    self.leaks.append(f"<{tag_lower} {attr_name}={url!r}>")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style and data:
            for match in CSS_EXTERNAL_URL_RE.finditer(data):
                self.leaks.append(f"<style>:{match.group(1)}")


def _collect_internal_import_graph(pkg_dir: Path) -> dict[str, set[str]]:
    """Collect ALL top-level and function-scoped/conditional intra-package import edges via AST."""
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
    """Run deterministic DFS cycle detection over directed import graph."""
    cycles: list[list[str]] = []
    seen_canonical: set[tuple[str, ...]] = set()
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done

    def dfs(node: str, stack: list[str]) -> None:
        state[node] = 1
        for nxt in sorted(graph.get(node, ())):
            nxt_state = state.get(nxt, 0)
            if nxt_state == 1:
                idx = stack.index(nxt)
                cycle = stack[idx:] + [nxt]
                key = tuple(cycle)
                if key not in seen_canonical:
                    seen_canonical.add(key)
                    cycles.append(cycle)
            elif nxt_state == 0:
                dfs(nxt, stack + [nxt])
        state[node] = 2

    for mod in sorted(graph):
        if state.get(mod, 0) == 0:
            dfs(mod, [mod])

    return cycles


def _find_cdn_leaks(html_text: str) -> list[str]:
    inspector = _CdnLeakInspector()
    inspector.feed(html_text)
    inspector.close()
    return inspector.leaks


class ArchitectureAxiomsTests(unittest.TestCase):
    """Permanent AST acyclicity, scoring consistency, rehearsal drift, and HTML presenter checks."""

    def test_version_bumped_to_0_5_0(self) -> None:
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject_text)

    def test_zero_circular_imports_in_src_package(self) -> None:
        graph = _collect_internal_import_graph(SRC_PKG_DIR)
        cycles = _detect_cycles(graph)
        self.assertEqual(
            cycles,
            [],
            f"Axiom-1 violation: detected circular imports in src/report_paper/: {cycles}",
        )

        # Verify pure zero-internal-import leaf modules (C-1 & C-2 decoupled)
        self.assertEqual(graph.get("text_utils"), set())
        self.assertEqual(graph.get("scoring_rules"), set())
        self.assertNotIn("audit_engine", graph.get("storage", set()))
        self.assertNotIn("quality_scorer", graph.get("audit_engine", set()))

        # Verify backward-compatible re-exports & storage speaking-time helper
        self.assertIs(audit_engine.count_readable_chars, text_utils.count_readable_chars)
        pace = storage.estimate_speaking_time({"text": "人工智能发展史与教育变革" * 20, "target_minutes": 10, "wpm": 220})
        self.assertGreater(pace["char_count"], 0)

    def test_scoring_rules_and_quality_scorer_consistency(self) -> None:
        full_audit = audit_engine.run_full_audit(REPO_ROOT)
        direct_quality = quality_scorer.evaluate_quality(REPO_ROOT)
        audit_quality = full_audit["quality_score"]

        for field in (
            "score",
            "max_score",
            "grade",
            "blocked",
            "failed_blockers",
            "hard_blockers",
            "dimensions",
            "summary",
            "recommendations",
        ):
            self.assertEqual(
                audit_quality[field],
                direct_quality[field],
                f"Mismatch on quality field '{field}' between run_full_audit() and evaluate_quality()",
            )

        # Direct 4-arg call to pure leaf scoring_rules.score_audit_snapshots
        direct_leaf = scoring_rules.score_audit_snapshots(
            full_audit["budget"],
            full_audit["sources"],
            audit_engine.audit_rehearsal(REPO_ROOT),
            audit_engine.discover_roles(REPO_ROOT),
        )
        self.assertEqual(direct_leaf["hard_blockers"], direct_quality["hard_blockers"])
        self.assertEqual(direct_leaf["blocked"], direct_quality["blocked"])
        self.assertEqual(direct_leaf["max_score"], 100)

        # Blocked workspace consistency check
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            (tmp_root / "outputs" / "demo").mkdir(parents=True)
            (tmp_root / "outputs" / "demo" / "draft.md").write_text(
                "# 示例讲稿\n\n## 0–30分钟｜开场\n\n简短测试内容。\n",
                encoding="utf-8",
            )
            blocked_audit = audit_engine.run_full_audit(tmp_root)["quality_score"]
            blocked_direct = quality_scorer.evaluate_quality(tmp_root)
            self.assertTrue(blocked_audit["blocked"])
            self.assertEqual(blocked_audit["grade"], "BLOCKED")
            for field in (
                "score",
                "grade",
                "blocked",
                "failed_blockers",
                "hard_blockers",
                "dimensions",
                "summary",
            ):
                self.assertEqual(blocked_audit[field], blocked_direct[field])

    def test_rehearsal_flow_cards_and_drift_wiring(self) -> None:
        live = audit_engine.audit_rehearsal(REPO_ROOT)
        self.assertIn("flow_cards_url", live)
        self.assertIn("drift_status", live)
        self.assertIn("drift_checks", live)
        self.assertIn(live["drift_status"], {"CLEAN", "REVALIDATION_REQUIRED", "UNKNOWN"})
        self.assertIsInstance(live["drift_checks"], list)
        expected_flow_cards = (
            "/fallback/flow-cards.html"
            if (REPO_ROOT / "outputs" / "ai-history-lecture" / "offline-fallback" / "flow-cards.html").is_file()
            else None
        )
        self.assertEqual(live["flow_cards_url"], expected_flow_cards)

        # Isolated workspace testing flow-cards presence + drift subprocess integration + fallback
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fallback_dir = root / "outputs" / "ai-history-lecture" / "offline-fallback"
            fallback_dir.mkdir(parents=True)
            (root / "tools").mkdir(parents=True)

            # Case 1: absent flow-cards.html & script without --check-drift support -> safe fallback
            (root / "tools" / "verify_rehearsal_bundle.py").write_text(
                "import argparse\np = argparse.ArgumentParser()\np.add_argument('--repo-root')\np.add_argument('--json', action='store_true')\np.parse_args()\nprint('{}')\n",
                encoding="utf-8",
            )
            res_absent = audit_engine.audit_rehearsal(root)
            self.assertIsNone(res_absent["flow_cards_url"])
            self.assertEqual(res_absent["drift_status"], "UNKNOWN")
            self.assertEqual(res_absent["drift_checks"], [])

            # Case 2: flow-cards.html present & script supporting --check-drift --json
            (fallback_dir / "flow-cards.html").write_text("<!doctype html><html><body>Flow Cards</body></html>", encoding="utf-8")
            (root / "tools" / "verify_rehearsal_bundle.py").write_text(
                "import argparse, json\n"
                "p = argparse.ArgumentParser()\n"
                "p.add_argument('--repo-root')\n"
                "p.add_argument('--check-drift', action='store_true')\n"
                "p.add_argument('--json', action='store_true')\n"
                "p.parse_args()\n"
                "print(json.dumps({'drift_status': 'REVALIDATION_REQUIRED', 'drift_checks': [{'case_id': 'lsflow', 'status': 'DRIFT'}]}))\n",
                encoding="utf-8",
            )
            res_drift = audit_engine.audit_rehearsal(root)
            self.assertEqual(res_drift["flow_cards_url"], "/fallback/flow-cards.html")
            self.assertEqual(res_drift["drift_status"], "REVALIDATION_REQUIRED")
            self.assertEqual(len(res_drift["drift_checks"]), 1)
            self.assertEqual(res_drift["drift_checks"][0]["case_id"], "lsflow")

    def test_export_offline_presenter_html_zero_cdn_and_endpoint(self) -> None:
        # 1. Direct Python export on repository
        result = exporter.export_offline_presenter_html(REPO_ROOT, target_minutes=150)
        for key in ("filename", "manuscript_id", "slide_count", "html", "bytes"):
            self.assertIn(key, result)
        html_doc = result["html"]
        self.assertEqual(result["bytes"], len(html_doc.encode("utf-8")))
        self.assertGreaterEqual(result["slide_count"], 4)
        self.assertTrue(result["filename"].endswith(".html"))
        self.assertEqual(_find_cdn_leaks(html_doc), [])

        # Check key presenter UI elements, dual timer, shortcuts, provenance (13/13), fallback slide
        for token in (
            "讲者提词备注",
            'data-testid="dual-timer"',
            'id="global-timer"',
            'id="slide-timer"',
            "ArrowRight",
            "ArrowLeft",
            "Space",
            "13/13",
            "Offline Fallback Deck",
        ):
            self.assertIn(token, html_doc, f"Missing expected presenter HTML feature: {token}")

        # 2. XSS escaping verification
        with tempfile.TemporaryDirectory() as tmp:
            xss_root = Path(tmp)
            ms_dir = xss_root / "outputs" / "ai-history-lecture"
            ms_dir.mkdir(parents=True)
            (ms_dir / "讲座成稿.md").write_text(
                '# 测试讲稿 <script>alert("xss-title")</script>\n\n'
                '## 0–30分钟｜危险输入 <img src=x onerror=alert(1)>\n\n'
                '正文包含 <script>alert("xss-body")</script> 与正常口播内容。\n',
                encoding="utf-8",
            )
            xss_res = exporter.export_offline_presenter_html(xss_root, target_minutes=30)
            self.assertNotIn('<script>alert("xss-title")</script>', xss_res["html"])
            self.assertNotIn('<script>alert("xss-body")</script>', xss_res["html"])
            self.assertNotIn("<img src=x onerror=alert(1)>", xss_res["html"])
            self.assertIn("&lt;script&gt;alert(&quot;xss-body&quot;)&lt;/script&gt;", xss_res["html"])
            self.assertEqual(_find_cdn_leaks(xss_res["html"]), [])

        # 3. CLI `export --format html`
        with tempfile.TemporaryDirectory() as tmp:
            out_html = Path(tmp) / "custom-presenter.html"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(
                    [
                        "export",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--format",
                        "html",
                        "--out",
                        str(out_html),
                        "--target-minutes",
                        "150",
                    ]
                )
            self.assertEqual(rc, 0)
            cli_payload = json.loads(buf.getvalue())
            self.assertEqual(cli_payload["status"], "exported")
            self.assertEqual(cli_payload["format"], "presenter-html")
            self.assertTrue(out_html.is_file())
            written_html = out_html.read_text(encoding="utf-8")
            self.assertEqual(len(written_html.encode("utf-8")), cli_payload["bytes_written"])
            self.assertEqual(_find_cdn_leaks(written_html), [])

        # 4. Live HTTP endpoint `GET /api/export/presenter-html` + `GET /api/rehearsal`
        server = create_server("127.0.0.1", 0, REPO_ROOT)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"

            # Default HTML download
            with urlopen(f"{base}/api/export/presenter-html", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                ctype = resp.headers.get("Content-Type", "")
                cdisp = resp.headers.get("Content-Disposition", "")
                body = resp.read().decode("utf-8")
                self.assertIn("text/html", ctype)
                self.assertIn("attachment", cdisp)
                self.assertIn(".html", cdisp)
                self.assertIn("<!doctype html>", body.lower())
                self.assertEqual(_find_cdn_leaks(body), [])

            # JSON metadata format
            with urlopen(f"{base}/api/export/presenter-html?format=json&target_minutes=150", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                data: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["bytes"], len(data["html"].encode("utf-8")))
                self.assertGreaterEqual(data["slide_count"], 4)

            # Path traversal rejected with 400
            with self.assertRaises(HTTPError) as ctx:
                urlopen(f"{base}/api/export/presenter-html?manuscript=../../etc/passwd", timeout=10)
            self.assertEqual(ctx.exception.code, 400)

            # Invalid format rejected with 400
            with self.assertRaises(HTTPError) as ctx_fmt:
                urlopen(f"{base}/api/export/presenter-html?format=xml", timeout=10)
            self.assertEqual(ctx_fmt.exception.code, 400)

            # Rehearsal endpoint exposes drift_status, drift_checks, flow_cards_url
            with urlopen(f"{base}/api/rehearsal", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                reh = json.loads(resp.read().decode("utf-8"))
                self.assertIn("flow_cards_url", reh)
                self.assertIn("drift_status", reh)
                self.assertIn("drift_checks", reh)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
