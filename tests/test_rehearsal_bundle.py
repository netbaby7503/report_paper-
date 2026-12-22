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

from verify_rehearsal_bundle import BUNDLE_REL_DIR, main, verify_bundle  # noqa: E402


class VerifyRehearsalBundleTests(unittest.TestCase):
    def _copy_bundle_to_temp(self, tmp_root: Path) -> Path:
        dest = tmp_root / BUNDLE_REL_DIR
        shutil.copytree(ROOT / BUNDLE_REL_DIR, dest)
        return dest

    def test_real_repo_bundle_passes(self) -> None:
        result = verify_bundle(ROOT)
        self.assertEqual(result["status"], "PASS", result["errors"])
        self.assertEqual(result["offline_fallback_ready"], 3)
        self.assertEqual(result["total_cases"], 3)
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

    def test_detects_missing_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = verify_bundle(Path(tmp))
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["offline_fallback_ready"], 0)
            self.assertTrue(any("manifest not found" in err for err in result["errors"]))

    def test_cli_json_and_human_modes(self) -> None:
        buf_json = io.StringIO()
        with contextlib.redirect_stdout(buf_json):
            rc_json = main(["--json"])
        self.assertEqual(rc_json, 0)
        parsed = json.loads(buf_json.getvalue())
        self.assertEqual(parsed["status"], "PASS")
        self.assertEqual(parsed["offline_fallback_ready"], 3)

        buf_text = io.StringIO()
        with contextlib.redirect_stdout(buf_text):
            rc_text = main([])
        self.assertEqual(rc_text, 0)
        self.assertIn("PASS", buf_text.getvalue())
        self.assertIn("3/3", buf_text.getvalue())


if __name__ == "__main__":
    unittest.main()
