#!/usr/bin/env python3
"""Validate the JSON-compatible YAML source manifest using only Python's stdlib.

Usage:
  python3 tools/check_sources.py          # validate records and report pending sources
  python3 tools/check_sources.py --strict # exit nonzero while any source needs verification

The manifest deliberately stays within JSON syntax, which is a valid YAML 1.2 subset.
This keeps validation dependency-free and avoids silently accepting unsupported YAML features.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "sources.yaml"
AUDIT_DOC = ROOT / "outputs" / "ai-history-lecture" / "来源与成稿审计.md"
ALLOWED_STATUSES = {
    "verified_external_revision",
    "verified_primary_web",
    "needs_verification",
}
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ALLOWED_SCOPES = {
    "private_local_only",
    "local_checkout_only",
    "local_checkout_only_unverified",
    "public_web",
    "incomplete_citation",
}


class Validation:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.pending: list[str] = []

    def error(self, message: str) -> None:
        self.errors.append(message)

    def warning(self, message: str) -> None:
        self.pending.append(message)


def read_manifest(path: Path, result: Validation) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        result.error(f"manifest not found: {path.relative_to(ROOT)}")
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


def validate_source(source: Any, index: int, result: Validation) -> str | None:
    if not isinstance(source, dict):
        result.error(f"sources[{index}] must be an object")
        return None

    source_id = source.get("id")
    if not isinstance(source_id, str) or not source_id.strip():
        result.error(f"sources[{index}].id must be a non-empty string")
        source_id = None

    for field in ("title", "kind", "status", "verification_scope", "boundary"):
        if not isinstance(source.get(field), str) or not source[field].strip():
            result.error(f"{source_id or f'sources[{index}]'}.{field} must be a non-empty string")

    status = source.get("status")
    if status not in ALLOWED_STATUSES:
        result.error(f"{source_id or f'sources[{index}]'}.status is not supported: {status!r}")
    scope = source.get("verification_scope")
    if scope not in ALLOWED_SCOPES:
        result.error(f"{source_id or f'sources[{index}]'}.verification_scope is not supported: {scope!r}")

    locator = source.get("locator")
    revision = source.get("revision")
    claims = source.get("claims")
    used_in = source.get("used_in")
    if not isinstance(locator, dict):
        result.error(f"{source_id or f'sources[{index}]'}.locator must be an object")
        locator = {}
    if not isinstance(revision, dict):
        result.error(f"{source_id or f'sources[{index}]'}.revision must be an object")
        revision = {}
    if not isinstance(claims, list) or not claims or any(not isinstance(item, str) or not item.strip() for item in claims):
        result.error(f"{source_id or f'sources[{index}]'}.claims must be a non-empty list of strings")
    if not isinstance(used_in, list) or not used_in or any(not isinstance(item, str) for item in used_in):
        result.error(f"{source_id or f'sources[{index}]'}.used_in must be a non-empty list of repository-relative paths")
        used_in = []

    for path_text in used_in:
        candidate = Path(path_text)
        if candidate.is_absolute() or ".." in candidate.parts:
            result.error(f"{source_id or f'sources[{index}]'}.used_in must stay inside the repository: {path_text}")
        elif not (ROOT / candidate).is_file():
            result.error(f"{source_id or f'sources[{index}]'}.used_in file not found: {path_text}")

    # Paths in the public manifest must not expose a workstation-specific home directory.
    for field in ("path", "paths", "filename"):
        value = locator.get(field)
        if isinstance(value, str) and (value.startswith("/") or "/Users/" in value):
            result.error(f"{source_id or f'sources[{index}]'}.locator.{field} must not contain an absolute workstation path")
        if isinstance(value, list):
            for entry in value:
                if not isinstance(entry, dict):
                    result.error(f"{source_id or f'sources[{index}]'}.locator.{field} entries must be objects")
                    continue
                path_value = entry.get("path")
                if not isinstance(path_value, str) or Path(path_value).is_absolute() or ".." in Path(path_value).parts:
                    result.error(f"{source_id or f'sources[{index}]'}.locator.{field} contains a non-relative path")

    if status == "verified_external_revision":
        if scope != "local_checkout_only":
            result.error(f"{source_id} external revision must be scoped to the local checkout")
        commit = revision.get("commit")
        if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
            result.error(f"{source_id}.revision.commit must be a 40-character commit SHA")
        if revision.get("working_tree") != "clean":
            result.error(f"{source_id} cannot be verified against a dirty external working tree")
        if not isinstance(locator.get("repository_alias"), str) or not locator["repository_alias"]:
            result.error(f"{source_id}.locator.repository_alias is required for an external revision")
        paths = locator.get("paths")
        if not isinstance(paths, list) or not paths:
            result.error(f"{source_id}.locator.paths must identify the evidence files")
    elif status == "verified_primary_web":
        if scope != "public_web":
            result.error(f"{source_id} primary web source must use public_web verification scope")
        url = locator.get("url")
        if not isinstance(url, str) or not url.startswith("https://"):
            result.error(f"{source_id}.locator.url must be an HTTPS URL")
        if not isinstance(revision.get("retrieved_at"), str) or not DATE_RE.fullmatch(revision["retrieved_at"]):
            result.error(f"{source_id}.revision.retrieved_at must use YYYY-MM-DD")
    elif status == "needs_verification":
        result.warning(f"{source_id}: needs verification — {source.get('boundary', '').strip()}")

    return source_id


def validate_audit_references(path: Path, known_ids: set[str], result: Validation) -> set[str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        result.error(f"audit document not found: {path.relative_to(ROOT)}")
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
            result.error(f"{path.relative_to(ROOT)}:{line_number}: source ID marker has no backticked IDs")
        for source_id in ids:
            if source_id not in known_ids:
                result.error(f"{path.relative_to(ROOT)}:{line_number}: unknown source ID {source_id!r}")
            found.add(source_id)

    if not found:
        result.error(f"{path.relative_to(ROOT)} has no ‘来源记录 ID’ references")
    missing = known_ids - found
    for source_id in sorted(missing):
        result.error(f"source {source_id!r} is not linked from {path.relative_to(ROOT)}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail when any source still needs verification")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="manifest path (default: sources.yaml)")
    parser.add_argument("--audit", type=Path, default=AUDIT_DOC, help="source audit Markdown path")
    args = parser.parse_args()

    result = Validation()
    data = read_manifest(args.manifest, result)
    if data is None:
        for error in result.errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    ids: set[str] = set()
    records = data["sources"]
    for index, source in enumerate(records):
        source_id = validate_source(source, index, result)
        if source_id:
            if source_id in ids:
                result.error(f"duplicate source id: {source_id}")
            ids.add(source_id)

    validate_audit_references(args.audit, ids, result)

    for error in result.errors:
        print(f"ERROR: {error}", file=sys.stderr)
    for warning in result.pending:
        print(f"PENDING: {warning}")

    public_count = sum(1 for source in records if isinstance(source, dict) and source.get("verification_scope") == "public_web" and source.get("status") == "verified_primary_web")
    local_revision_count = sum(1 for source in records if isinstance(source, dict) and source.get("verification_scope") == "local_checkout_only" and source.get("status") == "verified_external_revision")
    print(f"Checked {len(records)} sources: {public_count} publicly locatable, {local_revision_count} fixed local checkout only, {len(result.pending)} pending verification, {len(result.errors)} errors.")

    if result.errors or (args.strict and result.pending):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
