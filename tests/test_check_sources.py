"""Unit tests for tools/check_sources.py and repository sources.yaml provenance checks."""

from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK_SOURCES_PATH = REPO_ROOT / "tools" / "check_sources.py"


def _load_check_sources():
    spec = importlib.util.spec_from_file_location("check_sources", CHECK_SOURCES_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check_sources = _load_check_sources()


def _write_fixture(
    tmp: Path,
    sources: list[dict[str, Any]],
    audit_ids: list[str] | None = None,
) -> tuple[Path, Path]:
    used_file = tmp / "doc.md"
    used_file.write_text("# Demo\n", encoding="utf-8")
    manifest = tmp / "sources.yaml"
    manifest.write_text(
        json.dumps({"schema_version": 1, "sources": sources}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ids_to_link = audit_ids if audit_ids is not None else [s["id"] for s in sources if isinstance(s, dict) and "id" in s]
    audit = tmp / "audit.md"
    lines = ["# Audit", ""]
    if ids_to_link:
        joined = "、".join(f"`{sid}`" for sid in ids_to_link)
        lines.append(f"- 来源记录 ID：{joined}")
    audit.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest, audit


class TestCheckSources(unittest.TestCase):
    def test_repo_manifest_passes_with_expected_counts(self) -> None:
        summary = check_sources.check_manifest(
            REPO_ROOT / "sources.yaml",
            REPO_ROOT / "outputs" / "ai-history-lecture" / "来源与成稿审计.md",
            repo_root=REPO_ROOT,
        )
        self.assertTrue(summary["ok"], f"Unexpected errors: {summary['error_items']}")
        self.assertEqual(summary["errors"], 0)
        self.assertEqual(summary["total"], 13)
        self.assertEqual(summary["verified"], 11)
        self.assertEqual(summary["pending"], 2)
        self.assertEqual(summary["by_status"]["verified_primary_web"], 3)
        self.assertEqual(summary["by_status"]["verified_bibliographic"], 1)
        self.assertEqual(summary["by_status"]["verified_repo_snapshot"], 3)
        self.assertEqual(summary["by_status"]["verified_private_hash"], 4)
        self.assertEqual(summary["by_status"]["needs_verification"], 2)

    def test_cli_json_and_strict_exit_codes(self) -> None:
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            rc = check_sources.main(["--json"])
        self.assertEqual(rc, 0)
        self.assertEqual(stderr_buf.getvalue(), "")
        payload = json.loads(stdout_buf.getvalue())
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["total"], 13)
        self.assertEqual(payload["verified"], 11)
        self.assertEqual(payload["pending"], 2)
        self.assertEqual(payload["errors"], 0)

        strict_stdout = io.StringIO()
        strict_stderr = io.StringIO()
        with redirect_stdout(strict_stdout), redirect_stderr(strict_stderr):
            strict_rc = check_sources.main(["--strict", "--json"])
        self.assertEqual(strict_rc, 1)
        strict_payload = json.loads(strict_stdout.getvalue())
        self.assertFalse(strict_payload["ok"])
        self.assertTrue(strict_payload["strict"])

    def test_validates_all_four_new_verified_categories(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "web-source",
                    "title": "Public Primary Web",
                    "kind": "primary_web_source",
                    "status": "verified_primary_web",
                    "verification_scope": "public_web",
                    "locator": {"type": "url", "url": "https://example.org/doc"},
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Fact A"],
                    "boundary": "Primary web boundary.",
                    "used_in": ["doc.md"],
                },
                {
                    "id": "bib-source",
                    "title": "Published Book",
                    "kind": "book_citation",
                    "status": "verified_bibliographic",
                    "verification_scope": "published_bibliography",
                    "locator": {
                        "type": "bibliographic_reference",
                        "author": "梁启超",
                        "title": "李鸿章传",
                        "edition": "1989影印本",
                        "publisher": "中华书局",
                    },
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Book quote"],
                    "boundary": "Pagination varies by edition.",
                    "used_in": ["doc.md"],
                },
                {
                    "id": "repo-source",
                    "title": "Clean Repo Snapshot",
                    "kind": "external_repository",
                    "status": "verified_repo_snapshot",
                    "verification_scope": "external_repo_snapshot",
                    "locator": {
                        "type": "external_repository_snapshot",
                        "repository_alias": "demo/repo",
                        "url": "https://github.com/example/demo",
                        "paths": [{"path": "src/app.py", "lines": "1-10"}],
                    },
                    "revision": {
                        "commit": "a" * 40,
                        "retrieved_at": "2026-12-22",
                        "working_tree": "clean",
                    },
                    "claims": ["Verified code anchor"],
                    "boundary": "Verified at pinned commit only.",
                    "used_in": ["doc.md"],
                },
                {
                    "id": "private-hash-source",
                    "title": "Controlled Private Note",
                    "kind": "private_note",
                    "status": "verified_private_hash",
                    "verification_scope": "private_local_only",
                    "locator": {
                        "type": "local_private_file",
                        "filename": "note_2026.md",
                        "path": None,
                    },
                    "revision": {
                        "commit": None,
                        "sha256": "b" * 64,
                        "retrieved_at": "2026-12-22",
                        "working_tree": None,
                    },
                    "claims": ["Personal reflection"],
                    "boundary": "Private hash only; no text exposed.",
                    "used_in": ["doc.md"],
                },
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertTrue(summary["ok"], summary["error_items"])
            self.assertEqual(summary["verified"], 4)
            self.assertEqual(summary["pending"], 0)
            self.assertEqual(summary["errors"], 0)

    def test_rejects_dirty_repo_snapshot_and_missing_remote_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "dirty-repo",
                    "title": "Dirty Repo",
                    "kind": "external_repository",
                    "status": "verified_repo_snapshot",
                    "verification_scope": "external_repo_snapshot",
                    "locator": {
                        "type": "external_repository_snapshot",
                        "repository_alias": "demo/repo",
                        "url": None,
                        "paths": [{"path": "src/app.py"}],
                    },
                    "revision": {
                        "commit": "a" * 40,
                        "retrieved_at": "2026-12-22",
                        "working_tree": "dirty",
                    },
                    "claims": ["Claim"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            joined_errors = "\n".join(summary["error_items"])
            self.assertIn("HTTPS repository URL", joined_errors)
            self.assertIn("non-clean working tree", joined_errors)

    def test_rejects_workstation_path_leak_and_invalid_private_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "leaky-private-note",
                    "title": "Private Note Leak",
                    "kind": "private_note",
                    "status": "verified_private_hash",
                    "verification_scope": "private_local_only",
                    "locator": {
                        "type": "local_private_file",
                        "filename": "/Users/alice/notes/secret.md",
                        "path": "/Users/alice/notes/secret.md",
                    },
                    "revision": {
                        "commit": None,
                        "sha256": "not-a-valid-sha256",
                        "retrieved_at": "2026-12-22",
                        "working_tree": None,
                    },
                    "claims": ["Claim"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            joined_errors = "\n".join(summary["error_items"])
            self.assertIn("must not contain an absolute workstation path", joined_errors)
            self.assertIn("basename without directory segments", joined_errors)
            self.assertIn("must be null for verified_private_hash", joined_errors)
            self.assertIn("64-character lowercase hex SHA-256", joined_errors)

    def test_rejects_incomplete_bibliographic_record(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "bad-bib",
                    "title": "Incomplete Book",
                    "kind": "book_citation",
                    "status": "verified_bibliographic",
                    "verification_scope": "published_bibliography",
                    "locator": {
                        "type": "bibliographic_reference",
                        "author": "梁启超",
                        "title": "李鸿章传",
                        "edition": None,
                        "publisher": None,
                    },
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Quote"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            joined_errors = "\n".join(summary["error_items"])
            self.assertIn("locator.edition", joined_errors)
            self.assertIn("locator.publisher", joined_errors)

    def test_accepts_clean_at_release_tag_repo_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "tagged-repo",
                    "title": "Immutable Tagged Repo Snapshot",
                    "kind": "external_repository",
                    "status": "verified_repo_snapshot",
                    "verification_scope": "external_repo_snapshot",
                    "locator": {
                        "type": "external_repository_snapshot",
                        "repository_alias": "demo/tagged",
                        "url": "https://github.com/example/tagged",
                        "release_url": "https://github.com/example/tagged/releases/tag/v2.0.20",
                        "paths": [{"path": "src/main.cjs", "lines": "1-100"}],
                    },
                    "revision": {
                        "commit": "c" * 40,
                        "release_tag": "v2.0.20",
                        "tag_object": "d" * 40,
                        "retrieved_at": "2026-12-22",
                        "working_tree": "clean_at_release_tag",
                    },
                    "claims": ["Immutable tagged source anchor"],
                    "boundary": "Static release tag snapshot only.",
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertTrue(summary["ok"], summary["error_items"])
            self.assertEqual(summary["verified"], 1)
            self.assertEqual(summary["pending"], 0)
            self.assertEqual(summary["errors"], 0)

    def test_rejects_clean_at_release_tag_without_release_tag_or_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "bad-tagged-repo",
                    "title": "Missing Release Tag",
                    "kind": "external_repository",
                    "status": "verified_repo_snapshot",
                    "verification_scope": "external_repo_snapshot",
                    "locator": {
                        "type": "external_repository_snapshot",
                        "repository_alias": "demo/tagged",
                        "url": None,
                        "paths": [{"path": "src/main.cjs"}],
                    },
                    "revision": {
                        "commit": "c" * 40,
                        "release_tag": "",
                        "retrieved_at": "2026-12-22",
                        "working_tree": "clean_at_release_tag",
                    },
                    "claims": ["Claim"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                },
                {
                    "id": "dirty-tracked-repo",
                    "title": "Dirty Tracked Repo",
                    "kind": "external_repository",
                    "status": "verified_repo_snapshot",
                    "verification_scope": "external_repo_snapshot",
                    "locator": {
                        "type": "external_repository_snapshot",
                        "repository_alias": "demo/dirty",
                        "url": "https://github.com/example/dirty",
                        "paths": [{"path": "src/main.cjs"}],
                    },
                    "revision": {
                        "commit": "e" * 40,
                        "release_tag": "v1.0.0",
                        "retrieved_at": "2026-12-22",
                        "working_tree": "dirty_tracked",
                    },
                    "claims": ["Claim"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                },
            ]
            manifest, audit = _write_fixture(tmp, sources)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            joined_errors = "\n".join(summary["error_items"])
            self.assertIn("HTTPS repository URL", joined_errors)
            self.assertIn("revision.release_tag", joined_errors)
            self.assertIn("non-clean working tree", joined_errors)


if __name__ == "__main__":
    unittest.main()
