"""Comprehensive Issue #11 closure, hardened rehearsal parser, and Studio v1.0.1 sync tests."""

from __future__ import annotations

import ast
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import build_overview, run_full_audit
from report_paper.pipeline import EDITORIAL_STAGE_IDS, generate_project, review_project_stage
from report_paper.pm_report import build_pm_report, format_pm_report
from report_paper.quality_scorer import evaluate_quality
from report_paper.rehearsal_service import (
    FALLBACK_CASE_FILES,
    _select_outcome_header,
    audit_rehearsal,
    build_rehearsal_certificate,
)
from report_paper.storage import append_rehearsal_log

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_PKG_DIR = REPO_ROOT / "src" / "report_paper"

# Valid 1x1 transparent PNG bytes
_TINY_PNG = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_clean_workspace_fixture(
    root: Path,
    *,
    outcome_header: str = "2026-12-23 核验结论（分层）",
    outcome_values: tuple[str, str, str] = (
        "真机+降级双核验通过（PASS）",
        "真机+降级双核验通过（PASS）",
        "真机+降级双核验通过（PASS）",
    ),
    include_offline_decks: bool = True,
    missing_deck_ids: set[str] | None = None,
    include_revalidation_policy: bool = True,
    with_approved_project: bool = True,
) -> None:
    """Create a fully self-contained synthetic workspace exercising #1/#7/#9/#11."""
    missing_deck_ids = missing_deck_ids or set()

    # 1. Five canonical roles + declarative roles/manifest.json
    roles_dir = root / "roles"
    canonical_roles = [
        ("intent-auditor", "意图审计师"),
        ("corpus-curator", "本体知识库整理师"),
        ("talk-lecture-architect", "讲座架构师"),
        ("story-evidence-curator", "故事与实证素材师"),
        ("text-master", "语体精修大师"),
    ]
    stages_manifest: list[dict[str, Any]] = []
    for idx, (rid, rname) in enumerate(canonical_roles, start=1):
        rdir = roles_dir / rid
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "SKILL.md").write_text(
            f"# {rname}\n\n负责阶段 {idx}，严守证据边界与下游隔离规范。\n",
            encoding="utf-8",
        )
        (rdir / "checklists.md").write_text(
            f"# {rname} 核对清单\n\n- 严守证明边界（不能证明项明确标注）。\n",
            encoding="utf-8",
        )
        stages_manifest.append(
            {
                "stage_id": f"stage-{idx}",
                "role_id": rid,
                "name": rname,
            }
        )
    (roles_dir / "manifest.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "stages": stages_manifest,
                "governance": {
                    "downstream_isolation": {
                        "auto_transition_allowed": False,
                    }
                },
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 2. Primary 150-minute lecture manuscript (exact budget, clean tone, boundary markers) + audit doc
    lecture_dir = root / "outputs" / "ai-history-lecture"
    lecture_dir.mkdir(parents=True, exist_ok=True)
    (lecture_dir / "讲座成稿.md").write_text(
        "# AI 赋能历史教学的边界与实证\n\n"
        "## 0–30分钟｜开场与痛点定调\n\n"
        "开场回顾历史课堂教学真实痛点，明确材料证明边界与不能证明的范围。\n\n"
        "## 30–75分钟｜备课工作流与闸门设计\n\n"
        "演示 lsflow.net 11 步人工确认闸门，并准备离线降级备用方案应对断网。\n\n"
        "## 75–120分钟｜WPS 互动课件与豆包窗口演练\n\n"
        "展示 WPS 网页课件加载项翻页交接与豆包放映窗口心跳过期安全隐藏机制。\n\n"
        "## 120–150分钟｜教研复盘与现场共创\n\n"
        "总结来源边界、降级预案与三步落地路径，预留现场问答与复盘空间。\n",
        encoding="utf-8",
    )
    (lecture_dir / "来源与公理审计报告.md").write_text(
        "# 来源与公理审计报告\n\n所有主张均已核对证明边界，引用锚点完整 [src-001]。\n",
        encoding="utf-8",
    )
    (lecture_dir / "演示与现场任务.md").write_text(
        "# 三类现场演示脚本\n\n"
        "### 案例一：lsflow.net 备课流程\n"
        "- 步骤 1｜打开目标课题并展示教师确认闸门（5分钟）\n"
        "  - 操作：核对立意与史料后点击确认推进\n"
        "- 备用方案：断网时 3 秒切换至 lsflow-fallback.html 离线演示卡\n\n"
        "### 案例二：WPS 网页课件加载项\n"
        "- 步骤 1｜全屏放映并演示 3 节拍翻页交接（5分钟）\n"
        "  - 操作：翻页笔推进节拍至末态自动翻页\n"
        "- 备用方案：按 F 键切换至静态全要素兜底页 wps-addon-fallback.html\n\n"
        "### 案例三：豆包放映窗口\n"
        "- 步骤 1｜演示浮窗吸附右侧占位框与心跳过期安全隐藏（5分钟）\n"
        "  - 操作：退出放映观察窗口自动隐藏\n"
        "- 备用方案：切换至 doubao-window-fallback.html 离线四态卡\n",
        encoding="utf-8",
    )

    # 3. Verified sources.yaml (Issue #9 done)
    sources_payload = {
        "sources": [
            {
                "id": "src-001",
                "type": "primary_web",
                "status": "verified_primary_web",
                "title": "历史课标与教研一手档案",
                "claims": ["历史课堂强调史料实证与边界意识"],
                "locator": {"url": "https://example.edu/history-curriculum"},
                "revision": {"retrieved_at": "2026-12-23"},
                "can_prove": "证明课标对史料实证能力的核心要求",
                "cannot_prove": "不能证明单一工具可替代教师史料研判",
            },
            {
                "id": "src-002",
                "type": "repo_snapshot",
                "status": "verified_repo_snapshot",
                "title": "三类演示锁定源码快照",
                "claims": ["三类演示均已锁定远端不可变 Commit SHA"],
                "locator": {"repository_alias": "lesson-plan-web"},
                "revision": {"commit": "09c6c407cfa8bef7646983a64073a574cb28aa54"},
                "can_prove": "证明核心闸门与降级逻辑已在源码版本固化",
                "cannot_prove": "不能证明未测试新版本兼容所有环境",
            },
        ]
    }
    (root / "sources.yaml").write_text(
        json.dumps(sources_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 4. Offline fallback bundle + 6 PNG screenshots + manifest.json + rehearsal-evidence.json
    fallback_dir = lecture_dir / "offline-fallback"
    shots_dir = fallback_dir / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    manifest_cases: list[dict[str, Any]] = []
    manifest_shots: list[dict[str, Any]] = []

    hub_html = b"<!doctype html><html><body>Offline Fallback Hub</body></html>"
    (fallback_dir / "index.html").write_bytes(hub_html)
    flow_html = b"<!doctype html><html><body>Flow Cards</body></html>"
    (fallback_dir / "flow-cards.html").write_bytes(flow_html)

    if include_offline_decks:
        for cid, fname in FALLBACK_CASE_FILES.items():
            if cid in missing_deck_ids:
                continue
            deck_bytes = f"<!doctype html><html><body>Offline Deck {cid}</body></html>".encode("utf-8")
            (fallback_dir / fname).write_bytes(deck_bytes)
            manifest_cases.append(
                {
                    "id": cid,
                    "path": fname,
                    "sha256": _sha256_bytes(deck_bytes),
                }
            )

    shot_specs = [
        ("shot-case1-live", "lsflow", "case1-lsflow-live.png"),
        ("shot-case1-fb", "lsflow", "case1-lsflow-fallback.png"),
        ("shot-case2-handoff", "wps-addin", "case2-wps-handoff.png"),
        ("shot-case2-static", "wps-addin", "case2-wps-static.png"),
        ("shot-case3-pos", "doubao-window", "case3-doubao-positioned.png"),
        ("shot-case3-hb", "doubao-window", "case3-doubao-heartbeat.png"),
    ]
    for sid, cid, fname in shot_specs:
        (shots_dir / fname).write_bytes(_TINY_PNG)
        manifest_shots.append(
            {
                "id": sid,
                "case_id": cid,
                "title": sid,
                "path": f"screenshots/{fname}",
                "kind": "offline_fallback",
                "sha256": _sha256_bytes(_TINY_PNG),
                "bytes": len(_TINY_PNG),
            }
        )

    reval_policy = (
        {
            "mandatory": True,
            "max_validity_days": 30,
            "triggers": [
                {"id": "commit_sha_changed", "label": "外部源码版本变更"},
                {"id": "os_version_changed", "label": "操作系统版本升级"},
                {"id": "wps_version_changed", "label": "WPS 版本变更"},
                {"id": "tcc_permissions_revoked", "label": "系统权限撤销"},
            ],
        }
        if include_revalidation_policy
        else None
    )

    manifest_doc: dict[str, Any] = {
        "generated_at": "2026-12-23T00:00:00Z",
        "offline_ready": include_offline_decks and not missing_deck_ids,
        "hub": {"path": "index.html", "sha256": _sha256_bytes(hub_html)},
        "flow_cards": {"path": "flow-cards.html", "sha256": _sha256_bytes(flow_html)},
        "cases": manifest_cases,
        "screenshots": manifest_shots,
    }
    if reval_policy is not None:
        manifest_doc["revalidation_policy"] = reval_policy
    (fallback_dir / "manifest.json").write_text(
        json.dumps(manifest_doc, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    evidence_doc: dict[str, Any] = {
        "schema_version": 1,
        "issue_number": 11,
        "updated_at": "2026-12-23T00:00:00Z",
        "environment_snapshot": {
            "os_name": "macOS",
            "os_version": "27.2.1",
            "accessibility_granted": True,
            "screen_recording_granted": True,
            "wps_office_detected": True,
            "wps_office_version": "12.1.30324",
        },
        "cases": [
            {
                "case_id": "case-1-lsflow-gate",
                "name": "lsflow.net",
                "pinned_repo": "netbaby7503/lesson-plan-web",
                "pinned_ref": "origin/main",
                "pinned_commit": "09c6c407cfa8bef7646983a64073a574cb28aa54",
            },
            {
                "case_id": "case-2-wps-addon-handoff",
                "name": "WPS 网页课件加载项",
                "pinned_repo": "netbaby7503/Plug-ins",
                "pinned_ref": "v0.3.28",
                "pinned_commit": "0723982ba5d9266be4d794935c6c709e84e88875",
            },
            {
                "case_id": "case-3-doubao-window-fallback",
                "name": "豆包放映窗口",
                "pinned_repo": "netbaby7503/doubao_plug-ins",
                "pinned_ref": "v2.0.20",
                "pinned_commit": "41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc",
            },
        ],
    }
    if reval_policy is not None:
        evidence_doc["revalidation_policy"] = reval_policy
    (lecture_dir / "rehearsal-evidence.json").write_text(
        json.dumps(evidence_doc, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 5. Rehearsal evidence Markdown (Section 1.2 + Section 2.1)
    c1_out, c2_out, c3_out = outcome_values
    (lecture_dir / "演示演练证据.md").write_text(
        "# 三类现场演示的版本与演练证据\n\n"
        "## 1. 宿主环境快照与锁定代码版本\n\n"
        "| 案例 | 锁定仓库与引用 | 锁定 Commit SHA | 本地工作区核验与自动化测试结果 |\n"
        "|---|---|---|---|\n"
        "| 案例一：`lsflow.net` | lesson-plan-web (origin/main) | `09c6c407cfa8bef7646983a64073a574cb28aa54` | PASS |\n"
        "| 案例二：WPS 网页课件加载项 | Plug-ins (v0.3.28) | `0723982ba5d9266be4d794935c6c709e84e88875` | 204/204 PASS |\n"
        "| 案例三：豆包放映窗口 | doubao_plug-ins (v2.0.20) | `41bd9b0bc9e2b3d41eaf48180b446b8c1feefccc` | 94/98 PASS |\n\n"
        "## 2. 逐案例演练记录\n\n"
        f"| 案例 | 现场前置条件 | 应观察到的结果 | {outcome_header} | 证据位置 |\n"
        "|---|---|---|---|---|\n"
        f"| 案例一：`lsflow.net` | 演示账号与断网切换路径 | 教师确认推进；断网切离线备用卡 | {c1_out} | `lsflow-fallback.html` |\n"
        f"| 案例二：WPS 网页课件加载项 | WPS 12.1 + 翻页笔 | 3 节拍交接；故障一键切静态备用页 | {c2_out} | `wps-addon-fallback.html` |\n"
        f"| 案例三：豆包放映窗口 | macOS TCC 授权已开 | 浮窗吸附占位框；心跳过期安全隐藏 | {c3_out} | `doubao-window-fallback.html` |\n",
        encoding="utf-8",
    )

    # 6. Synthetic tools scripts (baseline audit + drift check)
    tools_dir = root / "tools"
    tools_dir.mkdir(parents=True, exist_ok=True)
    (tools_dir / "audit_code_baseline.py").write_text(
        "def audit_baseline(repo_root):\n"
        "    return {\n"
        "        'primary_baseline_status': 'PASS',\n"
        "        'overall_status': 'PASS',\n"
        "        'primary_commit': '92bbc1ec33d6b601aea3e9380d05123908b12df6',\n"
        "        'issue_7_ready': True,\n"
        "        'issue_7_criteria_passed': 4,\n"
        "        'issue_7_criteria_total': 4,\n"
        "        'external_repos_total': 3,\n"
        "        'external_repos_present_count': 3,\n"
        "        'external_repos_clean_count': 3,\n"
        "        'manifest_present': True,\n"
        "    }\n",
        encoding="utf-8",
    )
    (tools_dir / "verify_rehearsal_bundle.py").write_text(
        "import argparse, json\n"
        "p = argparse.ArgumentParser()\n"
        "p.add_argument('--repo-root')\n"
        "p.add_argument('--check-drift', action='store_true')\n"
        "p.add_argument('--json', action='store_true')\n"
        "p.parse_args()\n"
        "print(json.dumps({'drift_status': 'CLEAN', 'drift_checks': [{'id': 'os_version_check', 'status': 'PASS'}]}))\n",
        encoding="utf-8",
    )

    # 7. Saved approved project so Issue #1 is also done
    if with_approved_project:
        created = generate_project(
            root,
            {
                "title": "AI 赋能历史教学实证讲座",
                "audience": "中学历史教研员与一线教师",
                "duration_minutes": 150,
                "goal": "交付可核验、可降级的历史教研专题讲座",
            },
        )
        slug = str(created["slug"])
        for stage_id in EDITORIAL_STAGE_IDS:
            review_project_stage(
                root,
                slug,
                {
                    "stage_id": stage_id,
                    "decision": "approved",
                    "reviewer": "周老师",
                    "notes": "已审阅放行",
                },
            )


def _collect_ast_cycles(pkg_dir: Path) -> tuple[int, list[list[str]]]:
    module_names = {p.stem for p in pkg_dir.glob("*.py")}
    graph: dict[str, set[str]] = {name: set() for name in sorted(module_names)}
    for py_file in sorted(pkg_dir.glob("*.py")):
        mod = py_file.stem
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        deps: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "report_paper":
                        deps.add("__init__")
                    elif alias.name.startswith("report_paper."):
                        target = alias.name.split(".")[1]
                        if target in module_names:
                            deps.add(target)
            elif isinstance(node, ast.ImportFrom):
                if node.level > 0:
                    if node.module:
                        target = node.module.split(".")[0]
                        if target in module_names:
                            deps.add(target)
                    else:
                        for alias in node.names:
                            deps.add(alias.name if alias.name in module_names else "__init__")
                elif node.module == "report_paper":
                    for alias in node.names:
                        deps.add(alias.name if alias.name in module_names else "__init__")
                elif node.module and node.module.startswith("report_paper."):
                    target = node.module.split(".")[1]
                    if target in module_names:
                        deps.add(target)
        deps.discard(mod)
        graph[mod] = deps

    cycles: list[list[str]] = []
    state: dict[str, int] = {}

    def dfs(node: str, stack: list[str]) -> None:
        state[node] = 1
        for nxt in sorted(graph.get(node, ())):
            if state.get(nxt, 0) == 1:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
            elif state.get(nxt, 0) == 0:
                dfs(nxt, stack + [nxt])
        state[node] = 2

    for mod in sorted(graph):
        if state.get(mod, 0) == 0:
            dfs(mod, [mod])
    return len(module_names), cycles


class TestIssue11ClosureAndParserHardening(unittest.TestCase):
    """Verify hardened rehearsal parser, Issue #11 closure, honesty invariants, and v1.0.1 sync."""

    def test_studio_version_1_0_1_and_zero_ast_cycles(self) -> None:
        self.assertEqual(__version__, "1.0.1")
        pyproject_text = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('version = "1.0.1"', pyproject_text)
        index_html = (REPO_ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("v1.0.1 · Local", index_html)

        module_count, cycles = _collect_ast_cycles(SRC_PKG_DIR)
        self.assertGreaterEqual(module_count, 20)
        self.assertEqual(cycles, [], f"Detected circular imports: {cycles}")

    def test_outcome_header_selection_and_hardened_table_parsing(self) -> None:
        # 1. Exact '本次结果' always preferred over other matching columns
        self.assertEqual(
            _select_outcome_header(["案例", "应观察到的结果", "2026-12-23 核验结论", "本次结果"]),
            "本次结果",
        )
        # 2. Renamed '核验结论' header selected while ignoring '应观察到的结果'
        self.assertEqual(
            _select_outcome_header(["案例", "现场前置条件", "应观察到的结果", "2026-12-22 核验结论（分层）", "证据位置"]),
            "2026-12-22 核验结论（分层）",
        )
        # 3. Generic '*结果' header selected while skipping '应观察到的结果'
        self.assertEqual(
            _select_outcome_header(["案例", "现场前置条件", "应观察到的结果", "演练实测结果", "证据位置"]),
            "演练实测结果",
        )

        # Verify both '本次结果' and '核验结论' work end-to-end in synthetic fixtures
        for header in ("本次结果", "2026-12-23 核验结论（分层）", "实测结果"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                _write_clean_workspace_fixture(
                    root,
                    outcome_header=header,
                    outcome_values=(
                        "真机+降级双核验通过（PASS）",
                        "线下单测通过（PASS），真实全屏录屏仍待采集（Pending）",
                        "未通过（FAIL）",
                    ),
                )
                reh = audit_rehearsal(root)
                by_id = {c["id"]: c for c in reh["cases"]}
                self.assertEqual(by_id["lsflow"]["status"], "verified", f"header={header}")
                self.assertEqual(by_id["wps-addin"]["status"], "not_run", f"header={header}")
                self.assertEqual(by_id["doubao-window"]["status"], "not_run", f"header={header}")
                self.assertFalse(by_id["lsflow"]["live_log_verified"])

    def test_issue11_full_closure_via_markdown_reaches_100_pass_and_clears_pm_blockers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_clean_workspace_fixture(
                root,
                outcome_header="2026-12-23 核验结论（分层）",
                outcome_values=(
                    "真机+降级双核验通过（PASS）",
                    "真机+降级双核验通过（PASS）",
                    "真机+降级双核验通过（PASS）",
                ),
            )

            reh = audit_rehearsal(root)
            self.assertEqual(len(reh["cases"]), 3)
            self.assertTrue(all(c["status"] == "verified" for c in reh["cases"]))

            # Overview: #1, #7, #9, #11 all done + polished #11 note
            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}
            for issue_num in (1, 7, 9, 11):
                self.assertEqual(by_id[issue_num]["status"], "done", by_id[issue_num])
            self.assertEqual(
                by_id[11]["note"],
                "离线备用演示页 3/3 已就绪，已采集 6 张脱敏截图，已启用重验规则，已登记演练日志 0 条，真机+降级双核验 3/3 个场景（全部通过）。",
            )

            # Quality scorer: 100.0/100, Grade A, 0 open issue/blocker recommendations
            quality = evaluate_quality(root)
            self.assertEqual(quality["score"], 100.0)
            self.assertEqual(quality["grade"], "A")
            self.assertFalse(quality["blocked"])
            self.assertEqual(quality["failed_blockers"], [])
            open_remediations = [
                rec
                for rec in quality["recommendations"]
                if any(tok in rec for tok in ("Issue #", "阻断", "待核", "尚未完成", "补充"))
            ]
            self.assertEqual(open_remediations, [], quality["recommendations"])

            # Full audit: PASS and 100.0 consistency
            full = run_full_audit(root)
            self.assertEqual(full["overall"], "PASS")
            self.assertEqual(full["quality_score"]["score"], 100.0)
            self.assertEqual(full["quality_score"]["grade"], "A")

            # Rehearsal certificate: ready for sign-off
            cert = build_rehearsal_certificate(root)
            self.assertTrue(cert["issue_11_sign_off_ready"], cert["sign_off_checklist"])
            self.assertTrue(all(item["passed"] for item in cert["sign_off_checklist"]))

            # PM Report: highlights #11 completed in [WHAT], clears [P1 | #11], recommends 30-day drill
            pm = build_pm_report(root)
            self.assertTrue(pm["metrics"]["issue_11_ready"])
            what_text = "\n".join(pm["what"]["bullets"])
            self.assertIn("Issue #11 已完成", what_text)
            self.assertIn("真机+降级双核验 3/3 全部通过", what_text)

            for act in pm["now_what"]["actions"]:
                self.assertNotEqual(
                    (act["priority"], act["issue"]),
                    ("P1", "#11"),
                    f"Expected [P1 | #11] cleared from NOW WHAT, got: {pm['now_what']['actions']}",
                )
                self.assertNotIn(act["priority"], ("P0", "P1"), pm["now_what"]["actions"])
            now_text = "\n".join(a["action"] for a in pm["now_what"]["actions"])
            self.assertIn("30 天", now_text)
            self.assertIn("verify_rehearsal_bundle.py --check-drift", now_text)

            formatted = format_pm_report(pm)
            self.assertNotIn("[P1 | #11]", formatted)

    def test_issue11_closure_via_persisted_live_hardware_logs_promotes_status(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Markdown still says 未运行 / Pending
            _write_clean_workspace_fixture(
                root,
                outcome_header="本次结果",
                outcome_values=("未运行", "待真机实测（Pending）", "未运行"),
            )

            # Before logging: 0/3 verified
            reh_before = audit_rehearsal(root)
            self.assertTrue(all(c["status"] == "not_run" for c in reh_before["cases"]))
            self.assertTrue(all(c["live_log_verified"] is False for c in reh_before["cases"]))

            # Persist 3 live_hardware PASS + fallback_verified logs
            for cid in ("lsflow", "wps-addin", "doubao-window"):
                append_rehearsal_log(
                    root,
                    {
                        "case_id": cid,
                        "result": "PASS",
                        "rehearsal_mode": "live_hardware",
                        "fallback_verified": True,
                        "duration_sec": 120,
                        "artifact_path": f"recordings/{cid}-classroom-20261223.mp4",
                        "notes": "教室真机投屏与3秒离线切回均实测通过",
                    },
                )

            reh_after = audit_rehearsal(root)
            for case in reh_after["cases"]:
                self.assertTrue(case["live_log_verified"], case)
                self.assertEqual(case["status"], "verified", case)

            ov = build_overview(root)
            by_id = {item["id"]: item for item in ov["issues_progress"]}
            self.assertEqual(by_id[11]["status"], "done")
            self.assertEqual(
                by_id[11]["note"],
                "离线备用演示页 3/3 已就绪，已采集 6 张脱敏截图，已启用重验规则，已登记演练日志 3 条，真机+降级双核验 3/3 个场景（全部通过）。",
            )

            quality = evaluate_quality(root)
            self.assertEqual(quality["score"], 100.0)
            self.assertEqual(quality["grade"], "A")
            self.assertEqual(run_full_audit(root)["overall"], "PASS")
            self.assertTrue(build_rehearsal_certificate(root)["issue_11_sign_off_ready"])

            pm = build_pm_report(root)
            self.assertTrue(pm["metrics"]["issue_11_ready"])
            self.assertNotIn("[P1 | #11]", format_pm_report(pm))

    def test_negative_honesty_offline_fallback_and_fail_logs_never_falsely_verify(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_clean_workspace_fixture(
                root,
                outcome_header="2026-12-22 核验结论（分层）",
                outcome_values=(
                    "线上公开入口 + 离线应急卡已实测（PASS）；教室实机录屏仍待采集（Pending）",
                    "未运行",
                    "待真机演练",
                ),
            )

            # Log offline_fallback PASS+fallback for all 3 cases + live_hardware FAIL + live_hardware without fallback
            for cid in ("lsflow", "wps-addin", "doubao-window"):
                append_rehearsal_log(
                    root,
                    {
                        "case_id": cid,
                        "result": "PASS",
                        "rehearsal_mode": "offline_fallback",
                        "fallback_verified": True,
                        "notes": "仅离线备用卡自检，非真实教室硬件",
                    },
                )
            append_rehearsal_log(
                root,
                {
                    "case_id": "lsflow",
                    "result": "FAIL",
                    "rehearsal_mode": "live_hardware",
                    "fallback_verified": True,
                    "notes": "真机网络波动导致失败",
                },
            )
            append_rehearsal_log(
                root,
                {
                    "case_id": "wps-addin",
                    "result": "PASS",
                    "rehearsal_mode": "live_hardware",
                    "fallback_verified": False,
                    "notes": "真机通过但未验证降级切回",
                },
            )

            reh = audit_rehearsal(root)
            for case in reh["cases"]:
                self.assertFalse(case["live_log_verified"], case)
                self.assertEqual(case["status"], "not_run", case)

            cert = build_rehearsal_certificate(root)
            self.assertFalse(cert["issue_11_sign_off_ready"])
            signoff_item = next(
                item for item in cert["sign_off_checklist"] if item["id"] == "live_hardware_rehearsal_signoff"
            )
            self.assertFalse(signoff_item["passed"])

            # Also ensure full audit stays WARN (not PASS)
            self.assertEqual(run_full_audit(root)["overall"], "WARN")

    def test_live_hardware_log_requires_offline_fallback_deck_for_promotion(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_clean_workspace_fixture(
                root,
                outcome_header="本次结果",
                outcome_values=("未运行", "未运行", "未运行"),
                missing_deck_ids={"doubao-window"},
            )
            for cid in ("lsflow", "wps-addin", "doubao-window"):
                append_rehearsal_log(
                    root,
                    {
                        "case_id": cid,
                        "result": "PASS",
                        "rehearsal_mode": "live_hardware",
                        "fallback_verified": True,
                        "notes": "真机实测通过",
                    },
                )

            reh = audit_rehearsal(root)
            by_id = {c["id"]: c for c in reh["cases"]}
            self.assertTrue(by_id["lsflow"]["live_log_verified"])
            self.assertEqual(by_id["lsflow"]["status"], "verified")
            self.assertTrue(by_id["wps-addin"]["live_log_verified"])
            self.assertEqual(by_id["wps-addin"]["status"], "verified")
            # doubao-window lacks its offline fallback deck -> cannot promote to verified
            self.assertTrue(by_id["doubao-window"]["live_log_verified"])
            self.assertFalse(by_id["doubao-window"]["fallback_available"])
            self.assertEqual(by_id["doubao-window"]["status"], "not_run")
            self.assertFalse(build_rehearsal_certificate(root)["issue_11_sign_off_ready"])


if __name__ == "__main__":
    unittest.main()
