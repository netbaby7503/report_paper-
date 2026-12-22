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


def _with_default_boundaries(source: dict[str, Any]) -> dict[str, Any]:
    """Ensure test fixture records include explicit can_prove/cannot_prove unless overridden."""
    record = dict(source)
    record.setdefault("can_prove", ["Scoped claim verified by primary locator."])
    record.setdefault("cannot_prove", ["Does not generalize beyond the stated evidence scope."])
    return record


def _write_fixture(
    tmp: Path,
    sources: list[dict[str, Any]],
    *,
    doc_content: str | None = None,
    extra_files: dict[str, str] | None = None,
    audit_ids: list[str] | None = None,
    add_default_boundaries: bool = True,
) -> tuple[Path, Path]:
    prepared = [
        _with_default_boundaries(s) if (add_default_boundaries and isinstance(s, dict)) else s
        for s in sources
    ]
    source_ids = [s["id"] for s in prepared if isinstance(s, dict) and isinstance(s.get("id"), str)]

    if doc_content is None:
        doc_lines = ["# Demo Manuscript", ""]
        for sid in source_ids:
            doc_lines.append(f"Verified claim for {sid}. <!-- source_id: {sid} -->")
        doc_content = "\n".join(doc_lines) + "\n"

    used_file = tmp / "doc.md"
    used_file.write_text(doc_content, encoding="utf-8")

    if extra_files:
        for rel_path, content in extra_files.items():
            target = tmp / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    manifest = tmp / "sources.yaml"
    manifest.write_text(
        json.dumps({"schema_version": 1, "sources": prepared}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    ids_to_link = audit_ids if audit_ids is not None else source_ids
    audit = tmp / "audit.md"
    lines = ["# Audit", ""]
    if ids_to_link:
        joined = "、".join(f"`{sid}`" for sid in ids_to_link)
        lines.append(f"- 来源记录 ID：{joined}")
    audit.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest, audit


def _run_cli(argv: list[str]) -> tuple[int, str, str]:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        rc = check_sources.main(argv)
    return rc, stdout_buf.getvalue(), stderr_buf.getvalue()


def _build_all_five_verified_sources() -> list[dict[str, Any]]:
    return [
        {
            "id": "web-source",
            "title": "Public Primary Web",
            "kind": "primary_web_source",
            "status": "verified_primary_web",
            "verification_scope": "public_web",
            "locator": {"type": "url", "url": "https://example.org/home/doc"},
            "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
            "claims": ["Fact A from NARA timeline"],
            "boundary": "Primary web boundary.",
            "can_prove": ["Exact dates listed on the official timeline page."],
            "cannot_prove": ["Unattributed commentary outside the official timeline."],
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
            "claims": ["Book quote from chapter 1"],
            "boundary": "Pagination varies by edition.",
            "can_prove": "Chapter-level attribution of Liang Qichao's appraisal.",
            "cannot_prove": "Exact page numbers across unverified printings.",
            "used_in": ["doc.md"],
        },
        {
            "id": "repo-source-clean",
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
            "claims": ["Verified code anchor at clean HEAD"],
            "boundary": "Verified at pinned commit only.",
            "can_prove": ["Implementation exists at commit aaaa..."],
            "cannot_prove": ["Live production uptime or SLA."],
            "used_in": ["doc.md"],
        },
        {
            "id": "repo-source-tagged",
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
            "can_prove": ["Source files match immutable tag v2.0.20."],
            "cannot_prove": ["On-site classroom projector behavior without rehearsal."],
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
            "can_prove": ["Author's dated private note matches the recorded SHA-256 digest."],
            "cannot_prove": ["Large-sample empirical statistics across schools."],
            "used_in": ["doc.md"],
        },
        {
            "id": "author-framing-source",
            "title": "De-attributed Author Analytical Framing",
            "kind": "author_analytical_framing",
            "status": "verified_author_framing",
            "verification_scope": "author_analytical_framing",
            "locator": {
                "type": "author_framing",
                "url": None,
            },
            "revision": {
                "commit": None,
                "retrieved_at": "2026-12-22",
                "working_tree": None,
            },
            "claims": ["Four-question framing reflects author's pedagogical synthesis"],
            "boundary": "Explicitly de-attributed analytical framing by the lecturer.",
            "can_prove": ["Lecturer's own analytical taxonomy of classroom AI challenges."],
            "cannot_prove": ["Official consensus or agenda of any external conference."],
            "used_in": ["doc.md"],
        },
    ]


class TestCheckSources(unittest.TestCase):
    def test_all_five_verified_statuses_pass_strict_and_issue_9_ready(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = _build_all_five_verified_sources()
            # Exercise all supported inline reference styles, including multi-ID HTML comments,
            # [ref: ...], [source_id: ...], and backtick references, plus an HTTPS URL with /home/.
            doc_content = "\n".join(
                [
                    "# Verified Lecture Draft",
                    "",
                    "Official timeline and book framing. <!-- SOURCE_ID: web-source, bib-source -->",
                    "Reference link https://example.org/home/archive should not trigger path leak.",
                    "Clean commit anchor [ref: repo-source-clean] and tagged snapshot [source_id: repo-source-tagged].",
                    "Private note reflection via backtick `private-hash-source`.",
                    "Author framing statement. <!-- source_id: author-framing-source -->",
                ]
            ) + "\n"
            manifest, audit = _write_fixture(
                tmp,
                sources,
                doc_content=doc_content,
                add_default_boundaries=False,
            )

            rc, stdout, stderr = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--strict", "--json"]
            )
            self.assertEqual(rc, 0, f"Expected exit 0, stderr={stderr}, stdout={stdout}")
            self.assertEqual(stderr, "")
            payload = json.loads(stdout)
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["strict"])
            self.assertTrue(payload["strict_ok"])
            self.assertEqual(payload["total"], 6)
            self.assertEqual(payload["verified"], 6)
            self.assertEqual(payload["pending"], 0)
            self.assertEqual(payload["errors"], 0)
            self.assertEqual(payload["by_status"]["verified_primary_web"], 1)
            self.assertEqual(payload["by_status"]["verified_bibliographic"], 1)
            self.assertEqual(payload["by_status"]["verified_repo_snapshot"], 2)
            self.assertEqual(payload["by_status"]["verified_private_hash"], 1)
            self.assertEqual(payload["by_status"]["verified_author_framing"], 1)
            self.assertEqual(payload["reference_checks"]["files_scanned"], 1)
            self.assertEqual(payload["reference_checks"]["total_inline_refs"], 5)
            self.assertEqual(payload["reference_checks"]["dangling_refs"], [])
            self.assertEqual(payload["reference_checks"]["missing_backrefs"], [])
            self.assertEqual(payload["reference_checks"]["path_leaks"], [])
            self.assertEqual(
                payload["issue_9_criteria"],
                {
                    "claims_traceable": True,
                    "locators_verifiable": True,
                    "boundaries_explicit": True,
                    "broken_refs_fail": True,
                },
            )
            self.assertEqual(payload["issue_9_criteria_passed"], 4)
            self.assertEqual(payload["issue_9_criteria_total"], 4)
            self.assertTrue(payload["issue_9_ready"])

    def test_dangling_inline_citation_fails_with_exact_file_line_id_and_claim(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [_build_all_five_verified_sources()[0]]
            doc_content = "\n".join(
                [
                    "# Manuscript",
                    "",
                    "Valid claim from primary timeline. <!-- source_id: web-source -->",
                    "Fabricated claim about an unverified workshop statistic. <!-- source_id: fake-id -->",
                    "Another claim on line 5.",
                    "<!-- source_id: fake-next-line -->",
                    "Bracket dangling ref on line 7. [ref: ghost-ref-id]",
                ]
            ) + "\n"
            manifest, audit = _write_fixture(tmp, sources, doc_content=doc_content)

            rc, stdout, stderr = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--json"]
            )
            self.assertNotEqual(rc, 0)
            self.assertEqual(stderr, "")
            payload = json.loads(stdout)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["strict_ok"])
            self.assertFalse(payload["issue_9_ready"])
            self.assertFalse(payload["issue_9_criteria"]["claims_traceable"])
            self.assertFalse(payload["issue_9_criteria"]["broken_refs_fail"])

            dangling = payload["reference_checks"]["dangling_refs"]
            self.assertEqual(len(dangling), 3)

            first = dangling[0]
            self.assertEqual(first["file"], "doc.md")
            self.assertEqual(first["line"], 4)
            self.assertEqual(first["source_id"], "fake-id")
            self.assertIn("Fabricated claim about an unverified workshop statistic.", first["claim_context"])

            second = dangling[1]
            self.assertEqual(second["file"], "doc.md")
            self.assertEqual(second["line"], 6)
            self.assertEqual(second["source_id"], "fake-next-line")
            self.assertIn("Another claim on line 5.", second["claim_context"])

            third = dangling[2]
            self.assertEqual(third["file"], "doc.md")
            self.assertEqual(third["line"], 7)
            self.assertEqual(third["source_id"], "ghost-ref-id")

            joined_errors = "\n".join(payload["error_messages"])
            self.assertIn("doc.md:4", joined_errors)
            self.assertIn("fake-id", joined_errors)
            self.assertIn("Fabricated claim about an unverified workshop statistic.", joined_errors)

    def test_scans_top_level_ai_history_lecture_markdown_for_dangling_refs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [_build_all_five_verified_sources()[0]]
            manifest, audit = _write_fixture(
                tmp,
                sources,
                extra_files={
                    "outputs/ai-history-lecture/bonus_draft.md": (
                        "# Bonus Draft\n\n"
                        "Extra claim with broken reference. <!-- source_id: unknown-bonus-id -->\n"
                    )
                },
            )
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            self.assertEqual(summary["reference_checks"]["files_scanned"], 2)
            dangling = summary["reference_checks"]["dangling_refs"]
            self.assertEqual(len(dangling), 1)
            self.assertEqual(dangling[0]["file"], "outputs/ai-history-lecture/bonus_draft.md")
            self.assertEqual(dangling[0]["line"], 3)
            self.assertEqual(dangling[0]["source_id"], "unknown-bonus-id")
            self.assertIn("Extra claim with broken reference.", dangling[0]["claim_context"])

    def test_missing_back_reference_in_used_in_file_fails_naming_file_id_and_claims(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "uncited-web-source",
                    "title": "Public Web Source",
                    "kind": "primary_web_source",
                    "status": "verified_primary_web",
                    "verification_scope": "public_web",
                    "locator": {"type": "url", "url": "https://example.org/fact"},
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Specific claim that must be cited in doc.md"],
                    "boundary": "Primary web boundary.",
                    "can_prove": ["Verified fact on page."],
                    "cannot_prove": ["External extrapolations."],
                    "used_in": ["doc.md"],
                }
            ]
            # doc.md exists but omits any reference to uncited-web-source.
            manifest, audit = _write_fixture(
                tmp,
                sources,
                doc_content="# Manuscript\n\nProse without any source citation anchor.\n",
                add_default_boundaries=False,
            )

            rc, stdout, _stderr = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--json"]
            )
            self.assertNotEqual(rc, 0)
            payload = json.loads(stdout)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["issue_9_criteria"]["claims_traceable"])
            self.assertFalse(payload["issue_9_criteria"]["broken_refs_fail"])
            self.assertFalse(payload["issue_9_ready"])

            missing = payload["reference_checks"]["missing_backrefs"]
            self.assertEqual(len(missing), 1)
            self.assertEqual(missing[0]["file"], "doc.md")
            self.assertEqual(missing[0]["source_id"], "uncited-web-source")
            self.assertEqual(missing[0]["claims"], ["Specific claim that must be cited in doc.md"])

            joined_errors = "\n".join(payload["error_messages"])
            self.assertIn("doc.md", joined_errors)
            self.assertIn("uncited-web-source", joined_errors)
            self.assertIn("Specific claim that must be cited in doc.md", joined_errors)

    def test_missing_or_empty_can_prove_and_cannot_prove_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "missing-bounds-source",
                    "title": "Source Without Explicit Bounds",
                    "kind": "primary_web_source",
                    "status": "verified_primary_web",
                    "verification_scope": "public_web",
                    "locator": {"type": "url", "url": "https://example.org/doc"},
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Fact A"],
                    "boundary": "General boundary note.",
                    "can_prove": [],
                    # cannot_prove intentionally omitted
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(
                tmp,
                sources,
                add_default_boundaries=False,
            )

            rc, stdout, _stderr = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--json"]
            )
            self.assertNotEqual(rc, 0)
            payload = json.loads(stdout)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["issue_9_criteria"]["boundaries_explicit"])
            self.assertFalse(payload["issue_9_ready"])
            joined_errors = "\n".join(payload["error_messages"])
            self.assertIn("missing-bounds-source.can_prove", joined_errors)
            self.assertIn("missing-bounds-source.cannot_prove", joined_errors)

    def test_workstation_path_leak_in_used_in_markdown_fails_with_file_and_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [_build_all_five_verified_sources()[0]]
            doc_content = "\n".join(
                [
                    "# Lecture Manuscript",
                    "",
                    "Legitimate citation. <!-- source_id: web-source -->",
                    "Accidental macOS leak: /Users/alice/private_notes/secret.md",
                    "Accidental Linux leak: /home/bob/notes/draft.md",
                    r"Accidental Windows leak: C:\Users\alice\Documents\lecture.docx",
                ]
            ) + "\n"
            manifest, audit = _write_fixture(tmp, sources, doc_content=doc_content)

            rc, stdout, _stderr = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--json"]
            )
            self.assertNotEqual(rc, 0)
            payload = json.loads(stdout)
            self.assertFalse(payload["ok"])
            self.assertFalse(payload["strict_ok"])
            self.assertFalse(payload["issue_9_ready"])

            leaks = payload["reference_checks"]["path_leaks"]
            self.assertEqual(len(leaks), 3)
            self.assertEqual([(item["file"], item["line"]) for item in leaks], [("doc.md", 4), ("doc.md", 5), ("doc.md", 6)])
            joined_errors = "\n".join(payload["error_messages"])
            self.assertIn("doc.md:4", joined_errors)
            self.assertIn("doc.md:5", joined_errors)
            self.assertIn("doc.md:6", joined_errors)

    def test_pending_needs_verification_passes_default_and_fails_strict(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "pending-event-source",
                    "title": "Pending Event Source",
                    "kind": "public_event_material",
                    "status": "needs_verification",
                    "verification_scope": "author_judgment_only",
                    "locator": {"type": "event_reference", "url": None},
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Pending event claim"],
                    "boundary": "Pending official agenda verification.",
                    "can_prove": ["Author recalls observing similar themes."],
                    "cannot_prove": ["Official conference program wording."],
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources, add_default_boundaries=False)

            rc_default, out_default, err_default = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--json"]
            )
            self.assertEqual(rc_default, 0, err_default)
            default_payload = json.loads(out_default)
            self.assertTrue(default_payload["ok"])
            self.assertFalse(default_payload["strict_ok"])
            self.assertEqual(default_payload["pending"], 1)
            self.assertEqual(default_payload["errors"], 0)
            self.assertFalse(default_payload["issue_9_criteria"]["locators_verifiable"])
            self.assertFalse(default_payload["issue_9_ready"])

            rc_strict, out_strict, _err_strict = _run_cli(
                ["--manifest", str(manifest), "--audit", str(audit), "--strict", "--json"]
            )
            self.assertNotEqual(rc_strict, 0)
            strict_payload = json.loads(out_strict)
            self.assertFalse(strict_payload["ok"])
            self.assertTrue(strict_payload["strict"])
            self.assertFalse(strict_payload["strict_ok"])
            self.assertFalse(strict_payload["issue_9_ready"])

    def test_verified_author_framing_rejects_wrong_scope_or_external_url(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            sources = [
                {
                    "id": "bad-author-framing",
                    "title": "Misconfigured Author Framing",
                    "kind": "author_analytical_framing",
                    "status": "verified_author_framing",
                    "verification_scope": "author_judgment_only",
                    "locator": {
                        "type": "author_framing",
                        "url": "https://unverified.example.org/agenda",
                    },
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Author framing claim"],
                    "boundary": "De-attributed author framing.",
                    "can_prove": ["Author synthesis."],
                    "cannot_prove": ["External event consensus."],
                    "used_in": ["doc.md"],
                }
            ]
            manifest, audit = _write_fixture(tmp, sources, add_default_boundaries=False)
            summary = check_sources.check_manifest(manifest, audit, repo_root=tmp)
            self.assertFalse(summary["ok"])
            joined_errors = "\n".join(summary["error_items"])
            self.assertIn("author_analytical_framing", joined_errors)
            self.assertIn("must not claim an unverified external URL", joined_errors)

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
            self.assertGreaterEqual(len(summary["reference_checks"]["path_leaks"]), 1)

    def test_bibliographic_accepts_publisher_or_edition_and_rejects_missing_both(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            publisher_only = [
                {
                    "id": "pub-only-bib",
                    "title": "Book With Publisher Only",
                    "kind": "book_citation",
                    "status": "verified_bibliographic",
                    "verification_scope": "published_bibliography",
                    "locator": {
                        "type": "bibliographic_reference",
                        "author": "梁启超",
                        "title": "李鸿章传",
                        "edition": None,
                        "publisher": "中华书局",
                    },
                    "revision": {"commit": None, "retrieved_at": "2026-12-22", "working_tree": None},
                    "claims": ["Quote"],
                    "boundary": "Boundary",
                    "used_in": ["doc.md"],
                }
            ]
            manifest_ok, audit_ok = _write_fixture(tmp, publisher_only)
            summary_ok = check_sources.check_manifest(manifest_ok, audit_ok, repo_root=tmp)
            self.assertTrue(summary_ok["ok"], summary_ok["error_items"])

            missing_both = [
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
            manifest_bad, audit_bad = _write_fixture(tmp, missing_both)
            summary_bad = check_sources.check_manifest(manifest_bad, audit_bad, repo_root=tmp)
            self.assertFalse(summary_bad["ok"])
            joined_errors = "\n".join(summary_bad["error_items"])
            self.assertIn("locator.edition", joined_errors)
            self.assertIn("locator.publisher", joined_errors)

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

    def test_real_repo_manifest_structure_and_json_contract(self) -> None:
        """Verify real-repo integration and JSON contract without coupling to concurrent manifest edits."""
        rc, stdout, stderr = _run_cli(["--json"])
        self.assertEqual(stderr, "")
        payload = json.loads(stdout)

        for required_key in (
            "ok",
            "strict_ok",
            "total",
            "verified",
            "pending",
            "errors",
            "by_status",
            "error_items",
            "pending_items",
            "error_messages",
            "pending_messages",
            "reference_checks",
            "issue_9_criteria",
            "issue_9_criteria_passed",
            "issue_9_criteria_total",
            "issue_9_ready",
        ):
            self.assertIn(required_key, payload)

        self.assertGreaterEqual(payload["total"], 10)
        self.assertEqual(payload["issue_9_criteria_total"], 4)
        self.assertEqual(payload["strict_ok"], payload["errors"] == 0 and payload["pending"] == 0)
        self.assertEqual(
            payload["issue_9_ready"],
            payload["strict_ok"] and payload["issue_9_criteria_passed"] == 4,
        )
        self.assertEqual(rc, 0 if payload["errors"] == 0 else 1)

        refs = payload["reference_checks"]
        self.assertGreaterEqual(refs["files_scanned"], 1)
        self.assertEqual(refs["dangling_refs"], [])
        self.assertEqual(refs["path_leaks"], [])


if __name__ == "__main__":
    unittest.main()
