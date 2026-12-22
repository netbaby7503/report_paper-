from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import audit_code_baseline as baseline  # noqa: E402


def _git(repo_dir: Path, *args: str) -> None:
    completed = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed in {repo_dir}: {completed.stderr or completed.stdout}"
        )


def _init_git_repo(repo_dir: Path, origin_url: str) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "Audit Test")
    _git(repo_dir, "config", "user.email", "audit-test@example.invalid")
    _git(repo_dir, "remote", "add", "origin", origin_url)


def _create_synthetic_primary_repo(repo_dir: Path, origin_url: str = "https://github.com/example/report_paper-") -> None:
    _init_git_repo(repo_dir, origin_url)
    for _, rel_path in baseline.PRIMARY_CORE_MODULES:
        target = repo_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f'"""Stub for {rel_path}."""\nVALUE = 1\n', encoding="utf-8")

    for rel_path in baseline.PRIMARY_WEB_EXPECTED_FILES:
        target = repo_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"/* stub {rel_path} */\n", encoding="utf-8")

    for rel_path in baseline.MIT_AXIOMATIC_DOCS:
        target = repo_dir / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"# Stub {rel_path}\n", encoding="utf-8")

    test_file = repo_dir / "tests" / "test_stub.py"
    test_file.parent.mkdir(parents=True, exist_ok=True)
    test_file.write_text("import unittest\n", encoding="utf-8")

    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-m", "init synthetic primary fixture")


def _build_complete_manifest_payload() -> dict[str, object]:
    return {
        "schema_version": 1,
        "issue_ref": "#7",
        "doc_audit_is_not_merge_approval": True,
        "primary_repository": {
            "alias": "report_paper-",
            "remote_url": "https://github.com/example/report_paper-",
            "base_commit": "e29caa4000000000000000000000000000000000",
            "head_commit": "7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0",
            "compare_url": "https://github.com/example/report_paper-/compare/e29caa4...7d95c49",
            "reproducible_commands": [
                "python3 -B tools/audit_code_baseline.py --json",
                "python3 -B -m unittest tests/test_code_baseline.py -v",
            ],
            "cn_fr_dp_doc": "docs/architecture/code-audit-baseline.md",
            "code_audit_report": "docs/architecture/mit-code-audit-report.md",
        },
        "external_components": [
            {
                "alias": "lesson-plan-web",
                "remote_url": "https://github.com/example/lesson-plan-web",
                "pinned_ref": "main",
                "pinned_commit": "f00a3d7c80f845ce61a14fea3be6cbfb526c72e7",
                "compare_or_pr_urls": [
                    "https://github.com/example/lesson-plan-web/compare/8130931...f00a3d7",
                ],
                "reproducible_commands": ["npm test", "npm run build"],
            },
            {
                "alias": "Plug-ins",
                "remote_url": "https://github.com/example/Plug-ins",
                "pinned_ref": "v0.3.28",
                "pinned_commit": "0723982ba5d9266be4d794935c6c709e84e88875",
                "compare_or_pr_urls": [
                    "https://github.com/example/Plug-ins/compare/b3a266e...v0.3.28",
                ],
                "reproducible_commands": ["npm test", "npm run check"],
            },
            {
                "alias": "doubao_plug-ins",
                "remote_url": "https://github.com/example/doubao_plug-ins",
                "pinned_ref": "v2.0.20",
                "pinned_commit": "41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc",
                "compare_or_pr_urls": [
                    "https://github.com/example/doubao_plug-ins/compare/adea21e...v2.0.20",
                ],
                "reproducible_commands": ["npm --prefix prototype/m1-mac-native test"],
            },
        ],
        "verified_results": {
            "primary_unittest": "PASS",
            "baseline_verifier": "PASS",
        },
        "acceptance_criteria": {
            "diff_locatable": True,
            "cn_fr_explicit": True,
            "checks_reproducible": True,
            "doc_audit_isolated": True,
        },
    }


def _populate_complete_issue_7_artifacts(
    repo_dir: Path,
    manifest_override: dict[str, object] | None = None,
    include_guardrail_banner: bool = True,
) -> None:
    (repo_dir / baseline.CODE_BASELINE_DOC_REL_PATH).write_text(
        "# Code Audit Baseline\n\n## CN -> FR -> DP\n- CN-1 -> FR-1 -> DP-1\n",
        encoding="utf-8",
    )
    mit_report = repo_dir / baseline.MIT_CODE_AUDIT_REPORT_REL_PATH
    mit_report.parent.mkdir(parents=True, exist_ok=True)
    mit_report.write_text(
        "# MIT Code Audit Report\n\n## CN / FR / DP Matrix\n- CN-1 -> FR-1 -> DP-1\n",
        encoding="utf-8",
    )
    banner = (
        f"> [!IMPORTANT]\n> 本文件仅审计讲座文档链，{baseline.NON_MERGE_APPROVAL_PHRASE}。\n\n"
        if include_guardrail_banner
        else ""
    )
    (repo_dir / baseline.LECTURE_DOC_AUDIT_REL_PATH).write_text(
        f"# MIT 公理设计审计报告\n\n{banner}## 1. 范围与结论\n",
        encoding="utf-8",
    )
    manifest_payload = manifest_override if manifest_override is not None else _build_complete_manifest_payload()
    manifest_path = repo_dir / baseline.MANIFEST_REL_PATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest_payload, ensure_ascii=False, indent=2), encoding="utf-8")


class SanitizeRemoteUrlTests(unittest.TestCase):
    def test_strips_credentials_and_preserves_safe_urls(self) -> None:
        self.assertEqual(
            baseline.sanitize_remote_url("https://user:ghp_secret123@github.com/org/repo.git"),
            "https://github.com/org/repo.git",
        )
        self.assertEqual(
            baseline.sanitize_remote_url("http://token@localhost:8080/team/repo"),
            "http://localhost:8080/team/repo",
        )
        self.assertEqual(
            baseline.sanitize_remote_url("https://github.com/netbaby7503/report_paper-"),
            "https://github.com/netbaby7503/report_paper-",
        )
        self.assertEqual(
            baseline.sanitize_remote_url("git@github.com:netbaby7503/report_paper-.git"),
            "git@github.com:netbaby7503/report_paper-.git",
        )
        self.assertIsNone(baseline.sanitize_remote_url(""))
        self.assertIsNone(baseline.sanitize_remote_url(None))


class SyntheticFixtureBaselineTests(unittest.TestCase):
    def test_isolated_fixture_passes_and_degrades_missing_siblings_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            primary = parent / "report_paper-"
            _create_synthetic_primary_repo(
                primary,
                origin_url="https://bot:secret_token@github.com/example/report_paper-",
            )

            report = baseline.audit_baseline(primary)

        self.assertEqual(report["primary_baseline_status"], "PASS")
        self.assertFalse(report["manifest_present"])
        self.assertEqual(report["manifest_path"], "docs/architecture/audit-baseline-manifest.json")
        self.assertFalse(report["issue_7_ready"])
        self.assertEqual(report["issue_7_criteria_total"], 4)
        self.assertEqual(report["issue_7_criteria_passed"], 0)
        self.assertEqual(report["external_repos_total"], 3)
        self.assertEqual(report["external_repos_present_count"], 0)
        self.assertEqual(report["external_repos_clean_count"], 0)
        self.assertEqual(report["external_worktrees_total"], 3)
        self.assertEqual(report["external_worktrees_present_count"], 0)
        self.assertEqual(report["external_worktrees_clean_count"], 0)
        self.assertEqual(
            report["overall_audit_scope"],
            "primary_repo_only_external_not_present_on_host",
        )

        # Remote URL must be sanitized (no secret token leaked).
        origin_url = report["primary_repository"]["git"]["origin_url"]
        self.assertEqual(origin_url, "https://github.com/example/report_paper-")
        self.assertNotIn("secret_token", json.dumps(report))

        # Every external candidate and referenced worktree must gracefully report not_present_on_host.
        for ext in report["external_repositories"]:
            self.assertEqual(ext["status"], "not_present_on_host")
            self.assertFalse(ext["git"]["present_on_host"])
            self.assertEqual(ext["referenced_worktree"]["status"], "not_present_on_host")

    def test_synthetic_siblings_distinguish_clean_and_dirty_honestly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            primary = parent / "report_paper-"
            _create_synthetic_primary_repo(primary)

            # Create one clean external sibling: Plug-ins
            plugins = parent / "Plug-ins"
            _init_git_repo(plugins, "https://github.com/example/Plug-ins")
            for rel in ("addon/js/sync.js", "addon/js/main.js", "Cargo.toml", "package.json"):
                fp = plugins / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text("stub\n", encoding="utf-8")
            _git(plugins, "add", ".")
            _git(plugins, "commit", "-m", "clean plugins baseline")

            # Create one dirty external sibling: lesson-plan-web
            lpw = parent / "lesson-plan-web"
            _init_git_repo(lpw, "https://github.com/example/lesson-plan-web")
            (lpw / "package.json").write_text('{"name":"lpw"}\n', encoding="utf-8")
            _git(lpw, "add", ".")
            _git(lpw, "commit", "-m", "init lpw")
            (lpw / "untracked.txt").write_text("dirty\n", encoding="utf-8")

            report = baseline.audit_baseline(primary)

        self.assertEqual(report["primary_baseline_status"], "PASS")
        self.assertEqual(report["external_repos_total"], 3)
        self.assertEqual(report["external_repos_present_count"], 2)
        self.assertEqual(report["external_repos_clean_count"], 1)
        self.assertEqual(
            report["overall_audit_scope"],
            "primary_repo_verified_external_repos_partial_or_dirty",
        )

        by_alias = {item["alias"]: item for item in report["external_repositories"]}
        self.assertEqual(by_alias["Plug-ins"]["status"], "clean")
        self.assertEqual(by_alias["Plug-ins"]["verified_files_present_count"], 4)
        self.assertEqual(by_alias["lesson-plan-web"]["status"], "dirty")
        self.assertEqual(by_alias["lesson-plan-web"]["git"]["dirty_untracked_count"], 1)
        self.assertEqual(by_alias["doubao_plug-ins"]["status"], "not_present_on_host")

    def test_missing_core_module_fails_primary_baseline_and_cli_exits_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "report_paper-"
            _create_synthetic_primary_repo(primary)
            (primary / "src" / "report_paper" / "audit_engine.py").unlink()

            report = baseline.audit_baseline(primary)
            self.assertEqual(report["primary_baseline_status"], "FAIL")
            self.assertFalse(report["primary_repository"]["checks"]["core_fr_dp_modules"])
            self.assertEqual(report["overall_audit_scope"], "primary_repo_incomplete")

            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                exit_code = baseline.main(["--repo-root", str(primary), "--json"])
            self.assertEqual(exit_code, 1)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["primary_baseline_status"], "FAIL")

    def test_non_git_directory_handles_gracefully_without_crashing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plain_dir = Path(tmp) / "not-a-repo"
            plain_dir.mkdir()
            report = baseline.audit_baseline(plain_dir)

        self.assertEqual(report["primary_baseline_status"], "FAIL")
        self.assertEqual(report["primary_repository"]["git"]["working_tree"], "not_a_git_repo")
        self.assertFalse(report["primary_repository"]["git"]["is_git_repo"])
        self.assertFalse(report["issue_7_ready"])

    def test_issue_7_criteria_ready_with_complete_manifest_and_guardrail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "report_paper-"
            _create_synthetic_primary_repo(primary)
            _populate_complete_issue_7_artifacts(primary)

            report = baseline.audit_baseline(primary)
            human_text = baseline.format_human_report(report)

        self.assertEqual(report["primary_baseline_status"], "PASS")
        self.assertTrue(report["manifest_present"])
        self.assertEqual(report["manifest_path"], "docs/architecture/audit-baseline-manifest.json")
        self.assertEqual(
            report["issue_7_criteria"],
            {
                "diff_locatable": True,
                "cn_fr_explicit": True,
                "checks_reproducible": True,
                "doc_audit_isolated": True,
            },
        )
        self.assertEqual(report["issue_7_criteria_passed"], 4)
        self.assertEqual(report["issue_7_criteria_total"], 4)
        self.assertTrue(report["issue_7_ready"])

        summary = report["pinned_manifest_summary"]
        self.assertEqual(
            summary["compare_url"],
            "https://github.com/example/report_paper-/compare/e29caa4...7d95c49",
        )
        self.assertEqual(summary["head_commit"], "7d95c49d6cdb42d0b6d34f37fdcf8add769ec8a0")
        self.assertEqual(len(summary["external_components"]), 3)
        self.assertEqual(summary["external_components"][1]["pinned_ref"], "v0.3.28")

        self.assertIn("Issue #7 Acceptance     : 4/4 (READY)", human_text)
        self.assertIn("Pinned Immutable GitHub Baselines", human_text)
        self.assertIn("Local Workstation Checkout Notes", human_text)

    def test_issue_7_criteria_fails_when_doc_guardrail_missing(self) -> None:
        # Case 1: Banner missing from lecture doc audit report.
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "report_paper-"
            _create_synthetic_primary_repo(primary)
            _populate_complete_issue_7_artifacts(primary, include_guardrail_banner=False)

            report_no_banner = baseline.audit_baseline(primary)

        self.assertEqual(report_no_banner["primary_baseline_status"], "PASS")
        self.assertFalse(report_no_banner["issue_7_criteria"]["doc_audit_isolated"])
        self.assertEqual(report_no_banner["issue_7_criteria_passed"], 3)
        self.assertFalse(report_no_banner["issue_7_ready"])

        # Case 2: Banner present, but manifest doc_audit_is_not_merge_approval flag is False.
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "report_paper-"
            _create_synthetic_primary_repo(primary)
            manifest_bad_flag = _build_complete_manifest_payload()
            manifest_bad_flag["doc_audit_is_not_merge_approval"] = False
            _populate_complete_issue_7_artifacts(
                primary,
                manifest_override=manifest_bad_flag,
                include_guardrail_banner=True,
            )

            report_bad_flag = baseline.audit_baseline(primary)

        self.assertEqual(report_bad_flag["primary_baseline_status"], "PASS")
        self.assertFalse(report_bad_flag["issue_7_criteria"]["doc_audit_isolated"])
        self.assertEqual(report_bad_flag["issue_7_criteria_passed"], 3)
        self.assertFalse(report_bad_flag["issue_7_ready"])

    def test_issue_7_criteria_fails_when_external_compare_url_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            primary = Path(tmp) / "report_paper-"
            _create_synthetic_primary_repo(primary)
            manifest_missing_compare = _build_complete_manifest_payload()
            ext_list = manifest_missing_compare["external_components"]
            assert isinstance(ext_list, list)
            ext_list[0]["compare_or_pr_urls"] = []  # type: ignore[index]
            _populate_complete_issue_7_artifacts(
                primary,
                manifest_override=manifest_missing_compare,
            )

            report = baseline.audit_baseline(primary)

        self.assertEqual(report["primary_baseline_status"], "PASS")
        self.assertFalse(report["issue_7_criteria"]["diff_locatable"])
        self.assertTrue(report["issue_7_criteria"]["cn_fr_explicit"])
        self.assertTrue(report["issue_7_criteria"]["checks_reproducible"])
        self.assertTrue(report["issue_7_criteria"]["doc_audit_isolated"])
        self.assertEqual(report["issue_7_criteria_passed"], 3)
        self.assertFalse(report["issue_7_ready"])


class RealRepositoryBaselineTests(unittest.TestCase):
    def test_real_repository_passes_primary_baseline(self) -> None:
        report = baseline.audit_baseline(ROOT)
        self.assertEqual(report["primary_baseline_status"], "PASS")

        primary = report["primary_repository"]
        self.assertTrue(primary["git"]["is_git_repo"])
        self.assertRegex(primary["git"]["head_sha"] or "", r"^[0-9a-f]{40}$")
        self.assertTrue(primary["git"]["origin_url"])
        self.assertTrue(all(primary["checks"].values()))
        self.assertEqual(len(primary["core_modules"]), 8)
        self.assertTrue(primary["web"]["ok"])
        self.assertGreaterEqual(primary["tests"]["count"], 5)

        self.assertEqual(report["external_repos_total"], 3)
        for ext in report["external_repositories"]:
            self.assertIn(ext["status"], {"clean", "dirty", "not_present_on_host"})
            self.assertIn(
                ext["referenced_worktree"]["status"],
                {"clean", "dirty", "not_present_on_host"},
            )

    def test_cli_json_returns_exit_code_zero_and_valid_schema(self) -> None:
        completed = subprocess.run(
            [sys.executable, "-B", str(ROOT / "tools" / "audit_code_baseline.py"), "--json"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, msg=completed.stderr)
        payload = json.loads(completed.stdout)

        for key in (
            "schema_version",
            "primary_baseline_status",
            "external_repos_clean_count",
            "external_repos_total",
            "overall_audit_scope",
            "manifest_present",
            "manifest_path",
            "pinned_manifest_summary",
            "issue_7_criteria",
            "issue_7_criteria_passed",
            "issue_7_criteria_total",
            "issue_7_ready",
            "audit_boundary_notice",
            "primary_repository",
            "external_repositories",
            "recommendations",
        ):
            self.assertIn(key, payload)
        self.assertEqual(payload["primary_baseline_status"], "PASS")
        self.assertEqual(payload["external_repos_total"], 3)
        self.assertEqual(payload["issue_7_criteria_total"], 4)
        self.assertIsInstance(payload["recommendations"], list)

    def test_cli_human_summary_exits_zero(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = baseline.main([])
        self.assertEqual(exit_code, 0)
        text = stdout.getvalue()
        self.assertIn("Primary Baseline Status : PASS", text)
        self.assertIn("Issue #7 Acceptance     :", text)
        self.assertIn("Pinned Immutable GitHub Baselines", text)
        self.assertIn("Local Workstation Checkout Notes", text)
        self.assertIn("report_paper-", text)


if __name__ == "__main__":
    unittest.main()
