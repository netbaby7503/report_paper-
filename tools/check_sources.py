#!/usr/bin/env python3
"""Validate the JSON-compatible YAML source manifest and bidirectional references using only Python's stdlib.

Usage:
  python3 tools/check_sources.py          # validate records, references, and report verified/pending counts
  python3 tools/check_sources.py --json   # emit machine-readable JSON validation summary
  python3 tools/check_sources.py --strict # exit nonzero while any source needs verification or fails checks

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
    "verified_author_framing",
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
    "author_analytical_framing",
}

COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WINDOWS_ABS_RE = re.compile(r"^[A-Za-z]:[\\/]")

# Inline citation anchors supported in Markdown manuscripts:
#   <!-- source_id: id1, id2 -->
#   [ref: id1] / [source_id: id1]
HTML_SOURCE_ID_RE = re.compile(
    r"<!--\s*source_ids?\s*[:：]\s*(.*?)\s*-->",
    re.IGNORECASE,
)
BRACKET_SOURCE_ID_RE = re.compile(
    r"\[\s*(?:ref|source_ids?)\s*[:：]\s*([^\]]+?)\s*\]",
    re.IGNORECASE,
)
BACKTICK_TOKEN_RE = re.compile(r"`([^`\n]+)`")

# Workstation absolute path leak detector (avoids matching URLs such as https://example.com/home/page).
WORKSTATION_PATH_LEAK_RE = re.compile(
    r"(?:(?<![A-Za-z0-9._:-])(?:/Users/|/home/)[^\s\"'<>`）)]*|(?<![A-Za-z0-9])[A-Za-z]:\\[^\s\"'<>`）)]*)"
)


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


def _is_non_empty_text_or_list(value: Any) -> bool:
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return bool(value) and all(isinstance(item, str) and bool(item.strip()) for item in value)
    return False


def _display_path(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _parse_citation_ids(raw: str) -> list[str]:
    tokens = re.split(r"[,，、;\s]+", raw.strip())
    ids: list[str] = []
    for token in tokens:
        cleaned = token.strip().strip("`'\"()")
        if cleaned:
            ids.append(cleaned)
    return ids


def _truncate(text: str, max_len: int = 240) -> str:
    compact = " ".join(text.split())
    if len(compact) <= max_len:
        return compact
    return compact[: max_len - 3] + "..."


def _strip_citation_anchors(text: str) -> str:
    stripped = HTML_SOURCE_ID_RE.sub("", text)
    stripped = BRACKET_SOURCE_ID_RE.sub("", stripped)
    return stripped.strip()


def _extract_claim_context(lines: list[str], line_index_0: int) -> str:
    raw_line = lines[line_index_0].strip()
    if _strip_citation_anchors(raw_line):
        return _truncate(raw_line)

    # When the citation anchor sits on its own line, pull the adjacent claim line for context.
    for idx in range(line_index_0 - 1, -1, -1):
        candidate = lines[idx].strip()
        if candidate and _strip_citation_anchors(candidate):
            return _truncate(f"{candidate} {raw_line}")
    for idx in range(line_index_0 + 1, len(lines)):
        candidate = lines[idx].strip()
        if candidate and _strip_citation_anchors(candidate):
            return _truncate(f"{raw_line} {candidate}")
    return _truncate(raw_line)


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

    for bound_field in ("can_prove", "cannot_prove"):
        if not _is_non_empty_text_or_list(source.get(bound_field)):
            result.error(
                f"{label}.{bound_field} must be a non-empty string or list of non-empty strings"
            )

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
        if field == "url" or field.endswith("_url"):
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
        for bib_field in ("author", "title"):
            val = locator.get(bib_field)
            if not isinstance(val, str) or not val.strip():
                result.error(f"{label}.locator.{bib_field} must be a non-empty string for verified_bibliographic")
        has_publisher = isinstance(locator.get("publisher"), str) and bool(locator["publisher"].strip())
        has_edition = isinstance(locator.get("edition"), str) and bool(locator["edition"].strip())
        if not (has_publisher or has_edition):
            result.error(
                f"{label}.locator.publisher or {label}.locator.edition must be a non-empty string for verified_bibliographic"
            )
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

    elif status == "verified_author_framing":
        if scope != "author_analytical_framing":
            result.error(
                f"{label} author framing source must use author_analytical_framing verification scope"
            )
        for loc_key, loc_val in locator.items():
            if loc_key == "url" or loc_key.endswith("_url"):
                if loc_val is not None and (not isinstance(loc_val, str) or loc_val.strip()):
                    result.error(
                        f"{label}.locator.{loc_key} must be null for verified_author_framing "
                        "(must not claim an unverified external URL)"
                    )
        retrieved_at = revision.get("retrieved_at")
        if retrieved_at is not None and (
            not isinstance(retrieved_at, str) or not DATE_RE.fullmatch(retrieved_at)
        ):
            result.error(f"{label}.revision.retrieved_at must use YYYY-MM-DD when provided")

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


def scan_bidirectional_references(
    records: list[Any],
    known_ids: set[str],
    manifest_path: Path,
    result: Validation,
    repo_root: Path = ROOT,
) -> tuple[dict[str, Any], bool]:
    """Scan Markdown manuscripts for dangling citations, missing back-references, and workstation path leaks."""
    used_in_md_files: dict[str, Path] = {}
    all_scan_md_files: dict[str, Path] = {}
    source_used_in_map: list[tuple[str, list[str], list[str]]] = []
    has_missing_used_in_file = False

    for source in records:
        if not isinstance(source, dict):
            continue
        sid = source.get("id")
        claims = [
            item.strip()
            for item in (source.get("claims") or [])
            if isinstance(item, str) and item.strip()
        ]
        used_in = source.get("used_in") if isinstance(source.get("used_in"), list) else []
        valid_md_rels: list[str] = []
        for path_text in used_in:
            if not isinstance(path_text, str):
                has_missing_used_in_file = True
                continue
            candidate = Path(path_text)
            if candidate.is_absolute() or ".." in candidate.parts:
                has_missing_used_in_file = True
                continue
            abs_path = (repo_root / candidate).resolve()
            if not abs_path.is_file():
                has_missing_used_in_file = True
                continue
            rel_path = _display_path(abs_path, repo_root)
            if abs_path.suffix.lower() == ".md":
                valid_md_rels.append(rel_path)
                used_in_md_files[rel_path] = abs_path
                all_scan_md_files[rel_path] = abs_path
        if isinstance(sid, str) and sid.strip():
            source_used_in_map.append((sid.strip(), valid_md_rels, claims))

    # Also scan top-level outputs/ai-history-lecture/*.md when present in the repository.
    lecture_dir = repo_root / "outputs" / "ai-history-lecture"
    if lecture_dir.is_dir():
        for md_file in sorted(lecture_dir.glob("*.md")):
            if md_file.is_file():
                rel_path = _display_path(md_file, repo_root)
                all_scan_md_files.setdefault(rel_path, md_file.resolve())

    total_inline_refs = 0
    dangling_refs: list[dict[str, Any]] = []
    missing_backrefs: list[dict[str, Any]] = []
    path_leaks: list[dict[str, Any]] = []
    file_referenced_ids: dict[str, set[str]] = {}

    # Check 1: Inline citation scanner & dangling source_id detection.
    for rel_path, abs_path in sorted(all_scan_md_files.items()):
        try:
            text = abs_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            result.error(f"{rel_path}: failed to read Markdown file for citation scan: {exc}")
            continue

        lines = text.splitlines()
        refs_in_file: set[str] = set()
        for line_no, line in enumerate(lines, start=1):
            anchor_matches = list(HTML_SOURCE_ID_RE.finditer(line)) + list(BRACKET_SOURCE_ID_RE.finditer(line))
            for match in anchor_matches:
                anchor_ids = _parse_citation_ids(match.group(1))
                claim_context = _extract_claim_context(lines, line_no - 1)
                if not anchor_ids:
                    result.error(
                        f"{rel_path}:{line_no}: empty inline source_id citation anchor — claim: {claim_context}"
                    )
                    continue
                for sid in anchor_ids:
                    total_inline_refs += 1
                    refs_in_file.add(sid)
                    if sid not in known_ids:
                        dangling_refs.append(
                            {
                                "file": rel_path,
                                "line": line_no,
                                "source_id": sid,
                                "claim_context": claim_context,
                            }
                        )
                        result.error(
                            f"{rel_path}:{line_no}: dangling source_id {sid!r} — claim: {claim_context}"
                        )

            for token in BACKTICK_TOKEN_RE.findall(line):
                cleaned = token.strip()
                if cleaned in known_ids:
                    refs_in_file.add(cleaned)

        file_referenced_ids[rel_path] = refs_in_file

    # Check 2: Bidirectional back-reference verification for every source's used_in files.
    for sid, rel_paths, claims in source_used_in_map:
        for rel_path in rel_paths:
            refs_in_file = file_referenced_ids.get(rel_path, set())
            if sid not in refs_in_file:
                missing_backrefs.append(
                    {
                        "file": rel_path,
                        "source_id": sid,
                        "claims": list(claims),
                    }
                )
                claims_text = "; ".join(claims) if claims else "(no claims listed)"
                result.error(
                    f"{rel_path}: missing back-reference for source_id {sid!r} (claims: {claims_text})"
                )

    # Check 3: Workstation absolute path leak scan across sources.yaml and all used_in Markdown files.
    leak_targets: list[tuple[str, Path]] = []
    if manifest_path.is_file():
        leak_targets.append((_display_path(manifest_path, repo_root), manifest_path.resolve()))
    for rel_path, abs_path in sorted(used_in_md_files.items()):
        leak_targets.append((rel_path, abs_path))

    seen_leak_files: set[Path] = set()
    for rel_path, abs_path in leak_targets:
        if abs_path in seen_leak_files:
            continue
        seen_leak_files.add(abs_path)
        try:
            lines = abs_path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for line_no, line in enumerate(lines, start=1):
            match = WORKSTATION_PATH_LEAK_RE.search(line)
            if match:
                snippet = _truncate(line.strip(), max_len=200)
                path_leaks.append(
                    {
                        "file": rel_path,
                        "line": line_no,
                        "snippet": snippet,
                    }
                )
                result.error(
                    f"{rel_path}:{line_no}: workstation absolute path leak ({match.group(0)!r}) — {snippet}"
                )

    reference_checks = {
        "files_scanned": len(all_scan_md_files),
        "total_inline_refs": total_inline_refs,
        "dangling_refs": dangling_refs,
        "missing_backrefs": missing_backrefs,
        "path_leaks": path_leaks,
    }
    return reference_checks, has_missing_used_in_file


def check_manifest(
    manifest_path: Path = MANIFEST,
    audit_path: Path = AUDIT_DOC,
    repo_root: Path = ROOT,
) -> dict[str, Any]:
    """Run full manifest, audit-document, and bidirectional reference validation."""
    result = Validation()
    data = read_manifest(manifest_path, result, repo_root=repo_root)
    if data is None:
        empty_refs = {
            "files_scanned": 0,
            "total_inline_refs": 0,
            "dangling_refs": [],
            "missing_backrefs": [],
            "path_leaks": [],
        }
        empty_criteria = {
            "claims_traceable": False,
            "locators_verifiable": False,
            "boundaries_explicit": False,
            "broken_refs_fail": False,
        }
        return {
            "ok": False,
            "strict_ok": False,
            "manifest": _display_path(manifest_path, repo_root),
            "audit": _display_path(audit_path, repo_root),
            "total": 0,
            "verified": 0,
            "pending": 0,
            "errors": len(result.errors),
            "by_status": {},
            "pending_items": [],
            "error_items": list(result.errors),
            "pending_messages": [],
            "error_messages": list(result.errors),
            "reference_checks": empty_refs,
            "issue_9_criteria": empty_criteria,
            "issue_9_criteria_passed": 0,
            "issue_9_criteria_total": 4,
            "issue_9_ready": False,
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

    errors_before_audit = len(result.errors)
    validate_audit_references(audit_path, ids, result, repo_root=repo_root)
    audit_ref_errors = len(result.errors) - errors_before_audit

    reference_checks, has_missing_used_in_file = scan_bidirectional_references(
        records,
        ids,
        manifest_path,
        result,
        repo_root=repo_root,
    )

    verified_count = sum(
        count for st, count in status_counts.items() if st in VERIFIED_STATUSES
    )
    total_count = len(records)
    pending_count = len(result.pending)
    error_count = len(result.errors)
    strict_ok = error_count == 0 and pending_count == 0

    boundaries_explicit = bool(records) and all(
        isinstance(rec, dict)
        and isinstance(rec.get("boundary"), str)
        and bool(rec["boundary"].strip())
        and _is_non_empty_text_or_list(rec.get("can_prove"))
        and _is_non_empty_text_or_list(rec.get("cannot_prove"))
        for rec in records
    )
    claims_traceable = (
        len(reference_checks["dangling_refs"]) == 0
        and len(reference_checks["missing_backrefs"]) == 0
        and reference_checks["files_scanned"] >= 1
        and not has_missing_used_in_file
    )
    locators_verifiable = total_count >= 1 and pending_count == 0 and error_count == 0
    broken_refs_fail = (
        len(reference_checks["dangling_refs"]) == 0
        and len(reference_checks["missing_backrefs"]) == 0
        and audit_ref_errors == 0
    )

    issue_9_criteria = {
        "claims_traceable": claims_traceable,
        "locators_verifiable": locators_verifiable,
        "boundaries_explicit": boundaries_explicit,
        "broken_refs_fail": broken_refs_fail,
    }
    issue_9_criteria_passed = sum(1 for passed in issue_9_criteria.values() if passed)
    issue_9_ready = strict_ok and issue_9_criteria_passed == 4

    return {
        "ok": error_count == 0,
        "strict_ok": strict_ok,
        "manifest": _display_path(manifest_path, repo_root),
        "audit": _display_path(audit_path, repo_root),
        "total": total_count,
        "verified": verified_count,
        "pending": pending_count,
        "errors": error_count,
        "by_status": dict(sorted(status_counts.items())),
        "pending_items": list(result.pending),
        "error_items": list(result.errors),
        "pending_messages": list(result.pending),
        "error_messages": list(result.errors),
        "reference_checks": reference_checks,
        "issue_9_criteria": issue_9_criteria,
        "issue_9_criteria_passed": issue_9_criteria_passed,
        "issue_9_criteria_total": 4,
        "issue_9_ready": issue_9_ready,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="fail when any source still needs verification")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit machine-readable JSON output")
    parser.add_argument("--manifest", type=Path, default=MANIFEST, help="manifest path (default: sources.yaml)")
    parser.add_argument("--audit", type=Path, default=AUDIT_DOC, help="source audit Markdown path")
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="repository root for resolving relative used_in paths (default: repo root or manifest parent)",
    )
    args = parser.parse_args(argv)

    if args.repo_root is not None:
        repo_root = args.repo_root.resolve()
    elif args.manifest.resolve() == MANIFEST.resolve():
        repo_root = ROOT
    else:
        repo_root = args.manifest.resolve().parent

    summary = check_manifest(args.manifest, args.audit, repo_root=repo_root)
    exit_ok = summary["errors"] == 0 and (not args.strict or summary["pending"] == 0)

    if args.as_json:
        payload = dict(summary)
        payload["strict"] = args.strict
        payload["ok"] = exit_ok
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if exit_ok else 1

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
        ("verified_author_framing", "author_framing"),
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
    refs = summary["reference_checks"]
    print(
        f"References: {refs['files_scanned']} files scanned, {refs['total_inline_refs']} inline refs, "
        f"{len(refs['dangling_refs'])} dangling, {len(refs['missing_backrefs'])} missing backrefs, "
        f"{len(refs['path_leaks'])} path leaks; "
        f"Issue #9 criteria: {summary['issue_9_criteria_passed']}/{summary['issue_9_criteria_total']} "
        f"(ready={summary['issue_9_ready']})."
    )

    return 0 if exit_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
