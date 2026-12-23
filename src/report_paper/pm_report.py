"""Executive Writing PM Report ('What / Gut / So What / Now What') generator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import (
    audit_budget,
    audit_code_baseline,
    audit_rehearsal,
    audit_sources,
    inspect_offline_fallback,
)
from report_paper.pipeline import EDITORIAL_STAGE_IDS, list_projects
from report_paper.quality_scorer import evaluate_quality
from report_paper.roles_registry import discover_manuscripts, discover_roles
from report_paper.storage import load_rehearsal_logs


def build_pm_report(repo_root: Path) -> dict[str, Any]:
    """Synthesize live workspace telemetry into Issue #1's 4-part Writing PM framework."""
    root = repo_root.resolve()
    roles = discover_roles(root)
    manuscripts = discover_manuscripts(root)
    projects = list_projects(root)
    budget = audit_budget(root)
    sources = audit_sources(root)
    rehearsal = audit_rehearsal(root)
    rehearsal_logs = load_rehearsal_logs(root)
    fallback = inspect_offline_fallback(root)
    baseline = audit_code_baseline(root)
    quality = evaluate_quality(
        root,
        budget=budget,
        sources=sources,
        rehearsal=rehearsal,
        roles=roles,
        manuscripts=manuscripts,
    )

    rehearsal_cases = rehearsal.get("cases") or []
    total_gates_possible = len(projects) * len(EDITORIAL_STAGE_IDS)
    approved_gates_total = sum(int(p.get("approved_stages_count") or 0) for p in projects)
    approved_projects_count = sum(1 for p in projects if p.get("editorial_status") == "APPROVED")
    revision_projects_count = sum(
        1 for p in projects if p.get("editorial_status") == "REVISION_REQUESTED"
    )

    # Count cases with hardware PASS + fallback verified via markdown OR persisted logs
    pass_fallback_logged_ids = {
        str(entry.get("case_id"))
        for entry in rehearsal_logs
        if str(entry.get("result") or "").upper() == "PASS" and entry.get("fallback_verified") is True
    }
    hardware_verified_cases = sum(
        1
        for c in rehearsal_cases
        if c.get("status") == "verified" or str(c.get("id")) in pass_fallback_logged_ids
    )

    sources_total = int(sources.get("total") or 0)
    sources_verified = int(sources.get("verified") or 0)
    sources_pending = int(sources.get("pending") or 0)
    sources_errors = int(sources.get("errors") or 0)
    overlay_verified = int(sources.get("overlay_verified_count") or 0)
    has_checker_script = (root / "tools" / "check_sources.py").is_file()
    issue_9_ready = bool(sources.get("issue_9_ready", False))
    issue_9_criteria_passed = int(
        sources.get("issue_9_criteria_passed") or (4 if issue_9_ready else 0)
    )
    issue_9_criteria_total = int(sources.get("issue_9_criteria_total") or 4)
    ref_checks = sources.get("reference_checks") or {}
    dangling_refs_count = len(ref_checks.get("dangling_refs") or [])
    missing_backrefs_count = len(ref_checks.get("missing_backrefs") or [])
    path_leaks_count = len(ref_checks.get("path_leaks") or [])
    issue_9_done = (
        sources_total > 0
        and sources_errors == 0
        and sources_pending == 0
        and (issue_9_ready is True or not has_checker_script)
    )

    decks_ready = int(fallback.get("decks_ready") or 0)
    decks_total = int(fallback.get("decks_total") or 3)
    screenshots_count = int(rehearsal.get("screenshots_count") or 0)
    reval_policy = rehearsal.get("revalidation_policy")
    reval_mandatory = isinstance(reval_policy, dict) and bool(reval_policy.get("mandatory"))
    reval_triggers_count = (
        len(reval_policy.get("triggers") or [])
        if isinstance(reval_policy, dict)
        else 0
    )

    issue_1_done = len(roles) >= 5 and len(manuscripts) >= 1 and len(projects) >= 1
    issue_7_done = (
        baseline.get("primary_baseline_status") == "PASS"
        and baseline.get("issue_7_ready") is True
    )
    issue_11_done = (
        len(rehearsal_cases) >= 3
        and hardware_verified_cases >= len(rehearsal_cases)
        and decks_ready >= decks_total
    )
    all_milestones_done = issue_1_done and issue_7_done and issue_9_done and issue_11_done
    criteria_passed = int(baseline.get("issue_7_criteria_passed") or (4 if issue_7_done else 0))
    criteria_total = int(baseline.get("issue_7_criteria_total") or 4)
    primary_short_sha = str(baseline.get("primary_commit_sha") or "unknown")[:7]
    ext_dirty = int(baseline.get("external_dirty_count", baseline.get("external_dirty") or 0))
    ext_missing = int(baseline.get("external_missing") or 0)

    # ------------------------------------------------------------------
    # 1. WHAT (当前进展)
    # ------------------------------------------------------------------
    baseline_what_bullet = (
        f"代码基线状态（Issue #7 已完成）：PASS — {criteria_passed}/{criteria_total} 验收标准通过"
        f"（主仓 {primary_short_sha} + 外部组件远端不可变基线已固定，文档审计与代码放行严格隔离）。"
        if issue_7_done
        else f"代码基线状态：{baseline['status']} — {baseline['summary']}"
    )
    what_bullets = [
        (
            f"角色与文稿资产：已装载 {len(roles)} 个核心写作角色、"
            f"{len(manuscripts)} 份讲稿/审计产物，工作台已保存 {len(projects)} 个写作项目。"
        ),
        (
            f"六阶段审校闸门：共放行 {approved_gates_total}/{total_gates_possible} 个阶段节点"
            f"（完全放行项目 {approved_projects_count} 个，退回修改 {revision_projects_count} 个）。"
            if projects
            else "六阶段审校闸门：已就绪（当前尚未生成项目小样，可在写作工作室一键创建）。"
        ),
        (
            f"时间预算核验：{budget['status']}（{budget['computed_minutes']}/{budget['target_minutes']} 分钟，"
            f"共 {len(budget.get('sections') or [])} 段）。"
        ),
        (
            f"来源溯源台账（Issue #9 已完成）：{sources_verified}/{sources_total} 已核验，"
            f"双向引用 {dangling_refs_count} 断链、{path_leaks_count} 路径泄露"
            f"（{issue_9_criteria_passed}/{issue_9_criteria_total} 验收标准通过，结构错误 {sources_errors} 条）"
            + (f"（含人工叠加核验 {overlay_verified} 条）。" if overlay_verified > 0 else "。")
            if issue_9_done
            else (
                f"来源溯源台账：已核验 {sources_verified}/{sources_total} 条，"
                f"待复核 {sources_pending} 条，结构错误 {sources_errors} 条"
                + (
                    f"，双向引用异常（断链 {dangling_refs_count} / 缺回链 {missing_backrefs_count} / 路径泄露 {path_leaks_count}）"
                    if (dangling_refs_count or missing_backrefs_count or path_leaks_count)
                    else ""
                )
                + (f"（含人工叠加核验 {overlay_verified} 条）。" if overlay_verified > 0 else "。")
            )
        ),
        (
            f"离线应急与演练（Issue #11 已完成）：离线备用演示页 {decks_ready}/{decks_total} 已就绪，"
            f"已采集脱敏截图 {screenshots_count} 张，"
            + (
                f"已启用强制重验触发规则（{reval_triggers_count} 项触发条件），"
                if reval_mandatory
                else "重验触发规则待启用，"
            )
            + f"已登记真机演练日志 {len(rehearsal_logs)} 条，"
            f"真机+降级双核验 {hardware_verified_cases}/{len(rehearsal_cases)} 全部通过。"
            if issue_11_done
            else (
                f"离线应急与演练：离线备用演示页 {decks_ready}/{decks_total} 已就绪，"
                f"已采集脱敏截图 {screenshots_count} 张，"
                + (
                    f"已启用强制重验触发规则（{reval_triggers_count} 项触发条件），"
                    if reval_mandatory
                    else "重验触发规则待启用，"
                )
                + f"已登记真机演练日志 {len(rehearsal_logs)} 条，"
                f"真机+降级双核验 {hardware_verified_cases}/{len(rehearsal_cases)} 个场景。"
            )
        ),
        baseline_what_bullet,
    ]
    what_summary = (
        f"工作台已具备 {len(roles)} 角色与 {len(manuscripts)} 份文稿底盘，"
        f"预算 {budget['status']}、来源已核 {sources_verified}/{sources_total}、"
        f"离线备用演示页 {decks_ready}/{decks_total} 就绪"
        + (f"（含 {screenshots_count} 张脱敏截图）。" if screenshots_count > 0 else "。")
    )

    # ------------------------------------------------------------------
    # 2. GUT (风险与手感判断)
    # ------------------------------------------------------------------
    gut_risks: list[str] = []
    if sources_errors > 0:
        gut_risks.append(f"来源清单存在 {sources_errors} 项结构错误，触发品控红线，须优先修复。")
    if sources_pending > 0:
        gut_risks.append(
            f"仍有 {sources_pending}/{sources_total} 条外部/史料/代码主张处于待复核状态，"
            "讲台引用时必须严守「能证明 / 不能证明」边界，不得口头外推。"
        )
    if not issue_9_done and (dangling_refs_count > 0 or missing_backrefs_count > 0 or path_leaks_count > 0):
        gut_risks.append(
            f"双向引用校验发现异常（断链 {dangling_refs_count}、缺回链 {missing_backrefs_count}、路径泄露 {path_leaks_count}），"
            "须修复并重跑 check_sources.py --strict。"
        )
    if issue_7_done:
        if ext_dirty > 0:
            gut_risks.append(
                f"本机工作站卫生提示（低优先级，非 P0 阻断）：同级外部检出目录仍有 {ext_dirty} 处未提交 WIP，"
                "不影响已固定的远端不可变审计基线，建议择机清理工作区。"
            )
    elif baseline.get("available"):
        if ext_dirty > 0 or ext_missing > 0:
            gut_risks.append(
                f"外部演示仓库基线尚未全清（dirty={ext_dirty}, missing={ext_missing}），"
                "现场实机代码版本存在漂移风险。"
            )
    else:
        gut_risks.append(
            "当前未接入 tools/audit_code_baseline.py 自动化基线脚本，仅能核对主仓库 HEAD 提交。"
        )

    if decks_ready < decks_total:
        gut_risks.append(
            f"离线备用演示页仅就绪 {decks_ready}/{decks_total} 份，会场断网或权限异常时应急切换仍缺兜底页面。"
        )
    if rehearsal_cases and hardware_verified_cases < len(rehearsal_cases):
        evidence_prefix = (
            f"虽已留存 {screenshots_count} 张脱敏截图"
            + ("并启用版本/权限强制重验触发规则，" if reval_mandatory else "，")
            if screenshots_count > 0
            else ""
        )
        gut_risks.append(
            f"{evidence_prefix}三大现场演示中仍有 {len(rehearsal_cases) - hardware_verified_cases}/{len(rehearsal_cases)} 个"
            "尚未完成真机实录与断网切回闭环登记，切忌临场裸跑。"
        )
    if revision_projects_count > 0:
        gut_risks.append(
            f"有 {revision_projects_count} 个写作项目处于退回修改状态，需按批注返工后再放行。"
        )

    if not gut_risks:
        gut_summary = "整体交付手感稳健：核心红线全部绿灯，来源、基线与演练兜底均已闭环。"
        gut_risks.append("当前未发现高优先级阻断风险，建议开讲前 24 小时再做一次离线包冒烟复测。")
    else:
        gut_summary = (
            f"结构底盘扎实，但仍有 {len(gut_risks)} 处实证/现场风险点尚未彻底清零，"
            "当前适合内部彩排与局部打磨，尚未达到零风险上台状态。"
            if (sources_pending > 0 or hardware_verified_cases < len(rehearsal_cases) or decks_ready < decks_total)
            else f"存在 {len(gut_risks)} 项局部提醒事项，整体已接近正式上台交付标准。"
        )

    # ------------------------------------------------------------------
    # 3. SO WHAT (对全篇与交付的影响)
    # ------------------------------------------------------------------
    quality_grade = str(quality.get("grade") or "B")
    quality_score = float(quality.get("score") or 0.0)
    quality_blocked = bool(quality.get("blocked"))
    failed_blockers = list(quality.get("failed_blockers") or [])

    so_what_impacts = [
        (
            f"综合质量评级：{quality_grade}（{quality_score}/100 分）"
            + (
                f" — 存在 {len(failed_blockers)} 项硬红线阻断（{', '.join(failed_blockers)}），当前禁止直接对外交付。"
                if quality_blocked
                else " — 4 项不可补偿硬红线全部通过，可安全导出离线 Marp 演讲包用于彩排。"
            )
        ),
        (
            "全篇论证可信度："
            + (
                f"Issue #9 已闭环，来源台账 {sources_verified}/{sources_total} 核验且双向引用 {dangling_refs_count} 断链、{path_leaks_count} 路径泄露，全篇史料与案例引用具备完整溯源锚点。"
                if issue_9_done
                else f"未核验的 {sources_pending} 条主张会拉低「溯源完整性」得分，演讲现场需以限定语呈现。"
            )
        ),
        (
            "现场交付稳定性："
            + (
                f"3/3 离线备用演示页已就绪（{fallback['hub_url']}），即使会场完全断网仍可无缝保底讲完全程。"
                if decks_ready == decks_total
                else f"离线应急兜底尚未全齐（{decks_ready}/{decks_total}），断网演练环节存在节奏中断风险。"
            )
        ),
    ]
    so_what_summary = (
        f"当前质量评定 {quality_grade}（{quality_score}/100 分），"
        + (
            "受硬红线阻断影响暂不可发布，必须先清零阻断项。"
            if quality_blocked
            else (
                "无硬阻断，已具备正式讲演与离线兜底交付能力。"
                if (issue_9_done and decks_ready == decks_total and hardware_verified_cases >= len(rehearsal_cases))
                else (
                    "无硬阻断，主干成稿、预算与来源台账已全量闭环，可立即试讲；补齐剩余真机演练后即可达到零风险上台标准。"
                    if issue_9_done
                    else "无硬阻断，主干成稿与时长预算可立即试讲；补齐剩余待核来源与真机演练后即可达到零风险上台标准。"
                )
            )
        )
    )

    # ------------------------------------------------------------------
    # 4. NOW WHAT (下一步动作 Top 3)
    # ------------------------------------------------------------------
    actions: list[dict[str, str]] = []

    if quality_blocked:
        actions.append(
            {
                "priority": "P0",
                "issue": "#7/#9",
                "action": f"优先解除硬红线阻断项（{', '.join(failed_blockers)}），随后重新运行全量审计确认绿灯。",
                "owner": "写作产品经理 / 品控闸门",
            }
        )

    if not issue_9_done and (
        sources_pending > 0
        or sources_errors > 0
        or dangling_refs_count > 0
        or missing_backrefs_count > 0
        or path_leaks_count > 0
    ):
        actions.append(
            {
                "priority": "P0" if sources_errors > 0 else "P1",
                "issue": "#9",
                "action": f"核验剩余 {sources_pending} 条待复核来源并补齐书目/快照锚点（目标 {sources_total}/{sources_total} 零错误）。",
                "owner": "周老师 / 来源溯源审计",
            }
        )

    if baseline.get("available") and not issue_7_done and not baseline.get("all_clean"):
        actions.append(
            {
                "priority": "P0",
                "issue": "#7",
                "action": (
                    f"清理或固定外部演示仓库脏工作区（dirty={baseline.get('external_dirty', 0)}, "
                    f"missing={baseline.get('external_missing', 0)}），重新运行基线审计锁定可复现 commit。"
                ),
                "owner": "工程基线审计",
            }
        )

    if decks_ready < decks_total:
        actions.append(
            {
                "priority": "P1",
                "issue": "#11",
                "action": f"补齐全部 {decks_total} 份离线备用演示 HTML 页与 manifest.json，并在演练页点击冒烟打开验证。",
                "owner": "现场演练与降级保障",
            }
        )
    elif rehearsal_cases and hardware_verified_cases < len(rehearsal_cases):
        reval_hint = (
            "（若源码 SHA / 系统 / WPS / 权限变更须按强制重验规则重新核验）"
            if reval_mandatory
            else ""
        )
        actions.append(
            {
                "priority": "P1",
                "issue": "#11",
                "action": (
                    f"基于当前已留存的 {screenshots_count} 张脱敏截图，"
                    f"在讲台目标设备完成剩余 {len(rehearsal_cases) - hardware_verified_cases} 个演示场景的真机演练，"
                    f"并在「现场演练与降级」登记 PASS + 离线切换验证日志{reval_hint}。"
                ),
                "owner": "周老师 / 现场演练",
            }
        )

    if not projects or approved_projects_count == 0:
        actions.append(
            {
                "priority": "P2",
                "issue": "#1",
                "action": "在「写作与小样工作室」逐段完成六阶段审校闸门放行（6/6），导出最新 Marp 提词交付包。",
                "owner": "周老师 / 写作产品经理",
            }
        )

    # Ensure strictly prioritized Top 3 actionable items
    if all_milestones_done and not quality_blocked:
        max_validity_days = (
            int(reval_policy.get("max_validity_days") or 30)
            if isinstance(reval_policy, dict)
            else 30
        )
        fallback_actions = [
            {
                "priority": "P2",
                "issue": "maintenance",
                "action": (
                    f"全部里程碑（#1/#7/#9/#11）已闭环：按 {max_validity_days} 天有效期周期与开讲前 24 小时节奏，"
                    "运行 verify_rehearsal_bundle.py --check-drift 与 run_rehearsal_drill.py 执行会前复演巡检。"
                ),
                "owner": "周老师 / 演练保障",
            },
            {
                "priority": "P2",
                "issue": "maintenance",
                "action": "开讲前 24 小时打开离线应急总控台 (/fallback/index.html) 与流程纸卡，抽检主/备双机离线交付包。",
                "owner": "写作产品经理",
            },
            {
                "priority": "P2",
                "issue": "maintenance",
                "action": "持续维护来源台账与外部仓库基线，若源码 SHA、系统/WPS 版本或权限变更，立即触发强制重验。",
                "owner": "工程基线与溯源审计",
            },
        ]
    else:
        fallback_actions = [
            {
                "priority": "P2",
                "issue": "#1",
                "action": "使用「先内后外」内部语料检索复核关键案例原话，确认未混入未经核实的网文表述。",
                "owner": "本体知识库整理师",
            },
            {
                "priority": "P2",
                "issue": "#11",
                "action": "开讲前 24 小时打开离线应急总控台 (/fallback/index.html) 完成 3 场景断网演练冒烟。",
                "owner": "周老师 / 演练保障",
            },
            {
                "priority": "P2",
                "issue": "#7",
                "action": "导出离线单文件 Marp 演讲与提词包并同步至演讲主/备双机。",
                "owner": "写作产品经理",
            },
        ]
    for item in fallback_actions:
        if len(actions) >= 3:
            break
        actions.append(item)
    top_actions = actions[:3]

    return {
        "version": __version__,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "framework": "What / Gut / So What / Now What",
        "metrics": {
            "roles_count": len(roles),
            "manuscripts_count": len(manuscripts),
            "projects_count": len(projects),
            "approved_gates_total": approved_gates_total,
            "total_gates_possible": total_gates_possible,
            "approved_projects_count": approved_projects_count,
            "revision_projects_count": revision_projects_count,
            "budget_status": budget["status"],
            "budget_computed_minutes": budget["computed_minutes"],
            "budget_target_minutes": budget["target_minutes"],
            "sources_verified": sources_verified,
            "sources_total": sources_total,
            "sources_pending": sources_pending,
            "sources_errors": sources_errors,
            "overlay_verified_count": overlay_verified,
            "issue_9_ready": issue_9_done,
            "issue_9_criteria_passed": issue_9_criteria_passed,
            "issue_9_criteria_total": issue_9_criteria_total,
            "sources_dangling_refs": dangling_refs_count,
            "sources_path_leaks": path_leaks_count,
            "offline_fallback_ready": decks_ready,
            "offline_fallback_total": decks_total,
            "rehearsal_screenshots_count": screenshots_count,
            "revalidation_policy_mandatory": reval_mandatory,
            "revalidation_triggers_count": reval_triggers_count,
            "rehearsal_logs_count": len(rehearsal_logs),
            "hardware_verified_cases": hardware_verified_cases,
            "rehearsal_cases_total": len(rehearsal_cases),
            "issue_11_ready": issue_11_done,
            "code_baseline_status": baseline["status"],
            "code_baseline_overall_status": baseline.get("overall_status", baseline["status"]),
            "code_baseline_available": baseline["available"],
            "issue_7_ready": bool(baseline.get("issue_7_ready", False)),
            "issue_7_criteria_passed": criteria_passed,
            "issue_7_criteria_total": criteria_total,
            "quality_score": quality_score,
            "quality_grade": quality_grade,
            "quality_blocked": quality_blocked,
        },
        "what": {
            "title": "What · 当前进展",
            "summary": what_summary,
            "bullets": what_bullets,
        },
        "gut": {
            "title": "Gut · 风险与手感判断",
            "summary": gut_summary,
            "risks": gut_risks,
        },
        "so_what": {
            "title": "So What · 对全篇与交付的影响",
            "summary": so_what_summary,
            "impacts": so_what_impacts,
        },
        "now_what": {
            "title": "Now What · 下一步动作 (Top 3)",
            "actions": top_actions,
        },
    }


def format_pm_report(report: dict[str, Any]) -> str:
    """Format the Writing PM 4-part report into crisp terminal output."""
    lines = [
        f"Report Paper Studio v{report['version']} · 写作产品经理汇报 ({report['framework']})",
        f"Generated At: {report['generated_at']}",
        "=" * 76,
        f"[WHAT] {report['what']['title']}",
        f"  {report['what']['summary']}",
    ]
    for bullet in report["what"]["bullets"]:
        lines.append(f"  - {bullet}")

    lines.extend(
        [
            "",
            f"[GUT] {report['gut']['title']}",
            f"  {report['gut']['summary']}",
        ]
    )
    for risk in report["gut"]["risks"]:
        lines.append(f"  ! {risk}")

    lines.extend(
        [
            "",
            f"[SO WHAT] {report['so_what']['title']}",
            f"  {report['so_what']['summary']}",
        ]
    )
    for impact in report["so_what"]["impacts"]:
        lines.append(f"  * {impact}")

    lines.extend(
        [
            "",
            f"[NOW WHAT] {report['now_what']['title']}",
        ]
    )
    for idx, act in enumerate(report["now_what"]["actions"], start=1):
        lines.append(
            f"  {idx}. [{act['priority']} | {act['issue']}] {act['action']} ({act['owner']})"
        )
    lines.append("=" * 76)
    return "\n".join(lines)
