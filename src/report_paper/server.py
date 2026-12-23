"""Zero-dependency HTTP REST API & static web server for Report Paper Studio."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from report_paper import __version__
from report_paper.audit_engine import (
    audit_budget,
    audit_code_baseline,
    audit_sources,
    build_overview,
    get_git_commit_sha,
    run_full_audit,
)
from report_paper.corpus_search import DEFAULT_SEARCH_LIMIT, search_internal_corpus
from report_paper.exporter import (
    build_presenter_bundle,
    export_delivery_zip,
    export_handout_html,
    export_offline_presenter_html,
)
from report_paper.manuscript_diff import compare_manuscripts
from report_paper.pipeline import (
    delete_project,
    export_project,
    generate_project,
    get_project,
    list_projects,
    review_project_stage,
    update_project,
)
from report_paper.pm_report import build_pm_report
from report_paper.quality_scorer import evaluate_quality
from report_paper.rehearsal_service import audit_rehearsal, build_rehearsal_certificate
from report_paper.roles_registry import (
    discover_manuscripts,
    discover_roles,
    get_manuscript_by_id,
    is_safe_identifier,
)
from report_paper.storage import (
    append_rehearsal_log,
    delete_rehearsal_log,
    estimate_speaking_time,
    load_rehearsal_logs,
    load_source_verifications,
    save_source_verification,
)
from report_paper.story_bank import create_story, delete_story, list_stories
from report_paper.text_master_linter import lint_text
from report_paper.verify_all import run_verify_all

MAX_POST_BODY_BYTES = 1_048_576  # 1 MiB

MIME_OVERRIDES: dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
}

FALLBACK_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {".html", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".json", ".css", ".js"}
)

FALLBACK_INDEX_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>讲座报告书写助手 · Report Paper Studio</title>
</head>
<body>
  <main style="font-family: system-ui, sans-serif; max-width: 720px; margin: 3rem auto; padding: 0 1rem;">
    <h1>讲座报告书写助手 · Report Paper Studio</h1>
    <p>后端 API 服务已运行。前端静态资源目录 <code>web/</code> 尚未包含 <code>index.html</code>。</p>
    <ul>
      <li><a href="/api/health">/api/health</a></li>
      <li><a href="/api/overview">/api/overview</a></li>
      <li><a href="/api/roles">/api/roles</a></li>
      <li><a href="/api/manuscripts">/api/manuscripts</a></li>
      <li><a href="/api/audit/budget">/api/audit/budget</a></li>
      <li><a href="/api/audit/sources">/api/audit/sources</a></li>
      <li><a href="/api/audit/quality">/api/audit/quality</a></li>
      <li><a href="/api/rehearsal">/api/rehearsal</a></li>
      <li><a href="/api/projects">/api/projects</a></li>
      <li><a href="/api/export/bundle">/api/export/bundle</a></li>
      <li><a href="/api/export/presenter-html">/api/export/presenter-html</a></li>
      <li><a href="/api/export/handout-html">/api/export/handout-html</a></li>
      <li><a href="/api/export/zip">/api/export/zip</a></li>
      <li><a href="/api/rehearsal/certificate">/api/rehearsal/certificate</a></li>
      <li><a href="/api/stories">/api/stories</a></li>
      <li><a href="/api/verify-all">/api/verify-all</a></li>
    </ul>
  </main>
</body>
</html>
"""


class StudioHTTPServer(ThreadingHTTPServer):
    """Threaded HTTP server carrying repository root configuration."""

    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 128

    def __init__(self, server_address: tuple[str, int], repo_root: Path) -> None:
        self.repo_root = repo_root.resolve()
        super().__init__(server_address, StudioRequestHandler)


class StudioRequestHandler(BaseHTTPRequestHandler):
    """HTTP request handler serving `/api/*` JSON and `<repo_root>/web/` static files."""

    server: StudioHTTPServer  # type: ignore[assignment]

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        # Keep server stdout/stderr clean during CLI/tests unless explicitly overridden.
        return

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Accept")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(
        self,
        body: bytes,
        content_type: str,
        status: int = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        if extra_headers:
            for key, value in extra_headers.items():
                self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            return {}
        try:
            length = int(length_header)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header") from exc
        if length < 0 or length > MAX_POST_BODY_BYTES:
            raise ValueError("Request body size out of allowed bounds")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Invalid JSON payload: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        raw_path = parsed.path

        if raw_path.startswith("/api/") or raw_path == "/api":
            self._handle_api_get(raw_path, parsed.query)
            return

        if raw_path == "/fallback" or raw_path.startswith("/fallback/"):
            self._handle_fallback_get(raw_path)
            return

        self._handle_static_get(raw_path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        raw_path = parsed.path

        if raw_path == "/api/projects/generate":
            try:
                payload = self._read_json_body()
                project = generate_project(self.server.repo_root, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self._send_json({"status": "created", "project": project}, status=HTTPStatus.CREATED)
            return

        if raw_path == "/api/audit/run":
            result = run_full_audit(self.server.repo_root)
            self._send_json(result, status=HTTPStatus.OK)
            return

        if raw_path == "/api/tools/estimate-time":
            try:
                payload = self._read_json_body()
                result = estimate_speaking_time(payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(result, status=HTTPStatus.OK)
            return

        if raw_path == "/api/tools/lint-text":
            try:
                payload = self._read_json_body()
                raw_text = payload.get("text")
                raw_mode = payload.get("mode")
                mode = "lecture_spoken" if raw_mode is None else raw_mode
                result = lint_text(raw_text, mode=mode)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(result, status=HTTPStatus.OK)
            return

        if raw_path == "/api/stories":
            try:
                payload = self._read_json_body()
                story = create_story(self.server.repo_root, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self._send_json({"status": "created", "story": story}, status=HTTPStatus.CREATED)
            return

        if raw_path == "/api/rehearsal/logs":
            try:
                payload = self._read_json_body()
                entry, total_logs = append_rehearsal_log(self.server.repo_root, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self._send_json(
                {"status": "logged", "entry": entry, "total_logs": total_logs},
                status=HTTPStatus.CREATED,
            )
            return

        if raw_path == "/api/audit/sources/note":
            try:
                payload = self._read_json_body()
                source_id, record = save_source_verification(self.server.repo_root, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            self._send_json(
                {"status": "saved", "source_id": source_id, "record": record},
                status=HTTPStatus.OK,
            )
            return

        if raw_path.startswith("/api/projects/") and raw_path.endswith("/stage-review"):
            rest = raw_path[len("/api/projects/") :]
            encoded_id = rest[: -len("/stage-review")]
            project_id = unquote(encoded_id)
            if not is_safe_identifier(project_id):
                self._send_json({"error": "Invalid project identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                payload = self._read_json_body()
                reviewed = review_project_stage(self.server.repo_root, project_id, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            if reviewed is None:
                self._send_json({"error": f"Project not found: {project_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json({"status": "reviewed", "project": reviewed}, status=HTTPStatus.OK)
            return

        self._send_json({"error": f"Unknown API endpoint: {raw_path}"}, status=HTTPStatus.NOT_FOUND)

    def do_PUT(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        raw_path = parsed.path

        if raw_path.startswith("/api/stories/"):
            encoded_id = raw_path[len("/api/stories/") :]
            story_id = unquote(encoded_id)
            if not is_safe_identifier(story_id):
                self._send_json({"error": "Invalid story identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                deleted, total = delete_story(self.server.repo_root, story_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if not deleted:
                self._send_json({"error": f"Story not found: {story_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(
                {"status": "deleted", "id": story_id, "total": total},
                status=HTTPStatus.OK,
            )
            return

        if raw_path.startswith("/api/projects/"):
            encoded_id = raw_path[len("/api/projects/") :]
            project_id = unquote(encoded_id)
            if not is_safe_identifier(project_id):
                self._send_json({"error": "Invalid project identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                payload = self._read_json_body()
                updated = update_project(self.server.repo_root, project_id, payload)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except Exception as exc:  # pragma: no cover - defensive guard
                self._send_json({"error": f"Internal error: {exc}"}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
                return
            if updated is None:
                self._send_json({"error": f"Project not found: {project_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json({"status": "updated", "project": updated}, status=HTTPStatus.OK)
            return

        self._send_json({"error": f"Unknown API endpoint: {raw_path}"}, status=HTTPStatus.NOT_FOUND)

    def do_DELETE(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        raw_path = parsed.path

        if raw_path.startswith("/api/rehearsal/logs/"):
            encoded_id = raw_path[len("/api/rehearsal/logs/") :]
            log_id = unquote(encoded_id)
            if not is_safe_identifier(log_id):
                self._send_json({"error": "Invalid rehearsal log identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                deleted, total_logs = delete_rehearsal_log(self.server.repo_root, log_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if not deleted:
                self._send_json({"error": f"Rehearsal log not found: {log_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(
                {"status": "deleted", "id": log_id, "total_logs": total_logs},
                status=HTTPStatus.OK,
            )
            return

        if raw_path.startswith("/api/stories/"):
            encoded_id = raw_path[len("/api/stories/") :]
            story_id = unquote(encoded_id)
            if not is_safe_identifier(story_id):
                self._send_json({"error": "Invalid story identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                deleted, total = delete_story(self.server.repo_root, story_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if not deleted:
                self._send_json({"error": f"Story not found: {story_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(
                {"status": "deleted", "id": story_id, "total": total},
                status=HTTPStatus.OK,
            )
            return

        if raw_path.startswith("/api/projects/"):
            encoded_id = raw_path[len("/api/projects/") :]
            project_id = unquote(encoded_id)
            if not is_safe_identifier(project_id):
                self._send_json({"error": "Invalid project identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                deleted = delete_project(self.server.repo_root, project_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if not deleted:
                self._send_json({"error": f"Project not found: {project_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json({"status": "deleted", "id": project_id}, status=HTTPStatus.OK)
            return

        self._send_json({"error": f"Unknown API endpoint: {raw_path}"}, status=HTTPStatus.NOT_FOUND)

    def _handle_api_get(self, raw_path: str, raw_query: str = "") -> None:
        root = self.server.repo_root
        query = parse_qs(raw_query, keep_blank_values=False)

        if raw_path == "/api/health":
            self._send_json(
                {
                    "status": "ok",
                    "version": __version__,
                    "repo_root": str(root),
                    "commit_sha": get_git_commit_sha(root),
                }
            )
            return

        if raw_path == "/api/overview":
            self._send_json(build_overview(root))
            return

        if raw_path == "/api/roles":
            self._send_json({"roles": discover_roles(root)})
            return

        if raw_path == "/api/manuscripts":
            self._send_json({"manuscripts": discover_manuscripts(root)})
            return

        if raw_path == "/api/manuscripts/compare":
            left_param = (query.get("left") or [""])[0]
            right_param = (query.get("right") or [""])[0]
            left_id = unquote(left_param).strip()
            right_id = unquote(right_param).strip()
            if not is_safe_identifier(left_id) or not is_safe_identifier(right_id):
                self._send_json(
                    {"error": "Query parameters 'left' and 'right' must be valid manuscript identifiers"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                diff_result = compare_manuscripts(root, left_id, right_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(diff_result)
            return

        if raw_path.startswith("/api/manuscripts/"):
            encoded_id = raw_path[len("/api/manuscripts/") :]
            manuscript_id = unquote(encoded_id)
            if not is_safe_identifier(manuscript_id):
                self._send_json(
                    {"error": "Invalid manuscript identifier"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                detail = get_manuscript_by_id(root, manuscript_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if detail is None:
                self._send_json(
                    {"error": f"Manuscript not found: {manuscript_id}"},
                    status=HTTPStatus.NOT_FOUND,
                )
                return
            self._send_json(detail)
            return

        if raw_path == "/api/audit/budget":
            self._send_json(audit_budget(root))
            return

        if raw_path == "/api/audit/sources":
            self._send_json(audit_sources(root))
            return

        if raw_path == "/api/audit/sources/notes":
            self._send_json({"notes": load_source_verifications(root)})
            return

        if raw_path == "/api/audit/quality":
            self._send_json(evaluate_quality(root))
            return

        if raw_path == "/api/audit/baseline":
            self._send_json(audit_code_baseline(root))
            return

        if raw_path == "/api/pm/report":
            self._send_json(build_pm_report(root))
            return

        if raw_path == "/api/verify-all":
            self._send_json(run_verify_all(root))
            return

        if raw_path == "/api/stories":
            q_val = (query.get("q") or [""])[0]
            tag_val = (query.get("tag") or [""])[0]
            self._send_json(list_stories(root, q=q_val, tag=tag_val))
            return

        if raw_path == "/api/corpus/search":
            q_val = (query.get("q") or [""])[0]
            limit_raw = (query.get("limit") or [None])[0]
            limit_val = DEFAULT_SEARCH_LIMIT
            if limit_raw is not None:
                try:
                    limit_val = int(limit_raw)
                except ValueError:
                    self._send_json(
                        {"error": "Query parameter 'limit' must be an integer"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
            try:
                results = search_internal_corpus(root, q_val, limit=limit_val)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(results)
            return

        if raw_path == "/api/rehearsal":
            self._send_json(audit_rehearsal(root))
            return

        if raw_path == "/api/rehearsal/logs":
            logs = load_rehearsal_logs(root)
            self._send_json({"logs": logs, "total_logs": len(logs)})
            return

        if raw_path == "/api/rehearsal/certificate":
            fmt = ((query.get("format") or ["markdown"])[0]).strip().lower()
            if fmt not in {"markdown", "json"}:
                self._send_json(
                    {"error": "Query parameter 'format' must be 'markdown' or 'json'"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            cert = build_rehearsal_certificate(root)
            if fmt == "json":
                self._send_json(cert)
                return
            self._send_bytes(
                cert["markdown"].encode("utf-8"),
                "text/markdown; charset=utf-8",
                extra_headers={
                    "Content-Disposition": 'attachment; filename="rehearsal-certificate.md"',
                    "Cache-Control": "no-store",
                },
            )
            return

        if raw_path == "/api/projects":
            self._send_json({"projects": list_projects(root)})
            return

        if raw_path.startswith("/api/stories/"):
            encoded_id = raw_path[len("/api/stories/") :]
            story_id = unquote(encoded_id)
            if not is_safe_identifier(story_id):
                self._send_json({"error": "Invalid story identifier"}, status=HTTPStatus.BAD_REQUEST)
                return
            try:
                deleted, total = delete_story(self.server.repo_root, story_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if not deleted:
                self._send_json({"error": f"Story not found: {story_id}"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(
                {"status": "deleted", "id": story_id, "total": total},
                status=HTTPStatus.OK,
            )
            return

        if raw_path.startswith("/api/projects/"):
            rest = raw_path[len("/api/projects/") :]
            if rest.endswith("/export"):
                encoded_id = rest[: -len("/export")]
                project_id = unquote(encoded_id)
                if not is_safe_identifier(project_id):
                    self._send_json(
                        {"error": "Invalid project identifier"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                fmt = ((query.get("format") or ["markdown"])[0]).strip().lower()
                try:
                    exported = export_project(root, project_id, fmt=fmt)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                    return
                if exported is None:
                    self._send_json(
                        {"error": f"Project not found: {project_id}"},
                        status=HTTPStatus.NOT_FOUND,
                    )
                    return
                filename, content = exported
                self._send_bytes(
                    content.encode("utf-8"),
                    "text/markdown; charset=utf-8",
                    extra_headers={
                        "Content-Disposition": f'attachment; filename="{filename}"',
                        "Cache-Control": "no-store",
                    },
                )
                return

            project_id = unquote(rest)
            if not is_safe_identifier(project_id):
                self._send_json(
                    {"error": "Invalid project identifier"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return
            try:
                project = get_project(root, project_id)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if project is None:
                self._send_json(
                    {"error": f"Project not found: {project_id}"},
                    status=HTTPStatus.NOT_FOUND,
                )
                return
            self._send_json({"project": project})
            return

        if raw_path == "/api/export/bundle":
            manuscript_param = (query.get("manuscript") or [None])[0]
            if manuscript_param is not None:
                manuscript_param = unquote(manuscript_param).strip()
                if not is_safe_identifier(manuscript_param):
                    self._send_json(
                        {"error": "Invalid manuscript identifier"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            target_min_raw = (query.get("target_minutes") or [None])[0]
            target_minutes = 150
            if target_min_raw is not None:
                try:
                    target_minutes = int(target_min_raw)
                except ValueError:
                    self._send_json(
                        {"error": "Query parameter 'target_minutes' must be an integer"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                if target_minutes < 15 or target_minutes > 480:
                    self._send_json(
                        {"error": "Query parameter 'target_minutes' must be between 15 and 480"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            fmt = ((query.get("format") or ["json"])[0]).strip().lower()
            if fmt not in {"json", "markdown"}:
                self._send_json(
                    {"error": "Query parameter 'format' must be 'json' or 'markdown'"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return

            try:
                bundle = build_presenter_bundle(
                    root,
                    manuscript=manuscript_param,
                    target_minutes=target_minutes,
                )
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if fmt == "markdown":
                self._send_bytes(
                    bundle["markdown"].encode("utf-8"),
                    "text/markdown; charset=utf-8",
                )
                return
            self._send_json(bundle)
            return

        if raw_path == "/api/export/presenter-html":
            manuscript_param = (query.get("manuscript") or [None])[0]
            if manuscript_param is not None:
                manuscript_param = unquote(manuscript_param).strip()
                if not is_safe_identifier(manuscript_param):
                    self._send_json(
                        {"error": "Invalid manuscript identifier"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            target_min_raw = (query.get("target_minutes") or [None])[0]
            target_minutes = 150
            if target_min_raw is not None:
                try:
                    target_minutes = int(target_min_raw)
                except ValueError:
                    self._send_json(
                        {"error": "Query parameter 'target_minutes' must be an integer"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return
                if target_minutes < 15 or target_minutes > 480:
                    self._send_json(
                        {"error": "Query parameter 'target_minutes' must be between 15 and 480"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            fmt = ((query.get("format") or ["html"])[0]).strip().lower()
            if fmt not in {"html", "json"}:
                self._send_json(
                    {"error": "Query parameter 'format' must be 'html' or 'json'"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return

            try:
                exported = export_offline_presenter_html(
                    root,
                    manuscript_id=manuscript_param,
                    target_minutes=target_minutes,
                )
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if fmt == "json":
                self._send_json(exported)
                return

            self._send_bytes(
                exported["html"].encode("utf-8"),
                "text/html; charset=utf-8",
                extra_headers={
                    "Content-Disposition": f'attachment; filename="{exported["filename"]}"',
                    "Cache-Control": "no-store",
                },
            )
            return

        if raw_path == "/api/export/handout-html":
            manuscript_param = (query.get("manuscript") or [None])[0]
            if manuscript_param is not None:
                manuscript_param = unquote(manuscript_param).strip()
                if not is_safe_identifier(manuscript_param):
                    self._send_json(
                        {"error": "Invalid manuscript identifier"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            fmt = ((query.get("format") or ["html"])[0]).strip().lower()
            if fmt not in {"html", "json"}:
                self._send_json(
                    {"error": "Query parameter 'format' must be 'html' or 'json'"},
                    status=HTTPStatus.BAD_REQUEST,
                )
                return

            try:
                exported = export_handout_html(root, manuscript_id=manuscript_param)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            if fmt == "json":
                self._send_json(exported)
                return

            self._send_bytes(
                exported["html"].encode("utf-8"),
                "text/html; charset=utf-8",
                extra_headers={
                    "Content-Disposition": f'attachment; filename="{exported["filename"]}"',
                    "Cache-Control": "no-store",
                },
            )
            return

        if raw_path == "/api/export/zip":
            manuscript_param = (query.get("manuscript") or [None])[0]
            if manuscript_param is not None:
                manuscript_param = unquote(manuscript_param).strip()
                if not is_safe_identifier(manuscript_param):
                    self._send_json(
                        {"error": "Invalid manuscript identifier"},
                        status=HTTPStatus.BAD_REQUEST,
                    )
                    return

            try:
                exported = export_delivery_zip(root, manuscript_id=manuscript_param)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.NOT_FOUND)
                return
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return

            self._send_bytes(
                exported["zip_bytes"],
                "application/zip",
                extra_headers={
                    "Content-Disposition": f'attachment; filename="{exported["filename"]}"',
                    "Cache-Control": "no-store",
                },
            )
            return

        self._send_json({"error": f"Unknown API endpoint: {raw_path}"}, status=HTTPStatus.NOT_FOUND)

    def _handle_fallback_get(self, raw_path: str) -> None:
        decoded_path = unquote(raw_path)
        if "\x00" in decoded_path or "\\" in decoded_path:
            self._send_json({"error": "Invalid fallback file path"}, status=HTTPStatus.BAD_REQUEST)
            return

        sub_path = decoded_path[len("/fallback") :]
        parts = [part for part in sub_path.split("/") if part]
        if any(part == ".." for part in parts):
            self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
            return
        if any(part.startswith(".") for part in parts):
            self._send_json({"error": "Hidden fallback paths are not allowed"}, status=HTTPStatus.BAD_REQUEST)
            return

        fallback_dir = (
            self.server.repo_root / "outputs" / "ai-history-lecture" / "offline-fallback"
        ).resolve()
        if not fallback_dir.is_dir():
            self._send_json(
                {"error": "Offline fallback bundle directory not found"},
                status=HTTPStatus.NOT_FOUND,
            )
            return

        rel_path = "index.html" if not parts else "/".join(parts)
        candidate = (fallback_dir / rel_path).resolve()
        if not candidate.is_relative_to(fallback_dir):
            self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
            return

        if candidate.is_dir():
            candidate = (candidate / "index.html").resolve()
            if not candidate.is_relative_to(fallback_dir):
                self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
                return

        if not candidate.is_file():
            self._send_json(
                {"error": f"Offline fallback asset not found: {decoded_path}"},
                status=HTTPStatus.NOT_FOUND,
            )
            return

        suffix = candidate.suffix.lower()
        if suffix not in FALLBACK_ALLOWED_EXTENSIONS:
            self._send_json(
                {"error": f"Disallowed fallback file extension: {suffix or '(none)'}"},
                status=HTTPStatus.BAD_REQUEST,
            )
            return

        content_type = MIME_OVERRIDES.get(suffix)
        if not content_type:
            guessed, _ = mimetypes.guess_type(str(candidate))
            content_type = guessed or "application/octet-stream"

        self._send_bytes(candidate.read_bytes(), content_type)

    def _handle_static_get(self, raw_path: str) -> None:
        decoded_path = unquote(raw_path)
        if "\x00" in decoded_path or "\\" in decoded_path:
            self._send_json({"error": "Invalid static file path"}, status=HTTPStatus.BAD_REQUEST)
            return

        # Explicitly reject raw traversal or hidden segments before resolution.
        parts = [part for part in decoded_path.split("/") if part]
        if any(part == ".." or part.startswith(".") for part in parts):
            self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
            return

        web_dir = (self.server.repo_root / "web").resolve()
        rel_path = "index.html" if not parts else "/".join(parts)

        if not web_dir.is_dir():
            if rel_path == "index.html":
                self._send_bytes(FALLBACK_INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._send_json({"error": "Static asset not found"}, status=HTTPStatus.NOT_FOUND)
            return

        candidate = (web_dir / rel_path).resolve()
        if not candidate.is_relative_to(web_dir):
            self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
            return

        if candidate.is_dir():
            candidate = (candidate / "index.html").resolve()
            if not candidate.is_relative_to(web_dir):
                self._send_json({"error": "Path traversal is not allowed"}, status=HTTPStatus.FORBIDDEN)
                return

        if not candidate.is_file():
            if rel_path == "index.html":
                self._send_bytes(FALLBACK_INDEX_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            self._send_json({"error": f"Static asset not found: {decoded_path}"}, status=HTTPStatus.NOT_FOUND)
            return

        suffix = candidate.suffix.lower()
        content_type = MIME_OVERRIDES.get(suffix)
        if not content_type:
            guessed, _ = mimetypes.guess_type(str(candidate))
            content_type = guessed or "application/octet-stream"

        self._send_bytes(candidate.read_bytes(), content_type)


def create_server(host: str, port: int, repo_root: Path) -> StudioHTTPServer:
    """Create a configured StudioHTTPServer instance (supports port=0 for tests)."""
    return StudioHTTPServer((host, port), repo_root=repo_root)
