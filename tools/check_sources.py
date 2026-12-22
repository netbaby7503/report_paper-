#!/usr/bin/env python3
"""Validate the JSON-compatible YAML source manifest using only Python's stdlib.

Usage:
  python3 tools/check_sources.py          # validate records and report verified/pending counts
  python3 tools/check_sources.py --json   # emit machine-readable JSON validation summary
  python3 tools/check_sources.py --strict # exit nonzero while any source needs verification

The manifest deliberately stays within JSON syntax, which is a valid YAML 1.2 subset.
This keeps validation dependency-free and avoids silently accepting unsupported YAML features.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources.yaml"
AUDIT_DOC = ROOT / "outputs" / "ai-history-lecture" / "来源与成稿审计.md"

VERIFIED_STATUSES = {
    "verified_primary_web",
    "verified_bibliographic",
    "verified_repo_snapshot",
    "verified_private_hash",
    "verified_external_revision",
}
ALLOWED_STATUSES = VERIFIED_STATUSES | {"needs_verification"}
ALLOWED_SCOPES = {
    "public_web",
    "published_bibliography",
    "external_repo_snapshot",
    "local_checkout_only",
    "local_checkout_only_unverified",
    "private_local_only",
    "incomplete_citation",
    "author_judgment_only",
}

COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")


class Validation:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.pending: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warning(self, message: str) -> None:
        self.pending.append(message)


def _contains_workstation_path(value: str) -> bool:
    return (
        value.startswith("/")
        or "/Users/" in value
        or "/home/" in value
        or "\\Users\\" in value
        or bool(WINDOWS_ABS_RE.match(value))
    )


def _display_path(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return str(path)


def read_manifest(path: Path, result: Validation, repo_root: Path = ROOT) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        result.error(f"manifest not found: {_display_path(path, repo_root)}")
        return None
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        result.error(f"manifest must be valid UTF-8 JSON-compatible YAML: {exc}")
        return None

    if not isinstance(data, dict):
        result.error("manifest root must be an object")
        return None
    if data.get("schema_version") != 1:
        result.error("schema_version must be 1")
    if not isinstance(data.get("sources"), list):
        result.error("sources must be a list")
        return None
    return data


def _validate_repo_paths(source_id: str, paths: Any, result: Validation) -> None:
    if not isinstance(paths, list) or not paths:
        result.error(f"{source_id}.locator.paths must identify the evidence files")
        return
    for entry in paths:
        if not isinstance(entry, dict):
            result.error(f"{source_id}.locator.paths entries must be objects")
            continue
        path_value = entry.get("path")
        if (
            not isinstance(path_value, str)
            or not path_value.strip()
            or Path(path_value).is_absolute()
            or ".." in Path(path_value).parts
            or _contains_workstation_path(path_value)
        ):
            result.error(f"{source_id}.locator.paths contains a non-relative path")


def validate_source(
    source: Any,
    index: int,
    result: Validation,
    repo_root: Path = ROOT,
) -> str | None:
    if not isinstance(source, dict):
        result.error(f"sources[{index}] must be an object")
        return None

    source_id = source.get("id")
    if not isinstance(source_id, str) or not source_id.strip():
        result.error(f"sources[{index}].id must be a non-empty string")
        source_id = None
    label = source_id or f"sources[{index}]"

    for field in ("title", "kind", "status", "verification_scope", "boundary"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            result.error(f"{label}.{field} must be a non-empty string")

    status = source.get("status")
    if status not in ALLOWED_STATUSES:
        result.error(f"{label}.status is not supported: {status!r}")
    scope = source.get("verification_scope")
    if scope not in ALLOWED_SCOPES:
        result.error(f"{label}.verification_scope is not supported: {scope!r}")

    locator = source.get("locator")
    revision = source.get("revision")
    claims = source.get("claims")
    used_in = source.get("used_in")
    if not isinstance(locator, dict):
        result.error(f"{label}.locator must be an object")
        locator = {}
    if not isinstance(revision, dict):
        result.error(f"{label}.revision must be an object")
        revision = {}
    if not isinstance(claims, list) or not claims or any(not isinstance(item, str) or not item.strip() for item in claims):
        result.error(f"{label}.claims must be a non-empty list of strings")
    if not isinstance(used_in, list) or not used_in or any(not isinstance(item, str) for item in used_in):
        result.error(f"{label}.used_in must be a non-empty list of repository-relative paths")
        used_in = []

    for path_text in used_in:
        candidate = Path(path_text)
        if candidate.is_absolute() or ".." in candidate.parts:
            result.error(f"{label}.used_in must stay inside the repository: {path_text}")
        elif not (repo_root / candidate).is_file():
            result.error(f"{label}.used_in file not found: {path_text}")

    # Paths in the public manifest must never expose a workstation-specific home directory.
    for field, value in locator.items():
        if field == "url":
            continue
        if isinstance(value, str) and _contains_workstation_path(value):
            result.error(f"{label}.locator.{field} must not contain an absolute workstation path")
        if field == "paths" and isinstance(value, list):
            for entry in value:
                if not isinstance(entry, dict):
                    result.error(f"{label}.locator.paths entries must be objects")
                    continue
                path_value = entry.get("path")
                if (
                    not isinstance(path_value, str)
                    or not path_value.strip()
                    or Path(path_value).is_absolute()
                    or ".." in Path(path_value).parts
                    or _contains_workstation_path(path_value)
                ):
                    result.error(f"{label}.locator.paths contains a non-relative path")

    if status == "verified_primary_web":
        if scope != "public_web":
            result.error(f"{label} primary web source must use public_web verification scope")
        url = locator.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            result.error(f"{label}.locator.url must be an HTTPS URL")
        if not isinstance(revision.get("retrieved_at"), str) or not DATE_RE.fullmatch(revision["retrieved_at"]):
            result.error(f"{label}.revision.retrieved_at must use YYYY-MM-DD")

    elif status == "verified_bibliographic":
        if scope != "published_bibliography":
            result.error(f"{label} bibliographic source must use published_bibliography verification scope")
        for bib_field in ("author", "title", "edition", "publisher"):
            val = locator.get(bib_field)
            if not isinstance(val, str) or not val.strip():
                result.error(f"{label}.locator.{bib_field} must be a non-empty string for verified_bibliographic")
        if not isinstance(revision.get("retrieved_at"), str) or not DATE_RE.fullmatch(revision["retrieved_at"]):
            result.error(f"{label}.revision.retrieved_at must use YYYY-MM-DD")

    elif status == "verified_repo_snapshot":
        if scope != "external_repo_snapshot":
            result.error(f"{label} repo snapshot must use external_repo_snapshot verification scope")
        url = locator.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            result.error(f"{label}.locator.url must be an HTTPS repository URL")
        if not isinstance(locator.get("repository_alias"), str) or not locator["repository_alias"].strip():
            result.error(f"{label}.locator.repository_alias is required for verified_repo_snapshot")
        _validate_repo_paths(label, locator.get("paths"), result)
        commit = revision.get("commit")
        if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
            result.error(f"{label}.revision.commit must be a 40-character commit SHA")
        working_tree = revision.get("working_tree")
        if working_tree == "clean":
            pass
        elif working_tree == "clean_at_release_tag":
            release_tag = revision.get("release_tag")
            if not isinstance(release_tag, str) or not release_tag.strip():
                result.error(
                    f"{label}.revision.release_tag must be a non-empty string when working_tree is 'clean_at_release_tag'"
                )
            release_url = locator.get("release_url")
            if release_url is not None and (
                not isinstance(release_url, str) or not release_url.startswith("https://")
            ):
                result.error(f"{label}.locator.release_url must be an HTTPS URL when provided")
            tag_object = revision.get("tag_object")
            if tag_object is not None and (
                not isinstance(tag_object, str) or not COMMIT_RE.fullmatch(tag_object)
            ):
                result.error(f"{label}.revision.tag_object must be a 40-character SHA when provided")
        else:
            result.error(f"{label} cannot be verified_repo_snapshot against a non-clean working tree")
        if not isinstance(revision.get("retrieved_at"), str) or not DATE_RE.fullmatch(revision["retrieved_at"]):
            result.error(f"{label}.revision.retrieved_at must use YYYY-MM-DD")

    elif status == "verified_private_hash":
        if scope != "private_local_only":
            result.error(f"{label} private hash source must use private_local_only verification scope")
        filename = locator.get("filename")
        if (
            not isinstance(filename, str)
            or not filename.strip()
            or "/" in filename
            or "\\" in filename
            or ".." in filename
        ):
            result.error(f"{label}.locator.filename must be a basename without directory segments")
        if locator.get("path") is not None:
            result.error(f"{label}.locator.path must be null for verified_private_hash to preserve privacy")
        sha256 = revision.get("sha256")
        if not isinstance(sha256, str) or not SHA256_RE.fullmatch(sha256):
            result.error(f"{label}.revision.sha256 must be a 64-character lowercase hex SHA-256 digest")
        if not isinstance(revision.get("retrieved_at"), str) or not DATE_RE.fullmatch(revision["retrieved_at"]):
            result.error(f"{label}.revision.retrieved_at must use YYYY-MM-DD")

    elif status == "verified_external_revision":
        if scope != "local_checkout_only":
            result.error(f"{label} external revision must be scoped to the local checkout")
        commit = revision.get("commit")
        if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
            result.error(f"{label}.revision.commit must be a 40-character commit SHA")
        if revision.get("working_tree") != "clean":
            result.error(f"{label} cannot be verified against a dirty external working tree")
        if not isinstance(locator.get("repository_alias"), str) or not locator["repository_alias"]:
            result.error(f"{label}.locator.repository_alias is required for an external revision")
        _validate_repo_paths(label, locator.get("paths"), result)

    elif status == "needs_verification":
        result.warning(f"{label}: needs verification — {source.get('boundary', '').strip()}")

    return source_id


def validate_audit_references(
    path: Path,
    known_ids: set[str],
    result: Validation,
    repo_root: Path = ROOT,
) -> set[str]:
    display = _display_path(path, repo_root)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        result.error(f"audit document not found: {display}")
        return set()

    found: set[str] = set()
    tag = re.compile(r"来源记录 ID[:：]\s*(.*)")
    # Source IDs use lowercase hyphenated slugs. Other inline code on the same
    # line (paths, commits, URLs, or the manifest filename) is locator detail,
    # not an ID reference.
    source_id_token = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")
    for line_number, line in enumerate(lines, start=1):
        match = tag.search(line)
        if not match:
            continue
        ids = source_id_token.findall(match.group(1))
        if not ids:
            result.error(f"{display}:{line_number}: source ID marker has no backticked IDs")
        for source_id in ids:
            if source_id not in known_ids:
                result.error(f"{display}:{line_number}: unknown source ID {source_id!r}")
            found.add(source_id)

    if not found:
        result.error(f"{display} has no ‘来源记录 ID’ references")
    missing = known_ids - found
    for source_id in sorted(missing):
        result.error(f"source {source_id!r} is not linked from {display}")
    return found


def check_manifest(
    manifest_path: Path = MANIFEST,
    audit_path: Path = AUDIT_DOC,
    repo_root: Path = ROOT,
) -> dict[str, Any]:
    """Run full manifest and audit-document validation and return structured results."""
    result = Validation()
    data = read_manifest(manifest_path, result, repo_root=repo_root)
    if data is None:
        return {
            "ok": False,
            "manifest": _display_path(manifest_path, repo_root),
            "audit": _display_path(audit_path, repo_root),
            "total": 0,
            "verified": 0,
            "pending": 0,
            "errors": len(result.errors),
            "by_status": {},
            "pending_items": [],
            "error_items": list(result.errors),
        }

    ids: set[str] = set()
    records = data["sources"]
    status_counts: Counter[str] = Counter()
    for index, source in enumerate(records):
        source_id = validate_source(source, index, result, repo_root=repo_root)
        if isinstance(source, dict) and isinstance(source.get("status"), str):
            status_counts[source["status"]] += 1
        if source_id:
            if source_id in ids:
                result.error(f"duplicate source id: {source_id}")
            ids.add(source_id)

    validate_audit_references(audit_path, ids, result, repo_root=repo_root)

    verified_count = sum(
        count for st, count in status_counts.items() if st in VERIFIED_STATUSES
    )
    return {
        "ok": len(result.errors) == 0,
        "manifest": _display_path(manifest_path, repo_root),
        "audit": _display_path(audit_path, repo_root),
        "total": len(records),
        "verified": verified_count,
        "pending": len(result.pending),
        "errors": len(result.errors),
        "by_status": dict(sorted(status_counts.items())),
        "pending_items": list(result.pending),
        "error_items": list(result.errors),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail when any source still needs verification")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit machine-readable JSON output")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="manifest path (default: sources.yaml)")
    parser.add_argument("--audit", type=Path, default=AUDIT_DOC, help="source audit Markdown path")
    args = parser.parse_args(argv)

    summary = check_manifest(args.manifest, args.audit, repo_root=ROOT)
    strict_ok = summary["errors"] == 0 and (not args.strict or summary["pending"] == 0)

    if args.as_json:
        payload = dict(summary)
        payload["strict"] = args.strict
        payload["ok"] = strict_ok
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if strict_ok else 1

    for error in summary["error_items"]:
        print(f"ERROR: {error}", file=sys.stderr)
    for warning in summary["pending_items"]:
        print(f"PENDING: {warning}")

    by_status = summary["by_status"]
    breakdown_parts: list[str] = []
    for st, label in (
        ("verified_primary_web", "primary_web"),
        ("verified_bibliographic", "bibliographic"),
        ("verified_repo_snapshot", "repo_snapshot"),
        ("verified_private_hash", "private_hash"),
        ("verified_external_revision", "external_revision"),
    ):
        count = by_status.get(st, 0)
        if count:
            breakdown_parts.append(f"{count} {label}")
    breakdown = f" ({', '.join(breakdown_parts)})" if breakdown_parts else ""
    print(
        f"Checked {summary['total']} sources: {summary['verified']} verified{breakdown}, "
        f"{summary['pending']} pending verification, {summary['errors']} errors."
    )

    return 0 if strict_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
