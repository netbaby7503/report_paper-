#!/usr/bin/env python3
"""Multi-repository code-level audit baseline verifier (Issue #7).

Pure Python 3 standard library CLI and importable module.

Usage:
  python3 -B tools/audit_code_baseline.py
  python3 -B tools/audit_code_baseline.py --json
  python3 -B tools/audit_code_baseline.py --repo-root /path/to/report_paper-

Audit Boundary:
  - Performs strictly read-only inspection (`git -C ...` and file stat/read only).
  - Never modifies the primary repository or any external sibling checkout.
  - External sibling repositories are optional host-level discovery: when absent
    (e.g. CI or clean standalone clones), they degrade gracefully to
    `"not_present_on_host"` without failing primary baseline verification.
  - Separates immutable GitHub pinned baselines recorded in
    `docs/architecture/audit-baseline-manifest.json` from host-specific local
    workstation checkout notes.
  - Never conflates static documentation/baseline inspection with external code
    merge approval, and never treats a dirty checkout as a clean release tag.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any
from urllib.parse import urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parent.parent
COMMIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")

MANIFEST_REL_PATH = "docs/architecture/audit-baseline-manifest.json"
CODE_BASELINE_DOC_REL_PATH = "docs/architecture/code-audit-baseline.md"
MIT_CODE_AUDIT_REPORT_REL_PATH = "docs/architecture/mit-code-audit-report.md"
LECTURE_DOC_AUDIT_REL_PATH = "outputs/ai-history-lecture/MIT公理设计审计报告.md"
NON_MERGE_APPROVAL_PHRASE = "不得作为代码合并放行意见"

CN_TOKEN_RE = re.compile(r"\bCN(?:[-_]?\d+)?\b")
FR_TOKEN_RE = re.compile(r"\bFR(?:[-_]?\d+)?\b")
DP_TOKEN_RE = re.compile(r"\bDP(?:[-_]?\d+)?\b")
HEADING_RE = re.compile(r"^#{1,6}\s+", re.MULTILINE)

PRIMARY_CORE_MODULES: tuple[tuple[str, str], ...] = (
    ("DP-1", "src/report_paper/roles_registry.py"),
    ("DP-2", "src/report_paper/audit_engine.py"),
    ("DP-3", "src/report_paper/quality_scorer.py"),
    ("DP-4", "src/report_paper/pipeline.py"),
    ("DP-5", "src/report_paper/exporter.py"),
    ("DP-6", "src/report_paper/storage.py"),
    ("DP-7", "src/report_paper/doctor.py"),
    ("DP-8", "src/report_paper/server.py"),
)

PRIMARY_WEB_DIR = "web"
PRIMARY_WEB_EXPECTED_FILES: tuple[str, ...] = (
    "web/index.html",
    "web/styles.css",
    "web/app.js",
)

MIT_AXIOMATIC_DOCS: tuple[str, ...] = (
    LECTURE_DOC_AUDIT_REL_PATH,
    CODE_BASELINE_DOC_REL_PATH,
)

EXTERNAL_CANDIDATE_SPECS: tuple[dict[str, Any], ...] = (
    {
        "alias": "lesson-plan-web",
        "product": "lsflow.net 备课工作流平台",
        "primary_rel_to_parent": "lesson-plan-web",
        "worktree_alias": "lesson-plan-web/lesson-plan-web-2",
        "worktree_rel_to_parent": "workspaces/lesson-plan-web/lesson-plan-web-2",
        "key_files": (
            "worker/lib/steps.ts",
            "worker/services/state.ts",
            "worker/routes/steps.ts",
            "worker/services/repository.ts",
            "package.json",
        ),
        "reproducible_commands": (
            "npm test",
            "npm run lint",
            "npm run build",
        ),
    },
    {
        "alias": "Plug-ins",
        "product": "WPS 互动网页加载项",
        "primary_rel_to_parent": "Plug-ins",
        "worktree_alias": "Plug-ins/wps",
        "worktree_rel_to_parent": "workspaces/Plug-ins/wps",
        "key_files": (
            "addon/js/sync.js",
            "addon/js/main.js",
            "Cargo.toml",
            "package.json",
        ),
        "reproducible_commands": (
            "npm test",
            "npm run check",
            "npm run build",
        ),
    },
    {
        "alias": "doubao_plug-ins",
        "product": "豆包放映窗口 / SlideTalk 原型",
        "primary_rel_to_parent": "doubao_plug-ins",
        "worktree_alias": "doubao_plug-ins/issue-1",
        "worktree_rel_to_parent": "workspaces/doubao_plug-ins/issue-1",
        "key_files": (
            "prototype/m1-mac-native/src/main.cjs",
            "prototype/m1-mac-native/src/watcher.swift",
            "prototype/m1-mac-native/package.json",
        ),
        "reproducible_commands": (
            "npm --prefix prototype/m1-mac-native test",
            "npm --prefix prototype/m1-mac-native run test:swift",
        ),
    },
)


def sanitize_remote_url(raw_url: str | None) -> str | None:
    """Strip embedded credentials/tokens from HTTP(S) git remote URLs."""
    if not raw_url:
        return None
    text = raw_url.strip()
    if not text:
        return None
    if "://" in text:
        parts = urlsplit(text)
        hostname = parts.hostname or ""
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        netloc = f"{hostname}:{parts.port}" if parts.port else hostname
        return urlunsplit((parts.scheme, netloc, parts.path, "", ""))
    # SCP-like SSH remote (e.g. git@github.com:org/repo.git) has no password token.
    return text


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _has_non_empty_entries(value: Any) -> bool:
    """Return True if value is a non-empty list/dict containing non-empty strings or records."""
    if isinstance(value, list):
        return len(value) > 0 and all(
            _non_empty_str(item)
            or (isinstance(item, dict) and any(_non_empty_str(v) for v in item.values()))
            for item in value
        )
    if isinstance(value, dict):
        return len(value) > 0 and any(_non_empty_str(v) for v in value.values())
    return False


def _has_non_empty_collection(value: Any) -> bool:
    return (isinstance(value, dict) and len(value) > 0) or (isinstance(value, list) and len(value) > 0)


def _read_text_safe(target: Path) -> str | None:
    if not target.is_file():
        return None
    try:
        return target.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def _load_audit_manifest(repo_root: Path) -> tuple[bool, dict[str, Any] | None]:
    """Deterministically load docs/architecture/audit-baseline-manifest.json if present."""
    manifest_file = repo_root / MANIFEST_REL_PATH
    raw_text = _read_text_safe(manifest_file)
    if raw_text is None:
        return False, None
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return False, None
    if not isinstance(parsed, dict):
        return False, None
    return True, parsed


def _doc_contains_cn_fr_dp(repo_root: Path, rel_path: str) -> bool:
    """Verify a Markdown document exists, has headings, and explicitly contains CN/FR/DP."""
    text = _read_text_safe(repo_root / rel_path)
    if not text or not text.strip():
        return False
    return bool(
        HEADING_RE.search(text)
        and CN_TOKEN_RE.search(text)
        and FR_TOKEN_RE.search(text)
        and DP_TOKEN_RE.search(text)
    )


def _doc_contains_guardrail_phrase(
    repo_root: Path,
    rel_path: str,
    phrase: str = NON_MERGE_APPROVAL_PHRASE,
) -> bool:
    text = _read_text_safe(repo_root / rel_path)
    if not text:
        return False
    return phrase in text


def _build_pinned_manifest_summary(manifest: dict[str, Any] | None) -> dict[str, Any]:
    """Build a sanitized summary of immutable GitHub pinned baselines from the manifest."""
    if not isinstance(manifest, dict):
        return {
            "primary": {
                "remote_url": None,
                "base_commit": None,
                "head_commit": None,
                "compare_url": None,
            },
            "compare_url": None,
            "head_commit": None,
            "external_components": [],
        }

    primary_spec = manifest.get("primary_repository")
    if not isinstance(primary_spec, dict):
        primary_spec = {}

    primary_remote = sanitize_remote_url(primary_spec.get("remote_url")) if _non_empty_str(primary_spec.get("remote_url")) else None
    primary_base = primary_spec.get("base_commit").strip() if _non_empty_str(primary_spec.get("base_commit")) else None
    primary_head = primary_spec.get("head_commit").strip() if _non_empty_str(primary_spec.get("head_commit")) else None
    primary_compare = sanitize_remote_url(primary_spec.get("compare_url")) if _non_empty_str(primary_spec.get("compare_url")) else None

    ext_summary: list[dict[str, Any]] = []
    raw_externals = manifest.get("external_components")
    if isinstance(raw_externals, list):
        for comp in raw_externals:
            if not isinstance(comp, dict):
                continue
            raw_urls = comp.get("compare_or_pr_urls")
            sanitized_urls: list[Any] = []
            if isinstance(raw_urls, list):
                for item in raw_urls:
                    if isinstance(item, str):
                        cleaned = sanitize_remote_url(item)
                        if cleaned:
                            sanitized_urls.append(cleaned)
                    elif isinstance(item, dict):
                        sanitized_urls.append(item)
            ext_summary.append(
                {
                    "alias": comp.get("alias").strip() if _non_empty_str(comp.get("alias")) else None,
                    "remote_url": sanitize_remote_url(comp.get("remote_url")) if _non_empty_str(comp.get("remote_url")) else None,
                    "pinned_ref": comp.get("pinned_ref").strip() if _non_empty_str(comp.get("pinned_ref")) else None,
                    "pinned_commit": comp.get("pinned_commit").strip() if _non_empty_str(comp.get("pinned_commit")) else None,
                    "compare_or_pr_urls": sanitized_urls,
                }
            )

    return {
        "primary": {
            "remote_url": primary_remote,
            "base_commit": primary_base,
            "head_commit": primary_head,
            "compare_url": primary_compare,
        },
        "compare_url": primary_compare,
        "head_commit": primary_head,
        "external_components": ext_summary,
    }


def _evaluate_issue_7_criteria(
    repo_root: Path,
    primary_status: str,
    manifest_present: bool,
    manifest: dict[str, Any] | None,
) -> dict[str, bool]:
    """Deterministically evaluate all 4 Issue #7 acceptance criteria."""
    primary_spec = manifest.get("primary_repository") if isinstance(manifest, dict) else None
    if not isinstance(primary_spec, dict):
        primary_spec = {}

    raw_externals = manifest.get("external_components") if isinstance(manifest, dict) else None
    ext_components = [c for c in raw_externals if isinstance(c, dict)] if isinstance(raw_externals, list) else []
    distinct_ext_aliases = {
        c["alias"].strip().lower()
        for c in ext_components
        if _non_empty_str(c.get("alias"))
    }
    has_all_3_externals = len(ext_components) >= 3 and len(distinct_ext_aliases) >= 3

    # 1. diff_locatable
    primary_diff_ok = (
        _non_empty_str(primary_spec.get("remote_url"))
        and _non_empty_str(primary_spec.get("base_commit"))
        and _non_empty_str(primary_spec.get("head_commit"))
        and _non_empty_str(primary_spec.get("compare_url"))
    )
    externals_diff_ok = has_all_3_externals and all(
        _non_empty_str(comp.get("alias"))
        and _non_empty_str(comp.get("remote_url"))
        and _non_empty_str(comp.get("pinned_commit"))
        and _has_non_empty_entries(comp.get("compare_or_pr_urls"))
        for comp in ext_components
    )
    diff_locatable = bool(manifest_present and primary_diff_ok and externals_diff_ok)

    # 2. cn_fr_explicit
    cn_fr_baseline_ok = _doc_contains_cn_fr_dp(repo_root, CODE_BASELINE_DOC_REL_PATH)
    cn_fr_report_ok = _doc_contains_cn_fr_dp(repo_root, MIT_CODE_AUDIT_REPORT_REL_PATH)
    manifest_doc_paths_ok = True
    if manifest_present:
        for doc_key in ("cn_fr_dp_doc", "code_audit_report"):
            doc_rel = primary_spec.get(doc_key)
            if _non_empty_str(doc_rel):
                candidate = (repo_root / doc_rel.strip()).resolve()
                try:
                    in_repo = candidate.is_relative_to(repo_root)
                except AttributeError:
                    in_repo = str(candidate).startswith(str(repo_root))
                if not in_repo or not _doc_contains_cn_fr_dp(repo_root, doc_rel.strip()):
                    manifest_doc_paths_ok = False
    cn_fr_explicit = bool(cn_fr_baseline_ok and cn_fr_report_ok and manifest_doc_paths_ok)

    # 3. checks_reproducible
    primary_cmds_ok = _has_non_empty_entries(primary_spec.get("reproducible_commands"))
    externals_cmds_ok = has_all_3_externals and all(
        _has_non_empty_entries(comp.get("reproducible_commands"))
        for comp in ext_components
    )
    verified_results_ok = bool(
        isinstance(manifest, dict)
        and (
            _has_non_empty_collection(manifest.get("verified_results"))
            or _has_non_empty_collection(primary_spec.get("verified_results"))
        )
    )
    checks_reproducible = bool(
        primary_status == "PASS"
        and manifest_present
        and primary_cmds_ok
        and externals_cmds_ok
        and verified_results_ok
    )

    # 4. doc_audit_isolated
    manifest_isolation_flag = bool(
        isinstance(manifest, dict) and manifest.get("doc_audit_is_not_merge_approval") is True
    )
    lecture_guardrail_ok = _doc_contains_guardrail_phrase(
        repo_root,
        LECTURE_DOC_AUDIT_REL_PATH,
        NON_MERGE_APPROVAL_PHRASE,
    )
    doc_audit_isolated = bool(manifest_present and manifest_isolation_flag and lecture_guardrail_ok)

    return {
        "diff_locatable": diff_locatable,
        "cn_fr_explicit": cn_fr_explicit,
        "checks_reproducible": checks_reproducible,
        "doc_audit_isolated": doc_audit_isolated,
    }


def _run_git(repo_dir: Path, args: list[str]) -> tuple[int, str, str]:
    """Run a read-only git command against repo_dir without mutating state."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo_dir), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return completed.returncode, completed.stdout.rstrip("\r\n"), completed.stderr.strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return -1, "", str(exc)


def _inspect_git_checkout(repo_dir: Path) -> dict[str, Any]:
    """Read-only git metadata inspection for a checkout directory."""
    if not repo_dir.exists() or not repo_dir.is_dir():
        return {
            "present_on_host": False,
            "is_git_repo": False,
            "head_sha": None,
            "short_sha": None,
            "branch": None,
            "origin_url": None,
            "tags_at_head": [],
            "working_tree": "not_present_on_host",
            "dirty_count": 0,
            "dirty_tracked_count": 0,
            "dirty_untracked_count": 0,
            "dirty_sample": [],
        }

    rc_top, _, _ = _run_git(repo_dir, ["rev-parse", "--is-inside-work-tree"])
    if rc_top != 0:
        return {
            "present_on_host": True,
            "is_git_repo": False,
            "head_sha": None,
            "short_sha": None,
            "branch": None,
            "origin_url": None,
            "tags_at_head": [],
            "working_tree": "not_a_git_repo",
            "dirty_count": 0,
            "dirty_tracked_count": 0,
            "dirty_untracked_count": 0,
            "dirty_sample": [],
        }

    rc_head, head_out, _ = _run_git(repo_dir, ["rev-parse", "HEAD"])
    head_sha = head_out if rc_head == 0 and COMMIT_SHA_RE.fullmatch(head_out) else None
    short_sha = head_sha[:7] if head_sha else None

    rc_branch, branch_out, _ = _run_git(repo_dir, ["rev-parse", "--abbrev-ref", "HEAD"])
    branch = branch_out if rc_branch == 0 and branch_out else None

    rc_remote, remote_out, _ = _run_git(repo_dir, ["remote", "get-url", "origin"])
    origin_url = sanitize_remote_url(remote_out) if rc_remote == 0 else None

    rc_tags, tags_out, _ = _run_git(repo_dir, ["tag", "--points-at", "HEAD"])
    tags_at_head = [line.strip() for line in tags_out.splitlines() if line.strip()] if rc_tags == 0 else []

    rc_status, status_out, _ = _run_git(repo_dir, ["status", "--porcelain"])
    if rc_status != 0:
        working_tree = "unknown"
        dirty_lines: list[str] = []
    else:
        dirty_lines = [line for line in status_out.splitlines() if line.strip()]
        working_tree = "clean" if not dirty_lines else "dirty"

    untracked_lines = [line for line in dirty_lines if line.startswith("??")]
    tracked_lines = [line for line in dirty_lines if not line.startswith("??")]

    return {
        "present_on_host": True,
        "is_git_repo": True,
        "head_sha": head_sha,
        "short_sha": short_sha,
        "branch": branch,
        "origin_url": origin_url,
        "tags_at_head": tags_at_head,
        "working_tree": working_tree,
        "dirty_count": len(dirty_lines),
        "dirty_tracked_count": len(tracked_lines),
        "dirty_untracked_count": len(untracked_lines),
        "dirty_sample": dirty_lines[:10],
    }


def _check_file_stat(base_dir: Path, rel_path: str) -> dict[str, Any]:
    """Inspect a file relative to base_dir for presence, non-emptiness, and line count."""
    target = base_dir / rel_path
    if not target.is_file():
        return {
            "path": rel_path,
            "exists": False,
            "non_empty": False,
            "bytes": 0,
            "lines": 0,
        }
    try:
        raw = target.read_bytes()
    except OSError:
        return {
            "path": rel_path,
            "exists": True,
            "non_empty": False,
            "bytes": 0,
            "lines": 0,
        }
    text = raw.decode("utf-8", errors="replace")
    return {
        "path": rel_path,
        "exists": True,
        "non_empty": bool(text.strip()),
        "bytes": len(raw),
        "lines": len(text.splitlines()),
    }


def _audit_primary_repo(repo_root: Path) -> dict[str, Any]:
    """Audit the primary report_paper- repository baseline."""
    git_info = _inspect_git_checkout(repo_root)

    modules: list[dict[str, Any]] = []
    for dp_id, rel_path in PRIMARY_CORE_MODULES:
        stat = _check_file_stat(repo_root, rel_path)
        stat["dp_id"] = dp_id
        modules.append(stat)

    web_dir = repo_root / PRIMARY_WEB_DIR
    web_files = [_check_file_stat(repo_root, rel_path) for rel_path in PRIMARY_WEB_EXPECTED_FILES]
    web_dir_exists = web_dir.is_dir()
    web_non_empty_files = [
        str(p.relative_to(repo_root))
        for p in sorted(web_dir.rglob("*"))
        if p.is_file() and not p.name.startswith(".") and p.stat().st_size > 0
    ] if web_dir_exists else []
    web_ok = web_dir_exists and len(web_non_empty_files) > 0 and all(item["non_empty"] for item in web_files)

    axiomatic_docs = [_check_file_stat(repo_root, rel_path) for rel_path in MIT_AXIOMATIC_DOCS]
    mit_docs_ok = all(doc["exists"] and doc["non_empty"] for doc in axiomatic_docs)

    tests_dir = repo_root / "tests"
    test_files: list[dict[str, Any]] = []
    if tests_dir.is_dir():
        for test_path in sorted(tests_dir.glob("test_*.py")):
            test_files.append(_check_file_stat(repo_root, str(test_path.relative_to(repo_root))))
    tests_ok = len(test_files) > 0 and all(tf["non_empty"] for tf in test_files)

    core_modules_ok = all(item["exists"] and item["non_empty"] for item in modules)
    git_head_ok = bool(git_info["is_git_repo"] and git_info["head_sha"])
    git_origin_ok = bool(git_info["origin_url"])

    checks = {
        "git_head_sha": git_head_ok,
        "git_origin_remote": git_origin_ok,
        "core_fr_dp_modules": core_modules_ok,
        "web_assets": web_ok,
        "mit_axiomatic_docs": mit_docs_ok,
        "test_suite_present": tests_ok,
    }
    passed = all(checks.values())

    return {
        "alias": "report_paper-",
        "git": git_info,
        "core_modules": modules,
        "web": {
            "directory": PRIMARY_WEB_DIR,
            "exists": web_dir_exists,
            "non_empty_file_count": len(web_non_empty_files),
            "expected_files": web_files,
            "ok": web_ok,
        },
        "mit_axiomatic_docs": axiomatic_docs,
        "tests": {
            "count": len(test_files),
            "files": test_files,
            "ok": tests_ok,
        },
        "checks": checks,
        "status": "PASS" if passed else "FAIL",
    }


def _audit_single_external_checkout(
    alias: str,
    rel_to_parent: str,
    checkout_dir: Path,
    key_files: tuple[str, ...],
) -> dict[str, Any]:
    """Read-only inspection of one external checkout or worktree."""
    git_info = _inspect_git_checkout(checkout_dir)
    if not git_info["present_on_host"]:
        return {
            "alias": alias,
            "relative_hint": f"../{rel_to_parent}",
            "status": "not_present_on_host",
            "git": git_info,
            "verified_files": [],
            "verified_files_present_count": 0,
            "verified_files_total": len(key_files),
        }

    verified_files = [_check_file_stat(checkout_dir, rel) for rel in key_files]
    present_files = sum(1 for item in verified_files if item["exists"] and item["non_empty"])

    if not git_info["is_git_repo"]:
        status = "not_a_git_repo"
    elif git_info["working_tree"] == "clean":
        status = "clean"
    elif git_info["working_tree"] == "dirty":
        status = "dirty"
    else:
        status = "unknown"

    return {
        "alias": alias,
        "relative_hint": f"../{rel_to_parent}",
        "status": status,
        "git": git_info,
        "verified_files": verified_files,
        "verified_files_present_count": present_files,
        "verified_files_total": len(key_files),
    }


def _audit_external_repos(repo_root: Path) -> list[dict[str, Any]]:
    """Discover and inspect optional external sibling repositories read-only."""
    parent_dir = repo_root.resolve().parent
    results: list[dict[str, Any]] = []
    for spec in EXTERNAL_CANDIDATE_SPECS:
        primary_dir = parent_dir / spec["primary_rel_to_parent"]
        worktree_dir = parent_dir / spec["worktree_rel_to_parent"]

        primary_record = _audit_single_external_checkout(
            alias=spec["alias"],
            rel_to_parent=spec["primary_rel_to_parent"],
            checkout_dir=primary_dir,
            key_files=spec["key_files"],
        )
        worktree_record = _audit_single_external_checkout(
            alias=spec["worktree_alias"],
            rel_to_parent=spec["worktree_rel_to_parent"],
            checkout_dir=worktree_dir,
            key_files=spec["key_files"],
        )

        results.append(
            {
                "alias": spec["alias"],
                "product": spec["product"],
                "status": primary_record["status"],
                "relative_hint": primary_record["relative_hint"],
                "git": primary_record["git"],
                "verified_files": primary_record["verified_files"],
                "verified_files_present_count": primary_record["verified_files_present_count"],
                "verified_files_total": primary_record["verified_files_total"],
                "reproducible_commands": list(spec["reproducible_commands"]),
                "referenced_worktree": worktree_record,
            }
        )
    return results


def _build_recommendations(
    primary: dict[str, Any],
    externals: list[dict[str, Any]],
    manifest_present: bool,
    issue_7_criteria: dict[str, bool],
) -> list[str]:
    """Generate actionable, strictly honest recommendations."""
    recs: list[str] = []
    checks = primary["checks"]
    if not checks["git_head_sha"]:
        recs.append("Initialize or restore a valid Git HEAD commit in the primary repository before recording a code baseline.")
    if not checks["git_origin_remote"]:
        recs.append("Configure a sanitized `origin` remote URL on the primary repository for cross-machine audit reproducibility.")
    if not checks["core_fr_dp_modules"]:
        missing = [m["path"] for m in primary["core_modules"] if not (m["exists"] and m["non_empty"])]
        recs.append(f"Restore missing or empty core FR->DP modules in primary repo: {', '.join(missing)}.")
    if not checks["web_assets"]:
        recs.append("Restore non-empty static studio assets under `web/` (`index.html`, `styles.css`, `app.js`).")
    if not checks["mit_axiomatic_docs"]:
        missing_docs = [d["path"] for d in primary["mit_axiomatic_docs"] if not (d["exists"] and d["non_empty"])]
        recs.append(f"Ensure MIT Axiomatic Design baseline documents exist and are non-empty: {', '.join(missing_docs)}.")
    if not checks["test_suite_present"]:
        recs.append("Add executable unit tests under `tests/test_*.py`.")

    if not manifest_present:
        recs.append(
            f"Create and validate `{MANIFEST_REL_PATH}` with pinned immutable GitHub commits, compare/PR URLs, "
            "reproducible commands, verified results, and `doc_audit_is_not_merge_approval: true`."
        )
    else:
        failed_criteria = [name for name, ok in issue_7_criteria.items() if not ok]
        if failed_criteria:
            recs.append(
                f"Issue #7 acceptance criteria still pending ({', '.join(failed_criteria)}); "
                f"verify `{MANIFEST_REL_PATH}`, `{MIT_CODE_AUDIT_REPORT_REL_PATH}`, and `{LECTURE_DOC_AUDIT_REL_PATH}`."
            )

    if primary["git"]["working_tree"] == "dirty":
        recs.append(
            f"Primary repo currently has {primary['git']['dirty_count']} uncommitted working-tree entry(ies); "
            "commit and tag before freezing the next release baseline SHA."
        )

    present_primary_externals = [e for e in externals if e["status"] != "not_present_on_host"]
    if not present_primary_externals:
        recs.append(
            "External sibling repositories are not present on this host (expected in CI or standalone clones); "
            "rely on pinned immutable GitHub baselines in `docs/architecture/audit-baseline-manifest.json`."
        )
    else:
        for ext in externals:
            alias = ext["alias"]
            if ext["status"] == "dirty":
                recs.append(
                    f"Local workstation checkout `{alias}` is dirty ({ext['git']['dirty_count']} entries: "
                    f"{ext['git']['dirty_tracked_count']} tracked, {ext['git']['dirty_untracked_count']} untracked); "
                    "do NOT treat local workstation WIP as an immutable release baseline."
                )
            elif ext["status"] == "not_present_on_host":
                recs.append(f"External sibling `{alias}` is not present on this host (`not_present_on_host`).")

            wt = ext["referenced_worktree"]
            if wt["status"] == "dirty":
                recs.append(
                    f"Referenced local worktree `{wt['alias']}` is dirty ({wt['git']['dirty_count']} entries: "
                    f"{wt['git']['dirty_tracked_count']} tracked, {wt['git']['dirty_untracked_count']} untracked); "
                    "isolate or clean before citing as an immutable evidence snapshot."
                )

    if not recs:
        recs.append("Primary baseline and all 4 Issue #7 acceptance criteria passed; proceed with PR-scoped code review.")
    return recs


def audit_baseline(repo_root: Path) -> dict[str, Any]:
    """Run the complete read-only multi-repository code-level audit baseline."""
    resolved_root = Path(repo_root).resolve()
    primary = _audit_primary_repo(resolved_root)
    externals = _audit_external_repos(resolved_root)

    manifest_present, manifest = _load_audit_manifest(resolved_root)
    pinned_manifest_summary = _build_pinned_manifest_summary(manifest)

    external_repos_total = len(externals)
    external_repos_present_count = sum(1 for e in externals if e["status"] != "not_present_on_host")
    external_repos_clean_count = sum(1 for e in externals if e["status"] == "clean")

    worktrees = [e["referenced_worktree"] for e in externals]
    external_worktrees_total = len(worktrees)
    external_worktrees_present_count = sum(1 for w in worktrees if w["status"] != "not_present_on_host")
    external_worktrees_clean_count = sum(1 for w in worktrees if w["status"] == "clean")

    primary_status = primary["status"]
    issue_7_criteria = _evaluate_issue_7_criteria(
        repo_root=resolved_root,
        primary_status=primary_status,
        manifest_present=manifest_present,
        manifest=manifest,
    )
    issue_7_criteria_passed = sum(1 for ok in issue_7_criteria.values() if ok)
    issue_7_criteria_total = 4
    issue_7_ready = primary_status == "PASS" and issue_7_criteria_passed == issue_7_criteria_total

    if primary_status != "PASS":
        overall_scope = "primary_repo_incomplete"
    elif external_repos_present_count == 0 and external_worktrees_present_count == 0:
        overall_scope = "primary_repo_only_external_not_present_on_host"
    elif (
        external_repos_present_count == external_repos_total
        and external_repos_clean_count == external_repos_total
        and external_worktrees_clean_count == external_worktrees_present_count
    ):
        overall_scope = "primary_and_all_external_clean"
    else:
        overall_scope = "primary_repo_verified_external_repos_partial_or_dirty"

    recommendations = _build_recommendations(primary, externals, manifest_present, issue_7_criteria)

    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "issue_ref": "#7",
        "primary_baseline_status": primary_status,
        "external_repos_clean_count": external_repos_clean_count,
        "external_repos_present_count": external_repos_present_count,
        "external_repos_total": external_repos_total,
        "external_worktrees_clean_count": external_worktrees_clean_count,
        "external_worktrees_present_count": external_worktrees_present_count,
        "external_worktrees_total": external_worktrees_total,
        "overall_audit_scope": overall_scope,
        "manifest_present": manifest_present,
        "manifest_path": MANIFEST_REL_PATH,
        "pinned_manifest_summary": pinned_manifest_summary,
        "issue_7_criteria": issue_7_criteria,
        "issue_7_criteria_passed": issue_7_criteria_passed,
        "issue_7_criteria_total": issue_7_criteria_total,
        "issue_7_ready": issue_7_ready,
        "audit_boundary_notice": (
            "This report records reproducible read-only baseline metadata and primary FR->DP module inventory. "
            "It does NOT constitute external code merge approval, and dirty local workstation checkouts are NEVER "
            "treated as clean release tags."
        ),
        "primary_repository": primary,
        "external_repositories": externals,
        "recommendations": recommendations,
    }


def format_human_report(report: dict[str, Any]) -> str:
    """Format the audit baseline dictionary into a concise human-readable report."""
    primary = report["primary_repository"]
    pgit = primary["git"]
    criteria = report.get("issue_7_criteria") or {}
    passed = report.get("issue_7_criteria_passed", 0)
    total = report.get("issue_7_criteria_total", 4)
    ready_label = "READY" if report.get("issue_7_ready") else "PENDING"
    pinned = report.get("pinned_manifest_summary") or {}

    lines: list[str] = [
        "=== Code-Level Audit Baseline Report (Issue #7) ===",
        f"Generated (UTC)         : {report['generated_at_utc']}",
        f"Primary Baseline Status : {report['primary_baseline_status']}",
        f"Overall Audit Scope     : {report['overall_audit_scope']}",
        f"Issue #7 Acceptance     : {passed}/{total} ({ready_label})",
    ]
    for criterion_name in ("diff_locatable", "cn_fr_explicit", "checks_reproducible", "doc_audit_isolated"):
        mark = "PASS" if criteria.get(criterion_name) else "FAIL"
        lines.append(f"  [{mark}] {criterion_name}")

    lines.extend(
        [
            "",
            "--- Primary Repository: report_paper- ---",
            f"  HEAD SHA     : {pgit['head_sha'] or '(none)'} (short: {pgit['short_sha'] or 'n/a'})",
            f"  Branch       : {pgit['branch'] or '(none)'}",
            f"  Origin URL   : {pgit['origin_url'] or '(none)'}",
            f"  Working Tree : {pgit['working_tree']} (dirty={pgit['dirty_count']}: "
            f"tracked={pgit['dirty_tracked_count']}, untracked={pgit['dirty_untracked_count']})",
            f"  Core Modules : {sum(1 for m in primary['core_modules'] if m['non_empty'])}/{len(primary['core_modules'])} verified",
            f"  Web Assets   : {'OK' if primary['web']['ok'] else 'MISSING'} "
            f"({primary['web']['non_empty_file_count']} non-empty files under {primary['web']['directory']}/)",
            f"  MIT Docs     : {sum(1 for d in primary['mit_axiomatic_docs'] if d['non_empty'])}/{len(primary['mit_axiomatic_docs'])} verified",
            f"  Test Files   : {primary['tests']['count']} ({', '.join(Path(f['path']).name for f in primary['tests']['files'])})",
            "",
            f"--- Pinned Immutable GitHub Baselines ({report.get('manifest_path', MANIFEST_REL_PATH)}) ---",
        ]
    )

    if report.get("manifest_present"):
        primary_pinned = pinned.get("primary") or {}
        lines.append(
            f"  * report_paper- (primary): HEAD={pinned.get('head_commit') or '(none)'} "
            f"| base={primary_pinned.get('base_commit') or '(none)'}"
        )
        lines.append(f"      compare_url : {pinned.get('compare_url') or '(none)'}")
        for comp in pinned.get("external_components") or []:
            urls = comp.get("compare_or_pr_urls") or []
            urls_preview = ", ".join(str(u) for u in urls) if urls else "(none)"
            lines.append(
                f"  * {comp.get('alias') or '(unknown)'}: ref={comp.get('pinned_ref') or 'n/a'} "
                f"| commit={comp.get('pinned_commit') or '(none)'}"
            )
            lines.append(f"      remote_url  : {comp.get('remote_url') or '(none)'}")
            lines.append(f"      compare/PR  : {urls_preview}")
    else:
        lines.append(f"  Manifest not present at {report.get('manifest_path', MANIFEST_REL_PATH)} (PENDING).")

    lines.extend(
        [
            "",
            "--- Local Workstation Checkout Notes (Host-Specific, Non-Authoritative vs GitHub Pinned Baselines) ---",
            f"  Summary: {report['external_repos_clean_count']}/{report['external_repos_total']} primary clean; "
            f"{report['external_worktrees_clean_count']}/{report['external_worktrees_total']} referenced worktrees clean",
        ]
    )

    for ext in report["external_repositories"]:
        egit = ext["git"]
        wt = ext["referenced_worktree"]
        wgit = wt["git"]
        lines.append(f"  * {ext['alias']} ({ext['product']}):")
        if ext["status"] == "not_present_on_host":
            lines.append(f"      local checkout      : not_present_on_host ({ext['relative_hint']})")
        else:
            tags = f" tags={','.join(egit['tags_at_head'])}" if egit["tags_at_head"] else ""
            lines.append(
                f"      local checkout      : {ext['status']} | HEAD={egit['short_sha'] or 'n/a'} "
                f"| branch={egit['branch'] or 'n/a'}{tags} | dirty={egit['dirty_count']} "
                f"(tracked={egit['dirty_tracked_count']}, untracked={egit['dirty_untracked_count']})"
            )
            lines.append(
                f"      origin              : {egit['origin_url'] or '(none)'} "
                f"| key files={ext['verified_files_present_count']}/{ext['verified_files_total']}"
            )
        if wt["status"] == "not_present_on_host":
            lines.append(f"      referenced worktree : not_present_on_host ({wt['relative_hint']})")
        else:
            wtags = f" tags={','.join(wgit['tags_at_head'])}" if wgit["tags_at_head"] else ""
            lines.append(
                f"      referenced worktree : {wt['status']} ({wt['alias']}) | HEAD={wgit['short_sha'] or 'n/a'} "
                f"| branch={wgit['branch'] or 'n/a'}{wtags} | dirty={wgit['dirty_count']} "
                f"(tracked={wgit['dirty_tracked_count']}, untracked={wgit['dirty_untracked_count']})"
            )

    lines.append("")
    lines.append("--- Audit Boundary & Recommendations ---")
    lines.append(f"  Boundary: {report['audit_boundary_notice']}")
    for idx, rec in enumerate(report["recommendations"], start=1):
        lines.append(f"  {idx}. {rec}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only multi-repository code-level audit baseline verifier (Issue #7)."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=ROOT,
        help="Path to the primary report_paper- repository root (defaults to parent of tools/).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output instead of human-readable summary.",
    )
    parser.add_argument(
        "--strict-external",
        action="store_true",
        help="Also exit non-zero unless all external candidate primary checkouts are present and clean.",
    )
    args = parser.parse_args(argv)

    report = audit_baseline(args.repo_root)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_human_report(report))

    if report["primary_baseline_status"] != "PASS":
        return 1
    if args.strict_external and report["external_repos_clean_count"] != report["external_repos_total"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
