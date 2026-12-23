"""Comprehensive backend v0.6.0 production pack tests (modularization, logger v2, certificate, handout, zip, diff)."""

from __future__ import annotations

import ast
import contextlib
import io
import json
import re
import shutil
import tempfile
import threading
import unittest
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from report_paper import (
    __version__,
    audit_engine,
    cli,
    exporter,
    manuscript_diff,
    rehearsal_service,
    roles_registry,
    storage,
)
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


def _find_cdn_leaks(html_text: str) -> list[str]:
    inspector = _CdnLeakInspector()
    inspector.feed(html_text)
    inspector.close()
    return inspector.leaks


def _collect_internal_import_graph(pkg_dir: Path) -> dict[str, set[str]]:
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
                            deps.add(alias.name if alias.name in module_names else "__init__")
                elif node.module == "report_paper":
                    for alias in node.names:
                        deps.add(alias.name if alias.name in module_names else "__init__")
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
            st = state.get(nxt, 0)
            if st == 1:
                cycle = stack[stack.index(nxt) :] + [nxt]
                key = tuple(cycle)
                if key not in seen:
                    seen.add(key)
                    cycles.append(cycle)
            elif st == 0:
                dfs(nxt, stack + [nxt])
        state[node] = 2

    for mod in sorted(graph):
        if state.get(mod, 0) == 0:
            dfs(mod, [mod])
    return cycles


def _http_json(url: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = Request(url, data=data, headers=headers, method=method)
    with urlopen(req, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class V06ProductionPackTests(unittest.TestCase):
    """End-to-end verification for Report Paper Studio v0.6.0 backend pack."""

    def test_version_bumped_to_0_6_0_and_zero_ast_cycles(self) -> None:
        self.assertTrue(bool(__version__))
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{__version__}"', pyproject_text)

        graph = _collect_internal_import_graph(SRC_PKG_DIR)
        cycles = _detect_cycles(graph)
        self.assertEqual(cycles, [], f"Detected circular imports: {cycles}")

        # Verify strict DAG layering for new v0.6.0 modules
        self.assertNotIn("audit_engine", graph["rehearsal_service"])
        self.assertTrue(graph["rehearsal_service"].issubset({"__init__", "storage"}))
        self.assertEqual(graph["manuscript_diff"], {"roles_registry", "text_utils"})

        # Verify backward-compatible re-exports on audit_engine
        self.assertIs(audit_engine.audit_rehearsal, rehearsal_service.audit_rehearsal)
        self.assertIs(audit_engine.inspect_offline_fallback, rehearsal_service.inspect_offline_fallback)
        self.assertIs(audit_engine.build_rehearsal_certificate, rehearsal_service.build_rehearsal_certificate)

    def test_rehearsal_logger_v2_delete_and_certificate_api(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Copy minimal real rehearsal artifacts into isolated workspace
            src_lecture = REPO_ROOT / "outputs" / "ai-history-lecture"
            dst_lecture = root / "outputs" / "ai-history-lecture"
            dst_lecture.mkdir(parents=True)
            for fname in ("演示演练证据.md", "演示与现场任务.md", "rehearsal-evidence.json"):
                if (src_lecture / fname).is_file():
                    shutil.copy2(src_lecture / fname, dst_lecture / fname)
            shutil.copytree(src_lecture / "offline-fallback", dst_lecture / "offline-fallback")

            server = create_server("127.0.0.1", 0, root)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{port}"

                # 1. POST v2 rehearsal log with rehearsal_mode, artifact_path, duration_sec
                status, created = _http_json(
                    f"{base}/api/rehearsal/logs",
                    method="POST",
                    payload={
                        "case_id": "lsflow",
                        "result": "PASS",
                        "rehearsal_mode": "live_hardware",
                        "artifact_path": "recordings/lsflow-classroom-20261222.mp4",
                        "duration_sec": 185,
                        "fallback_verified": True,
                        "environment": "macOS 27.2.1 + 教室大屏",
                        "notes": "11步确认闸门与断网15秒回退实测通过",
                    },
                )
                self.assertEqual(status, 201)
                self.assertEqual(created["status"], "logged")
                self.assertEqual(created["total_logs"], 1)
                entry = created["entry"]
                self.assertEqual(entry["rehearsal_mode"], "live_hardware")
                self.assertEqual(entry["artifact_path"], "recordings/lsflow-classroom-20261222.mp4")
                self.assertEqual(entry["duration_sec"], 185)
                log_id_1 = entry["id"]

                # 2. Backward-compatible POST without v2 fields defaults cleanly
                status2, created2 = _http_json(
                    f"{base}/api/rehearsal/logs",
                    method="POST",
                    payload={
                        "case_id": "wps-addin",
                        "result": "FALLBACK_TESTED",
                        "fallback_verified": True,
                    },
                )
                self.assertEqual(status2, 201)
                self.assertEqual(created2["entry"]["rehearsal_mode"], "offline_fallback")
                self.assertEqual(created2["entry"]["artifact_path"], "")
                self.assertIsNone(created2["entry"]["duration_sec"])
                self.assertEqual(created2["total_logs"], 2)

                # 3. Reject traversal / host /Users/ path in artifact_path & bad rehearsal_mode / duration_sec
                for bad_payload in (
                    {"case_id": "lsflow", "result": "PASS", "artifact_path": "../../etc/passwd"},
                    {"case_id": "lsflow", "result": "PASS", "artifact_path": "/Users/zhoujun/Desktop/clip.mov"},
                    {"case_id": "lsflow", "result": "PASS", "rehearsal_mode": "invalid_mode"},
                    {"case_id": "lsflow", "result": "PASS", "duration_sec": -5},
                    {"case_id": "lsflow", "result": "PASS", "duration_sec": True},
                ):
                    with self.assertRaises(HTTPError) as ctx:
                        _http_json(f"{base}/api/rehearsal/logs", method="POST", payload=bad_payload)
                    self.assertEqual(ctx.exception.code, 400)

                # 4. GET /api/rehearsal/certificate?format=markdown (default)
                with urlopen(f"{base}/api/rehearsal/certificate", timeout=10) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/markdown", resp.headers.get("Content-Type", ""))
                    self.assertIn(
                        'filename="rehearsal-certificate.md"',
                        resp.headers.get("Content-Disposition", ""),
                    )
                    cert_md = resp.read().decode("utf-8")
                    for token in (
                        "三类现场演示版本化演练验收单",
                        "09c6c407cfa8",
                        "0723982ba5d9",
                        "41bd9b0bc9e2",
                        "offline-fallback/lsflow-fallback.html",
                        "live_hardware",
                        "recordings/lsflow-classroom-20261222.mp4",
                        "Issue #11",
                    ):
                        self.assertIn(token, cert_md)

                # 5. GET /api/rehearsal/certificate?format=json
                status_cert, cert_json = _http_json(f"{base}/api/rehearsal/certificate?format=json")
                self.assertEqual(status_cert, 200)
                self.assertEqual(cert_json["studio_version"], __version__)
                self.assertEqual(cert_json["environment_snapshot"]["os_name"], "macOS")
                self.assertEqual(len(cert_json["cases"]), 3)
                self.assertGreaterEqual(len(cert_json["offline_fallback_checksums"]), 5)
                self.assertTrue(
                    all(item["manifest_match"] is not False for item in cert_json["offline_fallback_checksums"])
                )
                self.assertEqual(cert_json["rehearsal_logs_summary"]["total_logs"], 2)
                self.assertEqual(cert_json["rehearsal_logs_summary"]["by_mode"]["live_hardware"], 1)
                self.assertFalse(cert_json["issue_11_sign_off_ready"])

                # Invalid certificate format -> 400
                with self.assertRaises(HTTPError) as ctx_fmt:
                    urlopen(f"{base}/api/rehearsal/certificate?format=pdf", timeout=10)
                self.assertEqual(ctx_fmt.exception.code, 400)

                # 6. DELETE /api/rehearsal/logs/<id>
                del_status, del_body = _http_json(
                    f"{base}/api/rehearsal/logs/{log_id_1}",
                    method="DELETE",
                )
                self.assertEqual(del_status, 200)
                self.assertEqual(del_body, {"status": "deleted", "id": log_id_1, "total_logs": 1})

                # Deleting same ID again -> 404
                with self.assertRaises(HTTPError) as ctx_404:
                    _http_json(f"{base}/api/rehearsal/logs/{log_id_1}", method="DELETE")
                self.assertEqual(ctx_404.exception.code, 404)

                # Traversal ID -> 400
                with self.assertRaises(HTTPError) as ctx_400:
                    _http_json(f"{base}/api/rehearsal/logs/..%2Fsecret", method="DELETE")
                self.assertEqual(ctx_400.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)

    def test_handout_html_compiled_endnotes_xss_zero_cdn_and_cli(self) -> None:
        # 1. Real repository handout compilation
        result = exporter.export_handout_html(REPO_ROOT)
        self.assertEqual(result["format"], "handout-html")
        self.assertTrue(result["filename"].endswith(".html"))
        self.assertGreaterEqual(result["citation_count"], 8)
        self.assertGreaterEqual(result["inline_ref_count"], result["citation_count"])
        self.assertEqual(result["bytes"], len(result["html"].encode("utf-8")))
        self.assertEqual(_find_cdn_leaks(result["html"]), [])

        for token in (
            "@media print",
            "参考文献与来源证明边界尾注表",
            'href="#endnote-1"',
            'id="endnote-1"',
            "training-pain-reflection-20260521",
            "margin-time-badge",
            "讲义目录与时间节奏锚点",
        ):
            self.assertIn(token, result["html"])

        # 2. XSS escaping in handout title, body, and javascript: links
        with tempfile.TemporaryDirectory() as tmp:
            xss_root = Path(tmp)
            ms_dir = xss_root / "outputs" / "ai-history-lecture"
            ms_dir.mkdir(parents=True)
            (ms_dir / "讲座成稿.md").write_text(
                '# 恶意讲稿 <script>alert("t")</script>\n\n'
                '## 0–20分钟｜注入测试 <img src=x onerror=alert(1)>\n\n'
                '正文 <script>alert("b")</script> 与 [危险链接](javascript:alert(2))。'
                '<!-- source_id: xss-src -->\n',
                encoding="utf-8",
            )
            (xss_root / "sources.yaml").write_text(
                json.dumps(
                    {
                        "sources": [
                            {
                                "id": "xss-src",
                                "status": "verified_primary_web",
                                "claims": ['<script>alert("claim")</script>'],
                                "can_prove": ['<b>ok</b>'],
                                "cannot_prove": ['<img src=x onerror=alert(3)>'],
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            xss_res = exporter.export_handout_html(xss_root)
            self.assertNotIn('<script>alert("t")</script>', xss_res["html"])
            self.assertNotIn('<script>alert("b")</script>', xss_res["html"])
            self.assertNotIn('<script>alert("claim")</script>', xss_res["html"])
            self.assertNotIn("javascript:alert(2)", xss_res["html"])
            self.assertNotIn("<img src=x onerror=alert(1)>", xss_res["html"])
            self.assertIn("&lt;script&gt;alert(&quot;b&quot;)&lt;/script&gt;", xss_res["html"])
            self.assertEqual(_find_cdn_leaks(xss_res["html"]), [])

        # 3. CLI `export --format handout`
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "handout-test.html"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(
                    [
                        "export",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--format",
                        "handout",
                        "--out",
                        str(out_path),
                    ]
                )
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["status"], "exported")
            self.assertEqual(payload["format"], "handout-html")
            self.assertTrue(out_path.is_file())
            self.assertEqual(len(out_path.read_bytes()), payload["bytes_written"])

    def test_delivery_zip_bundle_endpoint_and_cli(self) -> None:
        # 1. Direct Python export_delivery_zip
        zres = exporter.export_delivery_zip(REPO_ROOT)
        self.assertEqual(zres["filename"], "report-paper-delivery-bundle.zip")
        self.assertEqual(zres["bytes"], len(zres["zip_bytes"]))
        self.assertGreaterEqual(zres["file_count"], 12)

        with zipfile.ZipFile(io.BytesIO(zres["zip_bytes"]), "r") as zf:
            self.assertIsNone(zf.testzip())
            names = set(zf.namelist())
            for req_entry in (
                "README-DELIVERY.txt",
                "manuscript.md",
                "slides.marp.md",
                "presenter-offline.html",
                "handout-print.html",
                "rehearsal-certificate.md",
                "provenance-audit.json",
                "offline-fallback/index.html",
                "offline-fallback/flow-cards.html",
                "offline-fallback/lsflow-fallback.html",
                "offline-fallback/wps-addon-fallback.html",
                "offline-fallback/doubao-window-fallback.html",
                "offline-fallback/manifest.json",
            ):
                self.assertIn(req_entry, names, f"Missing required ZIP entry: {req_entry}")
            png_entries = [n for n in names if n.startswith("offline-fallback/screenshots/") and n.endswith(".png")]
            self.assertGreaterEqual(len(png_entries), 6)

            # Verify embedded provenance JSON parses cleanly and HTMLs have zero CDN leaks
            prov_obj = json.loads(zf.read("provenance-audit.json").decode("utf-8"))
            self.assertGreaterEqual(prov_obj["total"], 13)
            self.assertEqual(_find_cdn_leaks(zf.read("presenter-offline.html").decode("utf-8")), [])
            self.assertEqual(_find_cdn_leaks(zf.read("handout-print.html").decode("utf-8")), [])

        # 2. CLI `export --format zip`
        with tempfile.TemporaryDirectory() as tmp:
            out_zip = Path(tmp) / "stage-bundle.zip"
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cli.main(
                    [
                        "export",
                        "--repo-root",
                        str(REPO_ROOT),
                        "--format",
                        "zip",
                        "--out",
                        str(out_zip),
                    ]
                )
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertEqual(payload["status"], "exported")
            self.assertEqual(payload["format"], "delivery-zip")
            self.assertTrue(out_zip.is_file())
            self.assertEqual(out_zip.stat().st_size, payload["bytes_written"])
            with zipfile.ZipFile(out_zip, "r") as zf:
                self.assertIsNone(zf.testzip())

    def test_live_http_export_handout_zip_and_manuscript_compare(self) -> None:
        manuscripts = roles_registry.discover_manuscripts(REPO_ROOT)
        std_id = next(m["id"] for m in manuscripts if m["path"] == "outputs/ai-history-lecture/讲座成稿.md")
        cq_id = next(
            m["id"] for m in manuscripts if m["path"] == "outputs/ai-history-lecture/讲座成稿_重庆赛课优化版.md"
        )

        # Direct Python compare_manuscripts
        diff_res = manuscript_diff.compare_manuscripts(REPO_ROOT, std_id, cq_id)
        self.assertEqual(diff_res["left"]["id"], std_id)
        self.assertEqual(diff_res["right"]["id"], cq_id)
        self.assertGreater(diff_res["left"]["char_count"], 1000)
        self.assertGreater(diff_res["right"]["char_count"], 1000)
        self.assertGreater(diff_res["summary"]["similarity_pct"], 0.0)
        self.assertLess(diff_res["summary"]["similarity_pct"], 100.0)
        self.assertLessEqual(len(diff_res["diff_lines"]), manuscript_diff.MAX_DIFF_LINES)
        self.assertIn("truncated", diff_res)

        server = create_server("127.0.0.1", 0, REPO_ROOT)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"

            # 1. GET /api/export/handout-html (HTML + JSON + 400 guards)
            with urlopen(f"{base}/api/export/handout-html", timeout=15) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                self.assertIn("attachment", resp.headers.get("Content-Disposition", ""))
                body = resp.read().decode("utf-8")
                self.assertEqual(_find_cdn_leaks(body), [])

            st_hj, hj = _http_json(f"{base}/api/export/handout-html?manuscript={cq_id}&format=json")
            self.assertEqual(st_hj, 200)
            self.assertEqual(hj["manuscript_id"], cq_id)
            self.assertGreaterEqual(hj["citation_count"], 5)

            with self.assertRaises(HTTPError) as ctx_bad_h:
                urlopen(f"{base}/api/export/handout-html?manuscript=../../etc/passwd", timeout=10)
            self.assertEqual(ctx_bad_h.exception.code, 400)

            # 2. GET /api/export/zip
            with urlopen(f"{base}/api/export/zip", timeout=20) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("Content-Type"), "application/zip")
                self.assertIn(
                    'filename="report-paper-delivery-bundle.zip"',
                    resp.headers.get("Content-Disposition", ""),
                )
                raw_zip = resp.read()
                with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as zf:
                    self.assertIsNone(zf.testzip())
                    self.assertIn("handout-print.html", zf.namelist())
                    self.assertIn("rehearsal-certificate.md", zf.namelist())

            # 3. GET /api/manuscripts/compare?left=<id>&right=<id>
            st_cmp, cmp_data = _http_json(f"{base}/api/manuscripts/compare?left={std_id}&right={cq_id}")
            self.assertEqual(st_cmp, 200)
            self.assertEqual(cmp_data["left"]["id"], std_id)
            self.assertEqual(cmp_data["right"]["id"], cq_id)
            self.assertIsInstance(cmp_data["summary"]["added_lines"], int)
            self.assertIsInstance(cmp_data["summary"]["removed_lines"], int)
            self.assertIsInstance(cmp_data["diff_lines"], list)
            self.assertTrue(
                all(
                    item["type"] in {"meta", "hunk", "add", "del", "ctx"}
                    for item in cmp_data["diff_lines"]
                )
            )

            # Missing params / traversal / non-existent IDs
            for bad_qs, expected_code in (
                ("", 400),
                (f"left={std_id}", 400),
                (f"left=../../etc/passwd&right={cq_id}", 400),
                (f"left={std_id}&right=nonexistent-id-xyz", 404),
            ):
                with self.assertRaises(HTTPError) as ctx_cmp:
                    urlopen(f"{base}/api/manuscripts/compare?{bad_qs}", timeout=10)
                self.assertEqual(ctx_cmp.exception.code, expected_code)

            # Ensure normal /api/manuscripts/<id> still works
            st_ms, ms_data = _http_json(f"{base}/api/manuscripts/{std_id}")
            self.assertEqual(st_ms, 200)
            self.assertEqual(ms_data["id"], std_id)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
