#!/usr/bin/env python3
"""Verify the offline fallback rehearsal bundle, screenshots, and revalidation policy.

Pure Python standard-library verifier checking:
  1. outputs/ai-history-lecture/offline-fallback/manifest.json exists and parses cleanly.
  2. Hub page and all case HTML files exist inside the bundle directory and are non-empty.
  3. Exact SHA-256 checksums (and declared byte counts) match the manifest.
  4. Zero external CDN dependencies (http://, https://, or protocol-relative // links in
     <script>, <link>, <img>, <iframe>, <source>, <audio>, <video>, or CSS url()/@import).
  5. Declared required data-testid attributes exist in each HTML file.
  6. Registered screenshots in manifest.json exist, have valid PNG magic signatures,
     and match declared byte sizes and SHA-256 checksums.
  7. outputs/ai-history-lecture/rehearsal-evidence.json (when present) declares a valid
     mandatory revalidation policy (>= 4 triggers) and all 3 cases with pinned commits
     and non-empty screenshot references.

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
EVIDENCE_REL_PATH = Path("outputs") / "ai-history-lecture" / "rehearsal-evidence.json"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{7,40}$", re.IGNORECASE)
VALID_SCREENSHOT_KINDS = frozenset({"live_public_surface", "offline_fallback_step"})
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


def _verify_screenshot_entry(entry: Any, bundle_dir: Path, label: str) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(entry, dict):
        return {
            "id": label,
            "case_id": None,
            "title": None,
            "path": None,
            "kind": None,
            "captured_at": None,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "valid_png": False,
            "errors": [f"{label}: screenshot manifest entry must be an object"],
        }

    entry_id = str(entry.get("id") or label)
    case_id = entry.get("case_id")
    title = entry.get("title")
    rel_path_raw = entry.get("path")
    expected_sha = entry.get("sha256")
    expected_bytes = entry.get("bytes")
    kind = entry.get("kind")
    captured_at = entry.get("captured_at")

    if not isinstance(case_id, str) or not case_id.strip():
        errors.append(f"{entry_id}: screenshot case_id must be a non-empty string")
    if not isinstance(title, str) or not title.strip():
        errors.append(f"{entry_id}: screenshot title must be a non-empty string")
    if kind not in VALID_SCREENSHOT_KINDS:
        errors.append(
            f"{entry_id}: screenshot kind must be one of {sorted(VALID_SCREENSHOT_KINDS)}, got {kind!r}"
        )
    if not isinstance(captured_at, str) or not captured_at.strip():
        errors.append(f"{entry_id}: screenshot captured_at must be a non-empty date string")

    if not isinstance(rel_path_raw, str) or not rel_path_raw.strip():
        errors.append(f"{entry_id}: screenshot path must be a non-empty relative string")
        return {
            "id": entry_id,
            "case_id": case_id,
            "title": title,
            "path": None,
            "kind": kind,
            "captured_at": captured_at,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "valid_png": False,
            "errors": errors,
        }

    rel_path = Path(rel_path_raw)
    if rel_path.is_absolute() or ".." in rel_path.parts:
        errors.append(f"{entry_id}: screenshot path must stay inside offline-fallback directory: {rel_path_raw}")
        return {
            "id": entry_id,
            "case_id": case_id,
            "title": title,
            "path": rel_path_raw,
            "kind": kind,
            "captured_at": captured_at,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "valid_png": False,
            "errors": errors,
        }

    target_file = bundle_dir / rel_path
    if not target_file.is_file():
        errors.append(f"{entry_id}: referenced screenshot file not found: {rel_path_raw}")
        return {
            "id": entry_id,
            "case_id": case_id,
            "title": title,
            "path": rel_path_raw,
            "kind": kind,
            "captured_at": captured_at,
            "status": "FAIL",
            "bytes": 0,
            "sha256": None,
            "valid_png": False,
            "errors": errors,
        }

    raw_bytes = target_file.read_bytes()
    actual_bytes = len(raw_bytes)
    actual_sha = _sha256_bytes(raw_bytes)
    valid_png = actual_bytes >= len(PNG_SIGNATURE) and raw_bytes.startswith(PNG_SIGNATURE)

    if actual_bytes == 0:
        errors.append(f"{entry_id}: screenshot file is empty: {rel_path_raw}")
    if not valid_png:
        errors.append(f"{entry_id}: screenshot file does not have a valid PNG signature: {rel_path_raw}")

    if not isinstance(expected_sha, str) or not SHA256_RE.match(expected_sha):
        errors.append(f"{entry_id}: screenshot manifest sha256 must be a 64-char lowercase hex string")
    elif actual_sha != expected_sha:
        errors.append(
            f"{entry_id}: screenshot SHA-256 mismatch for {rel_path_raw} "
            f"(expected {expected_sha}, got {actual_sha})"
        )

    if not isinstance(expected_bytes, int) or expected_bytes <= 0:
        errors.append(f"{entry_id}: screenshot manifest bytes must be a positive integer")
    elif actual_bytes != expected_bytes:
        errors.append(
            f"{entry_id}: screenshot byte size mismatch for {rel_path_raw} "
            f"(expected {expected_bytes}, got {actual_bytes})"
        )

    return {
        "id": entry_id,
        "case_id": case_id,
        "title": title,
        "path": rel_path_raw,
        "kind": kind,
        "captured_at": captured_at,
        "status": "PASS" if not errors else "FAIL",
        "bytes": actual_bytes,
        "sha256": actual_sha,
        "valid_png": valid_png,
        "errors": errors,
    }


def _verify_rehearsal_evidence(
    repo_root: Path,
    bundle_dir: Path,
    manifest_case_ids: set[str],
    manifest_screenshot_paths: set[str],
) -> tuple[bool, bool, dict[str, Any] | None, list[str]]:
    """Validate outputs/ai-history-lecture/rehearsal-evidence.json when present."""
    evidence_path = repo_root / EVIDENCE_REL_PATH
    if not evidence_path.is_file():
        return False, False, None, []

    errors: list[str] = []
    try:
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return True, False, None, [f"rehearsal-evidence.json is not valid UTF-8 JSON: {exc}"]

    if not isinstance(evidence, dict):
        return True, False, None, ["rehearsal-evidence.json root must be a JSON object"]

    if evidence.get("schema_version") != 1:
        errors.append("rehearsal-evidence.json schema_version must be 1")

    policy = evidence.get("revalidation_policy")
    revalidation_policy_present = False
    if not isinstance(policy, dict):
        errors.append("rehearsal-evidence.json must contain a revalidation_policy object")
    else:
        if policy.get("mandatory") is not True:
            errors.append("rehearsal-evidence.json revalidation_policy.mandatory must be true")
        max_days = policy.get("max_validity_days")
        if not isinstance(max_days, int) or isinstance(max_days, bool) or max_days <= 0:
            errors.append("rehearsal-evidence.json revalidation_policy.max_validity_days must be a positive integer")
        triggers = policy.get("triggers")
        if not isinstance(triggers, list) or len(triggers) < 4:
            errors.append("rehearsal-evidence.json revalidation_policy.triggers must contain at least 4 triggers")
        else:
            valid_triggers = 0
            for idx, trig in enumerate(triggers, start=1):
                if not isinstance(trig, dict):
                    errors.append(f"revalidation_policy.triggers[{idx}] must be an object")
                    continue
                if (
                    isinstance(trig.get("id"), str)
                    and trig["id"].strip()
                    and isinstance(trig.get("label"), str)
                    and trig["label"].strip()
                    and isinstance(trig.get("action"), str)
                    and trig["action"].strip()
                ):
                    valid_triggers += 1
                else:
                    errors.append(
                        f"revalidation_policy.triggers[{idx}] must define non-empty id, label, and action"
                    )
            if (
                policy.get("mandatory") is True
                and isinstance(max_days, int)
                and not isinstance(max_days, bool)
                and max_days > 0
                and valid_triggers >= 4
            ):
                revalidation_policy_present = True

    cases = evidence.get("cases")
    if not isinstance(cases, list) or len(cases) < 3:
        errors.append("rehearsal-evidence.json cases must list all 3 rehearsal cases")
    else:
        seen_ids: set[str] = set()
        for idx, case in enumerate(cases, start=1):
            if not isinstance(case, dict):
                errors.append(f"rehearsal-evidence.json cases[{idx}] must be an object")
                continue
            cid = case.get("id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"rehearsal-evidence.json cases[{idx}].id must be a non-empty string")
                continue
            seen_ids.add(cid)

            pinned_commit = case.get("pinned_commit")
            if not isinstance(pinned_commit, str) or not COMMIT_SHA_RE.match(pinned_commit.strip()):
                errors.append(f"rehearsal-evidence.json case {cid}: pinned_commit must be a valid git hex SHA")

            case_shots = case.get("screenshots")
            if not isinstance(case_shots, list) or not case_shots:
                errors.append(f"rehearsal-evidence.json case {cid}: screenshots must be a non-empty list")
            else:
                for shot in case_shots:
                    if not isinstance(shot, str) or not shot.strip():
                        errors.append(f"rehearsal-evidence.json case {cid}: screenshot path must be non-empty string")
                        continue
                    shot_rel = Path(shot)
                    if shot_rel.is_absolute() or ".." in shot_rel.parts:
                        errors.append(f"rehearsal-evidence.json case {cid}: invalid screenshot path {shot!r}")
                        continue
                    if manifest_screenshot_paths and shot not in manifest_screenshot_paths:
                        errors.append(
                            f"rehearsal-evidence.json case {cid}: screenshot {shot!r} not registered in manifest.json"
                        )
                    elif not (bundle_dir / shot_rel).is_file():
                        errors.append(
                            f"rehearsal-evidence.json case {cid}: screenshot file missing on disk: {shot!r}"
                        )

        missing_case_ids = sorted(manifest_case_ids - seen_ids)
        if missing_case_ids:
            errors.append(
                f"rehearsal-evidence.json missing manifest cases: {', '.join(missing_case_ids)}"
            )

    return True, revalidation_policy_present, evidence, errors


def verify_bundle(repo_root: Path) -> dict[str, Any]:
    """Verify the rehearsal offline fallback bundle under repo_root."""
    root = Path(repo_root).resolve()
    bundle_dir = root / BUNDLE_REL_DIR
    manifest_path = bundle_dir / "manifest.json"
    errors: list[str] = []

    def _fail_early(err_msg: str) -> dict[str, Any]:
        return {
            "status": "FAIL",
            "bundle_dir": str(BUNDLE_REL_DIR),
            "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
            "offline_fallback_ready": 0,
            "total_cases": 0,
            "screenshots_verified": 0,
            "screenshots_total": 0,
            "revalidation_policy_present": False,
            "rehearsal_evidence_present": False,
            "rehearsal_evidence": None,
            "hub": None,
            "cases": [],
            "screenshots": [],
            "hardware_rehearsal_status": "unknown",
            "errors": [err_msg],
        }

    if not manifest_path.is_file():
        return _fail_early(f"manifest not found: {BUNDLE_REL_DIR / 'manifest.json'}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return _fail_early(f"manifest.json is not valid UTF-8 JSON: {exc}")

    if not isinstance(manifest, dict):
        return _fail_early("manifest root must be a JSON object")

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

    screenshot_results: list[dict[str, Any]] = []
    if "screenshots" in manifest:
        raw_screenshots = manifest.get("screenshots")
        if not isinstance(raw_screenshots, list):
            errors.append("manifest screenshots must be a list")
        else:
            for idx, shot_entry in enumerate(raw_screenshots, start=1):
                shot_res = _verify_screenshot_entry(shot_entry, bundle_dir, f"screenshot-{idx}")
                screenshot_results.append(shot_res)
                errors.extend(shot_res["errors"])

    manifest_case_ids = {c["id"] for c in case_results if isinstance(c.get("id"), str)}
    manifest_screenshot_paths = {
        s["path"] for s in screenshot_results if isinstance(s.get("path"), str)
    }

    (
        rehearsal_evidence_present,
        revalidation_policy_present,
        rehearsal_evidence,
        evidence_errors,
    ) = _verify_rehearsal_evidence(
        root,
        bundle_dir,
        manifest_case_ids,
        manifest_screenshot_paths,
    )
    errors.extend(evidence_errors)

    ready_cases = sum(1 for c in case_results if c["status"] == "PASS")
    total_cases = len(case_results)
    screenshots_verified = sum(1 for s in screenshot_results if s["status"] == "PASS")
    screenshots_total = len(screenshot_results)
    status = "PASS" if not errors and total_cases > 0 else "FAIL"

    return {
        "status": status,
        "bundle_dir": str(BUNDLE_REL_DIR),
        "manifest_path": str(BUNDLE_REL_DIR / "manifest.json"),
        "offline_fallback_ready": ready_cases,
        "total_cases": total_cases,
        "screenshots_verified": screenshots_verified,
        "screenshots_total": screenshots_total,
        "revalidation_policy_present": revalidation_policy_present,
        "rehearsal_evidence_present": rehearsal_evidence_present,
        "rehearsal_evidence": rehearsal_evidence,
        "hub": hub_result,
        "cases": case_results,
        "screenshots": screenshot_results,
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
        f"Evidence Screenshots Verified: {summary['screenshots_verified']}/{summary['screenshots_total']}",
        f"Rehearsal Evidence JSON: {'present' if summary['rehearsal_evidence_present'] else 'absent'} | "
        f"Mandatory Revalidation Policy: {'present' if summary['revalidation_policy_present'] else 'absent'}",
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

    for shot in summary.get("screenshots", []):
        lines.append(
            f"[SHOT] {shot['status']:4s} | {shot.get('path')} | {shot.get('bytes')} B | "
            f"sha256={str(shot.get('sha256'))[:12]}... | png={shot.get('valid_png')} | kind={shot.get('kind')}"
        )

    if summary["errors"]:
        lines.append("")
        lines.append("Errors:")
        for err in summary["errors"]:
            lines.append(f"  - {err}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Verify AI History Lecture offline fallback rehearsal decks, screenshots, and evidence manifest."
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
