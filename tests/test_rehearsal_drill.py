from __future__ import annotations

import contextlib
import datetime
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from run_rehearsal_drill import (  # noqa: E402
    BUNDLE_REL_DIR,
    EVIDENCE_REL_PATH,
    main,
    run_drill,
    write_evidence_drill_block,
)
from verify_rehearsal_bundle import verify_bundle  # noqa: E402


class RehearsalDrillTests(unittest.TestCase):
    def _build_isolated_fixture(self, tmp_dir: Path) -> Path:
        repo_root = tmp_dir / "isolated-repo"
        bundle_dest = repo_root / BUNDLE_REL_DIR
        shutil.copytree(ROOT / BUNDLE_REL_DIR, bundle_dest)
        ev_dest = repo_root / EVIDENCE_REL_PATH
        ev_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / EVIDENCE_REL_PATH, ev_dest)
        return repo_root

    def test_synthetic_fixture_without_sibling_repos_degrades_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = self._build_isolated_fixture(Path(tmp))

            result = run_drill(
                fixture_root,
                http_probe=lambda url, timeout: {
                    "reachable": True,
                    "http_status": 200,
                    "method": "HEAD",
                    "elapsed_ms": 12,
                    "error": None,
                },
                tcc_probe=lambda: {
                    "available": False,
                    "accessibility_granted": None,
                    "screen_recording_granted": None,
                    "elapsed_ms": 1,
                    "detail": "Synthetic CI host; TCC check skipped",
                },
                wps_present_override=None,
                today=datetime.date(2026, 12, 23),
            )

            self.assertEqual(result["drill_date"], "2026-12-23")
            self.assertEqual(result["overall_automated_status"], "PASS")
            self.assertIsInstance(result["total_elapsed_ms"], int)
            self.assertGreaterEqual(result["total_elapsed_ms"], 0)
            self.assertEqual(len(result["cases"]), 3)

            for case in result["cases"]:
                self.assertEqual(case["status"], "PASS", case)
                self.assertTrue(case["offline_fallback_ready"])
                self.assertEqual(case["hardware_video_status"], "pending_live_classroom_recording")
                sib_checks = [c for c in case["checks"] if c["id"].startswith("sibling_repo_")]
                self.assertEqual(len(sib_checks), 1)
                self.assertEqual(sib_checks[0]["status"], "SKIP")
                self.assertFalse(sib_checks[0]["present"])

            manifest = json.loads(
                (fixture_root / BUNDLE_REL_DIR / "manifest.json").read_text(encoding="utf-8")
            )
            expected_shots = len(manifest["screenshots"])
            self.assertGreaterEqual(expected_shots, 7)

            stage4 = result["offline_bundle_and_drift"]
            self.assertEqual(stage4["status"], "PASS")
            self.assertEqual(stage4["offline_fallback_ready"], 3)
            self.assertEqual(stage4["screenshots_verified"], expected_shots)
            self.assertEqual(stage4["flow_cards_status"], "PASS")
            self.assertEqual(stage4["drift_status"], "CLEAN")

            readiness = result["issue_11_readiness"]
            self.assertTrue(readiness["versioned_baselines_pinned"])
            self.assertTrue(readiness["automated_logic_and_fallback_verified"])
            self.assertTrue(readiness["offline_assets_and_flow_cards_verified"])
            self.assertTrue(readiness["drift_revalidation_enforced"])
            self.assertFalse(readiness["classroom_live_hardware_video_recorded"])
            self.assertEqual(readiness["automated_criteria_passed"], 4)
            self.assertEqual(readiness["automated_criteria_total"], 4)

            serialized = json.dumps(result, ensure_ascii=False)
            self.assertNotIn("/Users/", serialized)

    def test_synthetic_fixture_offline_network_degrades_to_warn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = self._build_isolated_fixture(Path(tmp))
            result = run_drill(
                fixture_root,
                http_probe=lambda url, timeout: {
                    "reachable": False,
                    "http_status": None,
                    "method": "HEAD",
                    "elapsed_ms": 5000,
                    "error": "TimeoutError: timed out",
                },
                tcc_probe=lambda: {
                    "available": False,
                    "accessibility_granted": None,
                    "screen_recording_granted": None,
                    "elapsed_ms": 0,
                    "detail": "Synthetic CI host; TCC check skipped",
                },
                today=datetime.date(2026, 12, 23),
            )
            self.assertEqual(result["overall_automated_status"], "WARN")
            case1 = result["cases"][0]
            self.assertEqual(case1["id"], "case-1-lsflow-gate")
            self.assertEqual(case1["status"], "WARN")
            self.assertTrue(case1["offline_fallback_ready"])
            self.assertEqual(result["issue_11_readiness"]["automated_criteria_passed"], 4)
            self.assertFalse(result["issue_11_readiness"]["classroom_live_hardware_video_recorded"])

    def test_synthetic_fixture_missing_offline_html_fails_drill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = self._build_isolated_fixture(Path(tmp))
            (fixture_root / BUNDLE_REL_DIR / "lsflow-fallback.html").unlink()

            result = run_drill(
                fixture_root,
                http_probe=lambda url, timeout: {
                    "reachable": True,
                    "http_status": 200,
                    "method": "HEAD",
                    "elapsed_ms": 5,
                    "error": None,
                },
                tcc_probe=lambda: {
                    "available": False,
                    "accessibility_granted": None,
                    "screen_recording_granted": None,
                    "elapsed_ms": 0,
                    "detail": "Synthetic CI host; TCC check skipped",
                },
                today=datetime.date(2026, 12, 23),
            )
            self.assertEqual(result["overall_automated_status"], "FAIL")
            self.assertEqual(result["cases"][0]["status"], "FAIL")
            self.assertFalse(result["cases"][0]["offline_fallback_ready"])
            self.assertEqual(result["offline_bundle_and_drift"]["status"], "FAIL")
            self.assertLess(result["issue_11_readiness"]["automated_criteria_passed"], 4)

    def test_write_evidence_preserves_existing_schema_and_verifier_compatibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture_root = self._build_isolated_fixture(Path(tmp))
            ev_path = fixture_root / EVIDENCE_REL_PATH
            before = json.loads(ev_path.read_text(encoding="utf-8"))
            before.pop("latest_automated_drill", None)
            ev_path.write_text(json.dumps(before, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            drill = run_drill(
                fixture_root,
                http_probe=lambda url, timeout: {
                    "reachable": True,
                    "http_status": 200,
                    "method": "HEAD",
                    "elapsed_ms": 8,
                    "error": None,
                },
                tcc_probe=lambda: {
                    "available": False,
                    "accessibility_granted": None,
                    "screen_recording_granted": None,
                    "elapsed_ms": 0,
                    "detail": "Synthetic CI host; TCC check skipped",
                },
                today=datetime.date(2026, 12, 23),
            )
            write_evidence_drill_block(fixture_root, drill)

            after_text = ev_path.read_text(encoding="utf-8")
            self.assertNotIn("/Users/", after_text)
            after = json.loads(after_text)
            for key in (
                "schema_version",
                "issue_number",
                "updated_at",
                "environment_snapshot",
                "revalidation_policy",
                "cases",
            ):
                self.assertEqual(after[key], before[key], f"Field {key} was unexpectedly altered")
            self.assertIn("latest_automated_drill", after)
            self.assertEqual(after["latest_automated_drill"]["drill_date"], "2026-12-23")

            bundle_res = verify_bundle(fixture_root)
            self.assertEqual(bundle_res["status"], "PASS", bundle_res["errors"])

    def test_real_repo_drill_and_cli_json_exit_code_zero(self) -> None:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["--json"])
        self.assertEqual(rc, 0)

        raw_json = buf.getvalue()
        self.assertNotIn("/Users/", raw_json)
        parsed = json.loads(raw_json)

        self.assertIn(parsed["overall_automated_status"], {"PASS", "WARN"})
        self.assertEqual(len(parsed["cases"]), 3)
        self.assertEqual(parsed["offline_bundle_and_drift"]["status"], "PASS")
        self.assertEqual(parsed["offline_bundle_and_drift"]["drift_status"], "CLEAN")

        readiness = parsed["issue_11_readiness"]
        self.assertEqual(readiness["automated_criteria_passed"], 4)
        self.assertEqual(readiness["automated_criteria_total"], 4)
        self.assertFalse(readiness["classroom_live_hardware_video_recorded"])

        # Also confirm persisted rehearsal-evidence.json contains clean latest_automated_drill
        evidence_text = (ROOT / EVIDENCE_REL_PATH).read_text(encoding="utf-8")
        self.assertNotIn("/Users/", evidence_text)
        evidence = json.loads(evidence_text)
        self.assertIn("latest_automated_drill", evidence)
        self.assertEqual(evidence["latest_automated_drill"]["drill_date"], "2026-12-23")
        self.assertFalse(
            evidence["latest_automated_drill"]["issue_11_readiness"][
                "classroom_live_hardware_video_recorded"
            ]
        )


if __name__ == "__main__":
    unittest.main()
