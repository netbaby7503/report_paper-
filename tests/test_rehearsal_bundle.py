from __future__ import annotations

import contextlib
import hashlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from verify_rehearsal_bundle import (  # noqa: E402
    BUNDLE_REL_DIR,
    EVIDENCE_REL_PATH,
    check_revalidation_drift,
    main,
    verify_bundle,
)


class VerifyRehearsalBundleTests(unittest.TestCase):
    def _copy_bundle_to_temp(self, tmp_root: Path, include_evidence: bool = False) -> Path:
        dest = tmp_root / BUNDLE_REL_DIR
        shutil.copytree(ROOT / BUNDLE_REL_DIR, dest)
        if include_evidence:
            evidence_dest = tmp_root / EVIDENCE_REL_PATH
            evidence_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / EVIDENCE_REL_PATH, evidence_dest)
        return dest

    def _expected_screenshot_count(self, repo_root: Path = ROOT) -> int:
        manifest = json.loads((repo_root / BUNDLE_REL_DIR / "manifest.json").read_text(encoding="utf-8"))
        return len(manifest["screenshots"])

    def test_real_repo_bundle_passes(self) -> None:
        expected_shots = self._expected_screenshot_count(ROOT)
        self.assertGreaterEqual(expected_shots, 7)

        result = verify_bundle(ROOT)
        self.assertEqual(result["status"], "PASS", result["errors"])
        self.assertEqual(result["offline_fallback_ready"], 3)
        self.assertEqual(result["total_cases"], 3)
        self.assertEqual(result["screenshots_verified"], expected_shots)
        self.assertEqual(result["screenshots_total"], expected_shots)
        self.assertTrue(result["rehearsal_evidence_present"])
        self.assertTrue(result["revalidation_policy_present"])
        self.assertIsInstance(result["rehearsal_evidence"], dict)
        self.assertGreaterEqual(
            len(result["rehearsal_evidence"]["revalidation_policy"]["triggers"]),
            4,
        )
        self.assertEqual(result["errors"], [])
        self.assertEqual(
            result["hardware_rehearsal_status"],
            "verified_live_host_and_offline_fallback",
        )

        hub = result["hub"]
        self.assertIsNotNone(hub)
        self.assertEqual(hub["status"], "PASS")
        self.assertEqual(hub["cdn_leaks"], [])
        self.assertEqual(hub["missing_testids"], [])
        self.assertGreater(hub["bytes"], 0)

        self.assertEqual(len(result["cases"]), 3)
        for case in result["cases"]:
            self.assertEqual(case["status"], "PASS")
            self.assertEqual(case["cdn_leaks"], [])
            self.assertEqual(case["missing_testids"], [])
            self.assertEqual(len(case["sha256"]), 64)
            self.assertGreater(case["bytes"], 0)

        self.assertEqual(len(result["screenshots"]), expected_shots)
        for shot in result["screenshots"]:
            self.assertEqual(shot["status"], "PASS")
            self.assertTrue(shot["valid_png"])
            self.assertEqual(len(shot["sha256"]), 64)
            self.assertGreater(shot["bytes"], 0)

    def test_detects_tampered_file_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            target = bundle_dir / "lsflow-fallback.html"
            target.write_text(target.read_text(encoding="utf-8") + "\n<!-- tampered -->\n", encoding="utf-8")

            result = verify_bundle(tmp_root)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["offline_fallback_ready"], 2)
            self.assertEqual(result["total_cases"], 3)
            self.assertTrue(
                any("SHA-256 mismatch" in err for err in result["errors"]),
                result["errors"],
            )

    def test_detects_missing_case_html_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            (bundle_dir / "wps-addon-fallback.html").unlink()

            result = verify_bundle(tmp_root)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["offline_fallback_ready"], 2)
            self.assertTrue(
                any("not found" in err and "wps-addon-fallback.html" in err for err in result["errors"]),
                result["errors"],
            )

    def test_detects_external_cdn_dependency_even_when_checksum_updated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            target = bundle_dir / "doubao-window-fallback.html"
            injected = target.read_text(encoding="utf-8").replace(
                "</head>",
                '  <script src="https://cdn.example.invalid/lib.js"></script>\n'
                '  <link rel="stylesheet" href="http://cdn.example.invalid/a.css">\n'
                "</head>",
                1,
            )
            raw = injected.encode("utf-8")
            target.write_bytes(raw)

            manifest_path = bundle_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for case in manifest["cases"]:
                if case["path"] == "doubao-window-fallback.html":
                    case["sha256"] = hashlib.sha256(raw).hexdigest()
                    case["bytes"] = len(raw)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

            result = verify_bundle(tmp_root)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["offline_fallback_ready"], 2)
            self.assertTrue(
                any("external CDN dependency" in err for err in result["errors"]),
                result["errors"],
            )

    def test_detects_tampered_screenshot_checksum_and_invalid_png(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            expected_shots = self._expected_screenshot_count(tmp_root)
            shot_file = bundle_dir / "screenshots" / "case1-lsflow-fallback-gate.png"
            shot_file.write_bytes(shot_file.read_bytes() + b"tampered")

            res_tampered = verify_bundle(tmp_root)
            self.assertEqual(res_tampered["status"], "FAIL")
            self.assertEqual(res_tampered["screenshots_verified"], expected_shots - 1)
            self.assertEqual(res_tampered["screenshots_total"], expected_shots)
            self.assertTrue(
                any("screenshot SHA-256 mismatch" in err for err in res_tampered["errors"]),
                res_tampered["errors"],
            )

            # Overwrite with non-PNG payload and update manifest hash/bytes: must still FAIL on PNG magic check
            fake_bytes = b"NOT_A_PNG_IMAGE_PAYLOAD"
            shot_file.write_bytes(fake_bytes)
            manifest_path = bundle_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for shot in manifest["screenshots"]:
                if shot["path"] == "screenshots/case1-lsflow-fallback-gate.png":
                    shot["sha256"] = hashlib.sha256(fake_bytes).hexdigest()
                    shot["bytes"] = len(fake_bytes)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

            res_bad_png = verify_bundle(tmp_root)
            self.assertEqual(res_bad_png["status"], "FAIL")
            self.assertEqual(res_bad_png["screenshots_verified"], expected_shots - 1)
            self.assertTrue(
                any("valid PNG signature" in err for err in res_bad_png["errors"]),
                res_bad_png["errors"],
            )

    def test_detects_missing_screenshot_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            expected_shots = self._expected_screenshot_count(tmp_root)
            (bundle_dir / "screenshots" / "case3-doubao-positioned.png").unlink()

            result = verify_bundle(tmp_root)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["screenshots_verified"], expected_shots - 1)
            self.assertTrue(
                any("screenshot file not found" in err for err in result["errors"]),
                result["errors"],
            )

    def test_validates_rehearsal_evidence_and_revalidation_policy(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            self._copy_bundle_to_temp(tmp_root, include_evidence=True)
            evidence_path = tmp_root / EVIDENCE_REL_PATH

            ok_res = verify_bundle(tmp_root)
            self.assertEqual(ok_res["status"], "PASS", ok_res["errors"])
            self.assertTrue(ok_res["rehearsal_evidence_present"])
            self.assertTrue(ok_res["revalidation_policy_present"])

            # Case A: mandatory=False must FAIL
            ev = json.loads(evidence_path.read_text(encoding="utf-8"))
            ev["revalidation_policy"]["mandatory"] = False
            evidence_path.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
            res_non_mandatory = verify_bundle(tmp_root)
            self.assertEqual(res_non_mandatory["status"], "FAIL")
            self.assertFalse(res_non_mandatory["revalidation_policy_present"])
            self.assertTrue(
                any("mandatory must be true" in err for err in res_non_mandatory["errors"]),
                res_non_mandatory["errors"],
            )

            # Case B: fewer than 4 triggers must FAIL
            ev = json.loads((ROOT / EVIDENCE_REL_PATH).read_text(encoding="utf-8"))
            ev["revalidation_policy"]["triggers"] = ev["revalidation_policy"]["triggers"][:2]
            evidence_path.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
            res_few_triggers = verify_bundle(tmp_root)
            self.assertEqual(res_few_triggers["status"], "FAIL")
            self.assertFalse(res_few_triggers["revalidation_policy_present"])
            self.assertTrue(
                any("at least 4 triggers" in err for err in res_few_triggers["errors"]),
                res_few_triggers["errors"],
            )

            # Case C: missing pinned_commit & empty screenshots must FAIL
            ev = json.loads((ROOT / EVIDENCE_REL_PATH).read_text(encoding="utf-8"))
            ev["cases"][0]["pinned_commit"] = ""
            ev["cases"][1]["screenshots"] = []
            evidence_path.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")
            res_bad_cases = verify_bundle(tmp_root)
            self.assertEqual(res_bad_cases["status"], "FAIL")
            self.assertTrue(
                any("pinned_commit" in err for err in res_bad_cases["errors"]),
                res_bad_cases["errors"],
            )
            self.assertTrue(
                any("screenshots must be a non-empty list" in err for err in res_bad_cases["errors"]),
                res_bad_cases["errors"],
            )

    def test_detects_missing_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = verify_bundle(Path(tmp))
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["offline_fallback_ready"], 0)
            self.assertEqual(result["screenshots_verified"], 0)
            self.assertFalse(result["revalidation_policy_present"])
            self.assertTrue(any("manifest not found" in err for err in result["errors"]))

    def test_cli_json_and_human_modes(self) -> None:
        expected_shots = self._expected_screenshot_count(ROOT)
        buf_json = io.StringIO()
        with contextlib.redirect_stdout(buf_json):
            rc_json = main(["--json"])
        self.assertEqual(rc_json, 0)
        parsed = json.loads(buf_json.getvalue())
        self.assertEqual(parsed["status"], "PASS")
        self.assertEqual(parsed["offline_fallback_ready"], 3)
        self.assertEqual(parsed["screenshots_verified"], expected_shots)
        self.assertEqual(parsed["screenshots_total"], expected_shots)
        self.assertTrue(parsed["revalidation_policy_present"])
        self.assertTrue(parsed["rehearsal_evidence_present"])

        buf_text = io.StringIO()
        with contextlib.redirect_stdout(buf_text):
            rc_text = main([])
        self.assertEqual(rc_text, 0)
        self.assertIn("PASS", buf_text.getvalue())
        self.assertIn("3/3", buf_text.getvalue())
        self.assertIn(f"{expected_shots}/{expected_shots}", buf_text.getvalue())

    def test_flow_cards_checksum_zero_cdn_and_required_testids(self) -> None:
        result = verify_bundle(ROOT)
        self.assertEqual(result["status"], "PASS", result["errors"])
        flow_cards = result.get("flow_cards")
        self.assertIsInstance(flow_cards, dict)
        self.assertEqual(flow_cards["status"], "PASS")
        self.assertEqual(flow_cards["path"], "flow-cards.html")
        self.assertEqual(flow_cards["cdn_leaks"], [])
        self.assertEqual(flow_cards["missing_testids"], [])
        self.assertEqual(len(flow_cards["sha256"]), 64)
        self.assertGreater(flow_cards["bytes"], 0)

        # Tampering flow-cards.html must fail SHA-256 verification
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root, include_evidence=True)
            fc_file = bundle_dir / "flow-cards.html"
            fc_file.write_text(fc_file.read_text(encoding="utf-8") + "\n<!-- tampered -->\n", encoding="utf-8")
            tampered_res = verify_bundle(tmp_root)
            self.assertEqual(tampered_res["status"], "FAIL")
            self.assertEqual(tampered_res["flow_cards"]["status"], "FAIL")
            self.assertTrue(
                any("SHA-256 mismatch" in err and "flow-cards.html" in err for err in tampered_res["errors"]),
                tampered_res["errors"],
            )

        # Injecting an external CDN link even with updated hash must still fail
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root, include_evidence=True)
            fc_file = bundle_dir / "flow-cards.html"
            injected = fc_file.read_text(encoding="utf-8").replace(
                "</head>",
                '  <link rel="stylesheet" href="https://cdn.example.invalid/print.css">\n</head>',
                1,
            )
            raw = injected.encode("utf-8")
            fc_file.write_bytes(raw)
            manifest_path = bundle_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["flow_cards"]["sha256"] = hashlib.sha256(raw).hexdigest()
            manifest["flow_cards"]["bytes"] = len(raw)
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

            cdn_res = verify_bundle(tmp_root)
            self.assertEqual(cdn_res["status"], "FAIL")
            self.assertEqual(cdn_res["flow_cards"]["status"], "FAIL")
            self.assertTrue(
                any("external CDN dependency" in err and "flow-cards.html" in err for err in cdn_res["errors"]),
                cdn_res["errors"],
            )

    def test_check_revalidation_drift_clean_on_matching_live_env(self) -> None:
        matching_env = {
            "platform": "Darwin",
            "os_version": "27.2.1",
            "accessibility_granted": True,
            "screen_recording_granted": True,
            "wps_office_detected": True,
            "today": "2026-12-22",
        }
        drift = check_revalidation_drift(ROOT, live_env=matching_env)
        self.assertEqual(drift["drift_status"], "CLEAN", drift)
        self.assertEqual(drift["drifted_checks"], [])
        checks_by_id = {c["id"]: c for c in drift["drift_checks"]}
        self.assertEqual(
            set(checks_by_id.keys()),
            {
                "os_version_check",
                "tcc_permissions_check",
                "wps_presence_check",
                "evidence_age_check",
                "pinned_commit_check",
            },
        )
        for cid, chk in checks_by_id.items():
            self.assertEqual(chk["status"], "PASS", f"{cid}: {chk}")

    def test_check_revalidation_drift_detects_os_tcc_and_age_drift(self) -> None:
        base_env = {
            "platform": "Darwin",
            "os_version": "27.2.1",
            "accessibility_granted": True,
            "screen_recording_granted": True,
            "wps_office_detected": True,
            "today": "2026-12-22",
        }

        # 1. OS version changed -> REVALIDATION_REQUIRED
        os_drift = check_revalidation_drift(ROOT, live_env={**base_env, "os_version": "28.0.0"})
        self.assertEqual(os_drift["drift_status"], "REVALIDATION_REQUIRED")
        self.assertIn("os_version_check", os_drift["drifted_checks"])

        # 2. TCC permission revoked -> REVALIDATION_REQUIRED
        tcc_drift = check_revalidation_drift(
            ROOT,
            live_env={**base_env, "screen_recording_granted": False},
        )
        self.assertEqual(tcc_drift["drift_status"], "REVALIDATION_REQUIRED")
        self.assertIn("tcc_permissions_check", tcc_drift["drifted_checks"])

        # 3. Evidence age exceeds max_validity_days (30 days) -> REVALIDATION_REQUIRED
        age_drift = check_revalidation_drift(ROOT, live_env={**base_env, "today": "2027-02-05"})
        self.assertEqual(age_drift["drift_status"], "REVALIDATION_REQUIRED")
        self.assertIn("evidence_age_check", age_drift["drifted_checks"])

        # 4. Graceful SKIP on non-macOS when host probes return None
        non_mac = check_revalidation_drift(
            ROOT,
            live_env={
                "platform": "Linux",
                "os_version": None,
                "accessibility_granted": None,
                "screen_recording_granted": None,
                "wps_office_detected": None,
                "today": "2026-12-22",
            },
        )
        self.assertEqual(non_mac["drift_status"], "CLEAN")
        non_mac_map = {c["id"]: c["status"] for c in non_mac["drift_checks"]}
        self.assertEqual(non_mac_map["os_version_check"], "SKIP")
        self.assertEqual(non_mac_map["tcc_permissions_check"], "SKIP")
        self.assertEqual(non_mac_map["wps_presence_check"], "SKIP")
        self.assertEqual(non_mac_map["evidence_age_check"], "PASS")
        self.assertEqual(non_mac_map["pinned_commit_check"], "PASS")

    def test_cli_check_drift_json_schema_and_exit_code(self) -> None:
        buf_json = io.StringIO()
        with contextlib.redirect_stdout(buf_json):
            rc_json = main(["--check-drift", "--json"])
        self.assertEqual(rc_json, 0)
        parsed = json.loads(buf_json.getvalue())
        self.assertEqual(parsed["status"], "PASS")
        self.assertEqual(parsed["drift_status"], "CLEAN")
        self.assertIsInstance(parsed["drift_checks"], list)
        self.assertEqual(len(parsed["drift_checks"]), 5)
        for chk in parsed["drift_checks"]:
            self.assertIn(chk["status"], {"PASS", "DRIFT", "SKIP"})
            self.assertIn("id", chk)
            self.assertIn("detail", chk)
        self.assertEqual(parsed["flow_cards"]["status"], "PASS")

        # Expired evidence on temp repo must cause CLI --check-drift --json to exit 1
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            self._copy_bundle_to_temp(tmp_root, include_evidence=True)
            ev_path = tmp_root / EVIDENCE_REL_PATH
            ev = json.loads(ev_path.read_text(encoding="utf-8"))
            ev["updated_at"] = "2026-01-01"
            ev_path.write_text(json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8")

            buf_fail = io.StringIO()
            with contextlib.redirect_stdout(buf_fail):
                rc_fail = main(["--repo-root", str(tmp_root), "--check-drift", "--json"])
            self.assertEqual(rc_fail, 1)
            fail_parsed = json.loads(buf_fail.getvalue())
            self.assertEqual(fail_parsed["drift_status"], "REVALIDATION_REQUIRED")
            age_chk = next(c for c in fail_parsed["drift_checks"] if c["id"] == "evidence_age_check")
            self.assertEqual(age_chk["status"], "DRIFT")


if __name__ == "__main__":
    unittest.main()
