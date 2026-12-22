"""Unit & HTTP API tests for roles/manifest.json, quality_scorer, and Marp exporter."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import urlopen

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from report_paper.exporter import build_presenter_bundle, export_presenter_bundle
from report_paper.quality_scorer import evaluate_quality
from report_paper.roles_registry import discover_roles, load_roles_manifest
from tests.test_studio_api import LiveServerMixin, _build_full_fixture, _write_text


def _write_manifest(root: Path) -> None:
    src_manifest = REPO_ROOT / "roles" / "manifest.json"
    _write_text(root / "roles" / "manifest.json", src_manifest.read_text(encoding="utf-8"))


class TestRolesManifestIntegration(unittest.TestCase):
    def test_real_repo_manifest_is_valid_and_wires_discover_roles(self) -> None:
        manifest = load_roles_manifest(REPO_ROOT)
        self.assertIsNotNone(manifest)
        assert manifest is not None
        self.assertEqual(manifest["schema_version"], "1.0")
        self.assertEqual(len(manifest["stages"]), 6)

        stage_role_ids = [s["role_id"] for s in manifest["stages"]]
        self.assertEqual(
            stage_role_ids,
            [
                "intent-auditor",
                "corpus-curator",
                "talk-lecture-architect",
                "story-evidence-curator",
                "text-master",
                "writing-pm",
            ],
        )

        roles = discover_roles(REPO_ROOT)
        self.assertEqual(len(roles), 5)
        self.assertEqual([r["id"] for r in roles], stage_role_ids[:5])
        for role in roles:
            self.assertIn("manifest", role)
            self.assertTrue(role["manifest"]["stage_id"].startswith("S"))
            self.assertTrue(role["manifest"]["inputs"])
            self.assertTrue(role["manifest"]["outputs"])
            self.assertIn("gate_id", role["manifest"]["approval_gate"])
            self.assertTrue(role["manifest"]["fallback_rules"])

    def test_malformed_manifest_falls_back_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_full_fixture(root)
            _write_text(root / "roles" / "manifest.json", "{broken json")
            self.assertIsNone(load_roles_manifest(root))
            roles = discover_roles(root)
            self.assertEqual(len(roles), 6)
            self.assertNotIn("manifest", roles[0])


class TestDeterministicQualityScorer(unittest.TestCase):
    def test_passing_fixture_has_no_blockers_and_high_score(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_full_fixture(root)
            _write_manifest(root)

            report = evaluate_quality(root)
            self.assertFalse(report["blocked"])
            self.assertEqual(report["failed_blockers"], [])
            self.assertIn(report["grade"], ("A", "B"))
            self.assertGreaterEqual(report["score"], 75.0)
            self.assertEqual(report["max_score"], 100)
            self.assertEqual(sum(d["max_score"] for d in report["dimensions"]), 100)
            self.assertTrue(report["manifest_loaded"])

    def test_hard_blocker_budget_mismatch_forces_blocked_grade(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_full_fixture(root)
            _write_manifest(root)
            # Break the budget (only 0–60 min instead of 150)
            _write_text(
                root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
                "# 残缺讲稿\n\n## 0–60分钟｜唯一分段\n\n内容。\n",
            )

            report = evaluate_quality(root)
            self.assertTrue(report["blocked"])
            self.assertEqual(report["grade"], "BLOCKED")
            self.assertIn("exact_budget_sum", report["failed_blockers"])

    def test_hard_blocker_missing_role_and_empty_sources(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _build_full_fixture(root)
            # Remove one canonical role and clear sources.yaml
            (root / "roles" / "text-master" / "SKILL.md").unlink()
            (root / "sources.yaml").unlink()

            report = evaluate_quality(root)
            self.assertTrue(report["blocked"])
            self.assertEqual(report["grade"], "BLOCKED")
            self.assertIn("valid_five_role_coverage", report["failed_blockers"])
            self.assertIn("zero_source_structural_errors", report["failed_blockers"])

    def test_real_repo_quality_evaluation(self) -> None:
        report = evaluate_quality(REPO_ROOT)
        self.assertFalse(report["blocked"], f"Unexpected hard blockers: {report['failed_blockers']}")
        self.assertEqual(report["failed_blockers"], [])
        self.assertTrue(report["manifest_loaded"])
        self.assertIn(report["grade"], ("A", "B", "C"))
        self.assertGreaterEqual(report["score"], 70.0)


class TestMarpPresenterExporterAndAPI(LiveServerMixin, unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)
        _build_full_fixture(self.root)
        _write_manifest(self.root)
        self.start_server(self.root)

    def tearDown(self) -> None:
        self.stop_server()
        self.tmpdir.cleanup()

    def test_exporter_generates_valid_marp_markdown_with_notes_and_provenance(self) -> None:
        bundle = build_presenter_bundle(self.root)
        self.assertEqual(bundle["format"], "marp-markdown")
        md = bundle["markdown"]
        self.assertTrue(md.startswith("---\nmarp: true\n"))
        self.assertIn("<!--", md)
        self.assertIn("-->", md)
        self.assertIn("溯源核验与证明边界摘要", md)
        self.assertIn("现场演示与断网降级速查卡", md)
        self.assertGreaterEqual(bundle["slide_count"], 10)
        self.assertEqual(bundle["speaker_note_count"], bundle["slide_count"])
        self.assertEqual(bundle["provenance_summary"]["total"], 2)
        self.assertEqual(bundle["provenance_summary"]["verified"], 1)
        self.assertEqual(bundle["provenance_summary"]["pending"], 1)

        out_file = self.root / "outputs" / "ai-history-lecture" / "exports" / "test-deck.md"
        exported = export_presenter_bundle(self.root, out_path=out_file)
        self.assertTrue(out_file.is_file())
        self.assertGreater(exported["bytes_written"], 500)

    def test_http_quality_export_and_additive_audit_run(self) -> None:
        # 1. GET /api/audit/quality
        q_status, _, quality = self.request_json("GET", "/api/audit/quality")
        self.assertEqual(q_status, 200)
        self.assertFalse(quality["blocked"])
        self.assertEqual(quality["max_score"], 100)
        self.assertEqual(len(quality["hard_blockers"]), 4)
        self.assertEqual(len(quality["dimensions"]), 5)

        # 2. POST /api/audit/run preserves original keys + adds quality_score
        r_status, _, audit_run = self.request_json("POST", "/api/audit/run", payload={})
        self.assertEqual(r_status, 200)
        for key in ("timestamp", "budget", "sources", "rehearsal_count", "overall", "quality_score"):
            self.assertIn(key, audit_run)
        self.assertEqual(audit_run["quality_score"]["grade"], quality["grade"])
        self.assertEqual(audit_run["quality_score"]["score"], quality["score"])

        # 3. GET /api/export/bundle (JSON)
        e_status, _, bundle = self.request_json("GET", "/api/export/bundle")
        self.assertEqual(e_status, 200)
        self.assertEqual(bundle["format"], "marp-markdown")
        self.assertIn("marp: true", bundle["markdown"])

        # 4. GET /api/export/bundle?format=markdown
        with urlopen(f"{self.base_url}/api/export/bundle?format=markdown", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("text/markdown", resp.headers.get("Content-Type", ""))
            raw_md = resp.read().decode("utf-8")
            self.assertTrue(raw_md.startswith("---\nmarp: true\n"))

        # 5. Traversal rejection & invalid format handling
        bad_id_st, _, _ = self.request_json("GET", "/api/export/bundle?manuscript=..%2Fsecret.txt")
        self.assertEqual(bad_id_st, 400)
        bad_fmt_st, _, _ = self.request_json("GET", "/api/export/bundle?format=pdf")
        self.assertEqual(bad_fmt_st, 400)

    def test_cli_export_command(self) -> None:
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SRC_DIR)
        out_rel = "outputs/ai-history-lecture/exports/cli-sample.md"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "report_paper",
                "export",
                "--repo-root",
                str(self.root),
                "--manuscript",
                "outputs/ai-history-lecture/讲座成稿.md",
                "--out",
                out_rel,
            ],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        summary = json.loads(proc.stdout)
        self.assertEqual(summary["status"], "exported")
        self.assertEqual(summary["out_path"], out_rel)
        self.assertTrue((self.root / out_rel).is_file())


if __name__ == "__main__":
    unittest.main()
