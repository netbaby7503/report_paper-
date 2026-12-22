#!/usr/bin/env python3
"""Verify the offline fallback rehearsal bundle for AI History Lecture demos.

Pure Python standard-library verifier checking:
  1. outputs/ai-history-lecture/offline-fallback/manifest.json exists and parses cleanly.
  2. Hub page and all case HTML files exist inside the bundle directory and are non-empty.
  3. Exact SHA-256 checksums (and declared byte counts) match the manifest.
  4. Zero external CDN dependencies (http://, https://, or protocol-relative // links in
     <script>, <link>, <img>, <iframe>, <source>, <audio>, <video>, or CSS url()/@import).
  5. Declared required data-testid attributes exist in each HTML file.

Usage:
  python3 -B tools/verify_rehearsal_bundle.py
  python3 -B tools/verify_rehearsal_bundle.py --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
BUNDLE_REL_DIR = Path("outputs") / "ai-history-lecture" / "offline-fallback"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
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


class _HtmlOfflineInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cdn_leaks: list[str] = []
        self.testids: set[str] = set()
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower == "style":
            self._in_style = True

        attr_map = {k.lower(): (v or "") for k, v in attrs}
        testid = attr_map.get("data-testid")
        if testid:
            self.testids.add(testid)

        style_attr = attr_map.get("style", "")
        if style_attr:
            for match in CSS_EXTERNAL_URL_RE.finditer(style_attr):
                self.cdn_leaks.append(f"inline-style:{match.group(1)}")

        check_attrs = RESOURCE_ATTRS.get(tag_lower, ())
        for attr_name in check_attrs:
            raw_val = attr_map.get(attr_name, "").strip()
            if not raw_val:
                continue
            candidates = [part.strip().split()[0] for part in raw_val.split(",")] if attr_name == "srcset" else [raw_val]
            for url in candidates:
                if EXTERNAL_URL_RE.match(url):
                    self.cdn_leaks.append(f"<{tag_lower} {attr_name}={url!r}>")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "style":
            self._in_style = False

    def handle_data(self, data: str) -> None:
        if self._in_style and data:
            for match in CSS_EXTERNAL_URL_RE.finditer(data):
                self.cdn_leaks.append(f"<style>:{match.group(1)}")


def _sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _verify_html_entry(entry: Any, bundle_dir: Path, label: str) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(entry, dict):
        return {
            "id": label,
            "path": None,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "cdn_leaks": [],
            "missing_testids": [],
            "errors": [f"{label}: manifest entry must be an object"],
        }

    entry_id = str(entry.get("id") or label)
    rel_path_raw = entry.get("path")
    expected_sha = entry.get("sha256")
    expected_bytes = entry.get("bytes")
    required_testids = entry.get("required_testids", [])

    if not isinstance(rel_path_raw, str) or not rel_path_raw.strip():
        errors.append(f"{entry_id}: path must be a non-empty relative string")
        return {
            "id": entry_id,
            "path": None,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "cdn_leaks": [],
            "missing_testids": [],
            "errors": errors,
        }

    rel_path = Path(rel_path_raw)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        errors.append(f"{entry_id}: path must stay inside offline-fallback directory: {rel_path_raw}")
        return {
            "id": entry_id,
            "path": rel_path_raw,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "cdn_leaks": [],
            "missing_testids": [],
            "errors": errors,
        }

    target_file = bundle_dir / rel_path
    if not target_file.is_file():
        errors.append(f"{entry_id}: referenced HTML file not found: {rel_path_raw}")
        return {
            "id": entry_id,
            "path": rel_path_raw,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "cdn_leaks": [],
            "missing_testids": [],
            "errors": errors,
        }

    raw_bytes = target_file.read_bytes()
    actual_bytes = len(raw_bytes)
    actual_sha = _sha256_bytes(raw_bytes)

    if actual_bytes == 0:
        errors.append(f"{entry_id}: HTML file is empty: {rel_path_raw}")

    if not isinstance(expected_sha, str) or not SHA256_RE.match(expected_sha):
        errors.append(f"{entry_id}: manifest sha256 must be a 64-char lowercase hex string")
    elif actual_sha != expected_sha:
        errors.append(
            f"{entry_id}: SHA-256 mismatch for {rel_path_raw} "
            f"(expected {expected_sha}, got {actual_sha})"
        )

    if expected_bytes is not None:
        if not isinstance(expected_bytes, int) or expected_bytes <= 0:
            errors.append(f"{entry_id}: manifest bytes must be a positive integer")
        elif actual_bytes != expected_bytes:
            errors.append(
                f"{entry_id}: byte size mismatch for {rel_path_raw} "
                f"(expected {expected_bytes}, got {actual_bytes})"
            )

    if entry.get("offline_ready") is not True:
        errors.append(f"{entry_id}: offline_ready must be true")

    try:
        html_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"{entry_id}: HTML file is not valid UTF-8: {exc}")
        html_text = ""

    inspector = _HtmlOfflineInspector()
    if html_text:
        inspector.feed(html_text)
        inspector.close()

    if inspector.cdn_leaks:
        for leak in inspector.cdn_leaks:
            errors.append(f"{entry_id}: external CDN dependency detected in {rel_path_raw}: {leak}")

    missing_testids: list[str] = []
    if isinstance(required_testids, list):
        for testid in required_testids:
            if isinstance(testid, str) and testid not in inspector.testids:
                missing_testids.append(testid)
                errors.append(f"{entry_id}: missing required data-testid={testid!r} in {rel_path_raw}")

    return {
        "id": entry_id,
        "title": entry.get("title"),
        "path": rel_path_raw,
        "step_count": entry.get("step_count"),
        "status": "PASS" if not errors else "FAIL",
        "bytes": actual_bytes,
        "sha256": actual_sha,
        "cdn_leaks": inspector.cdn_leaks,
        "missing_testids": missing_testids,
        "hardware_rehearsal_status": entry.get("hardware_rehearsal_status"),
        "errors": errors,
    }


def verify_bundle(repo_root: Path) -> dict[str, Any]:
    """Verify the rehearsal offline fallback bundle under repo_root."""
    root = Path(repo_root).resolve()
    bundle_dir = root / BUNDLE_REL_DIR
    manifest_path = bundle_dir / "manifest.json"
    errors: list[str] = []

    if not manifest_path.is_file():
        errors.append(f"manifest not found: {BUNDLE_REL_DIR / 'manifest.json'}")
        return {
            "status": "FAIL",
            "bundle_dir": str(BUNDLE_REL_DIR),
            "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
            "offline_fallback_ready": 0,
            "total_cases": 0,
            "hub": None,
            "cases": [],
            "hardware_rehearsal_status": "unknown",
            "errors": errors,
        }

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append(f"manifest.json is not valid UTF-8 JSON: {exc}")
        return {
            "status": "FAIL",
            "bundle_dir": str(BUNDLE_REL_DIR),
            "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
            "offline_fallback_ready": 0,
            "total_cases": 0,
            "hub": None,
            "cases": [],
            "hardware_rehearsal_status": "unknown",
            "errors": errors,
        }

    if not isinstance(manifest, dict):
        errors.append("manifest root must be a JSON object")
        return {
            "status": "FAIL",
            "bundle_dir": str(BUNDLE_REL_DIR),
            "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
            "offline_fallback_ready": 0,
            "total_cases": 0,
            "hub": None,
            "cases": [],
            "hardware_rehearsal_status": "unknown",
            "errors": errors,
        }

    if manifest.get("schema_version") != 1:
        errors.append("manifest schema_version must be 1")
    if manifest.get("offline_ready") is not True:
        errors.append("manifest offline_ready must be true")

    hub_result = _verify_html_entry(manifest.get("hub"), bundle_dir, "hub")
    errors.extend(hub_result["errors"])

    raw_cases = manifest.get("cases")
    case_results: list[dict[str, Any]] = []
    if not isinstance(raw_cases, list) or not raw_cases:
        errors.append("manifest cases must be a non-empty list")
    else:
        for idx, case_entry in enumerate(raw_cases, start=1):
            case_res = _verify_html_entry(case_entry, bundle_dir, f"case-{idx}")
            case_results.append(case_res)
            errors.extend(case_res["errors"])

    ready_cases = sum(1 for c in case_results if c["status"] == "PASS")
    total_cases = len(case_results)
    status = "PASS" if not errors and total_cases > 0 else "FAIL"

    return {
        "status": status,
        "bundle_dir": str(BUNDLE_REL_DIR),
        "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
        "offline_fallback_ready": ready_cases,
        "total_cases": total_cases,
        "hub": hub_result,
        "cases": case_results,
        "hardware_rehearsal_status": str(
            manifest.get("hardware_rehearsal_status") or "pending_live_hardware_recording"
        ),
        "errors": errors,
    }


def _format_human_report(summary: dict[str, Any]) -> str:
    lines = [
        f"Rehearsal Offline Fallback Bundle Verification: {summary['status']}",
        f"Bundle: {summary['bundle_dir']}",
        f"Offline Fallback Decks Ready: {summary['offline_fallback_ready']}/{summary['total_cases']}",
        f"Live Hardware Rehearsal Status: {summary['hardware_rehearsal_status']} (honest boundary: offline deck pass != live WPS/Doubao hardware recording)",
        "",
    ]

    hub = summary.get("hub")
    if isinstance(hub, dict):
        lines.append(
            f"[HUB]  {hub['status']:4s} | {hub.get('path')} | {hub.get('bytes')} B | "
            f"sha256={str(hub.get('sha256'))[:12]}... | cdn_leaks={len(hub.get('cdn_leaks', []))}"
        )

    for case in summary.get("cases", []):
        lines.append(
            f"[CASE] {case['status']:4s} | {case.get('path')} | {case.get('bytes')} B | "
            f"sha256={str(case.get('sha256'))[:12]}... | cdn_leaks={len(case.get('cdn_leaks', []))}"
        )

    if summary["errors"]:
        lines.append("")
        lines.append("Errors:")
        for err in summary["errors"]:
            lines.append(f"  - {err}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify AI History Lecture offline fallback rehearsal decks and manifest."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=ROOT,
        help="Repository root directory (defaults to parent of tools/).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary.",
    )
    args = parser.parse_args(argv)

    summary = verify_bundle(args.repo_root)
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(_format_human_report(summary))

    return 0 if summary["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
