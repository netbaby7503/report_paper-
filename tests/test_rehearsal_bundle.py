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

    def test_real_repo_bundle_passes(self) -> None:
        result = verify_bundle(ROOT)
        self.assertEqual(result["status"], "PASS", result["errors"])
        self.assertEqual(result["offline_fallback_ready"], 3)
        self.assertEqual(result["total_cases"], 3)
        self.assertEqual(result["screenshots_verified"], 6)
        self.assertEqual(result["screenshots_total"], 6)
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
            "pending_live_hardware_recording",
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

        self.assertEqual(len(result["screenshots"]), 6)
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
            shot_file = bundle_dir / "screenshots" / "case1-lsflow-fallback-gate.png"
            shot_file.write_bytes(shot_file.read_bytes() + b"tampered")

            res_tampered = verify_bundle(tmp_root)
            self.assertEqual(res_tampered["status"], "FAIL")
            self.assertEqual(res_tampered["screenshots_verified"], 5)
            self.assertEqual(res_tampered["screenshots_total"], 6)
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
            self.assertEqual(res_bad_png["screenshots_verified"], 5)
            self.assertTrue(
                any("valid PNG signature" in err for err in res_bad_png["errors"]),
                res_bad_png["errors"],
            )

    def test_detects_missing_screenshot_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            bundle_dir = self._copy_bundle_to_temp(tmp_root)
            (bundle_dir / "screenshots" / "case3-doubao-positioned.png").unlink()

            result = verify_bundle(tmp_root)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["screenshots_verified"], 5)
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
        buf_json = io.StringIO()
        with contextlib.redirect_stdout(buf_json):
            rc_json = main(["--json"])
        self.assertEqual(rc_json, 0)
        parsed = json.loads(buf_json.getvalue())
        self.assertEqual(parsed["status"], "PASS")
        self.assertEqual(parsed["offline_fallback_ready"], 3)
        self.assertEqual(parsed["screenshots_verified"], 6)
        self.assertEqual(parsed["screenshots_total"], 6)
        self.assertTrue(parsed["revalidation_policy_present"])
        self.assertTrue(parsed["rehearsal_evidence_present"])

        buf_text = io.StringIO()
        with contextlib.redirect_stdout(buf_text):
            rc_text = main([])
        self.assertEqual(rc_text, 0)
        self.assertIn("PASS", buf_text.getvalue())
        self.assertIn("3/3", buf_text.getvalue())
        self.assertIn("6/6", buf_text.getvalue())


if __name__ == "__main__":
    unittest.main()
