"""Deterministic 100-point quality rubric with non-compensable hard blockers.

Operationalizes `roles/talk-lecture-architect/checklists.md` alongside CrewAI-style
deterministic guardrails and STORM provenance checks using pure Python stdlib.
Core invariant: a high aggregate score NEVER masks a failed hard blocker.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper.audit_engine import audit_budget, audit_rehearsal, audit_sources
from report_paper.roles_registry import discover_manuscripts, discover_roles, load_roles_manifest

CANONICAL_ROLE_IDS: tuple[str, ...] = (
    "intent-auditor",
    "corpus-curator",
    "talk-lecture-architect",
    "story-evidence-curator",
    "text-master",
)

# Banned anxiety-selling or absolutist phrases prohibited by checklists.md
BANNED_TROPE_PHRASES: tuple[str, ...] = (
    "不学AI就会被淘汰",
    "不用AI就会被淘汰",
    "一键替代教师",
    "彻底取代老师",
    "百分百提分",
    "颠覆一切教育",
)

BOUNDARY_MARKERS: tuple[str, ...] = (
    "不能证明",
    "边界",
    "待核",
    "降级",
    "备用方案",
)


def _find_primary_manuscript_text(repo_root: Path) -> tuple[str, str]:
    """Load the primary lecture manuscript content for style/pacing checks."""
    preferred = [
        repo_root / "outputs" / "ai-history-lecture" / "讲座成稿.md",
        repo_root / "outputs" / "ai-history-lecture" / "讲座成稿_重庆赛课优化版.md",
    ]
    for path in preferred:
        if path.is_file():
            try:
                return path.relative_to(repo_root).as_posix(), path.read_text(encoding="utf-8")
            except OSError:
                continue

    for item in discover_manuscripts(repo_root):
        if item.get("category") == "manuscript":
            candidate = repo_root / item["path"]
            if candidate.is_file():
                try:
                    return item["path"], candidate.read_text(encoding="utf-8")
                except OSError:
                    continue
    return "", ""


def _compute_grade(score: float, blocked: bool) -> str:
    if blocked:
        return "BLOCKED"
    if score >= 90.0:
        return "A"
    if score >= 75.0:
        return "B"
    if score >= 60.0:
        return "C"
    return "D"


def evaluate_quality(
    repo_root: Path,
    *,
    budget: dict[str, Any] | None = None,
    sources: dict[str, Any] | None = None,
    rehearsal: dict[str, Any] | None = None,
    roles: list[dict[str, Any]] | None = None,
    manuscripts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run deterministic quality rubric + hard blocker checks on the workspace."""
    root = repo_root.resolve()
    budget_data = budget if budget is not None else audit_budget(root)
    sources_data = sources if sources is not None else audit_sources(root)
    rehearsal_data = rehearsal if rehearsal is not None else audit_rehearsal(root)
    roles_data = roles if roles is not None else discover_roles(root)
    manuscripts_data = manuscripts if manuscripts is not None else discover_manuscripts(root)
    manifest = load_roles_manifest(root)

    role_ids = {r["id"] for r in roles_data}
    missing_roles = [rid for rid in CANONICAL_ROLE_IDS if rid not in role_ids]

    # ------------------------------------------------------------------
    # 1. Non-Compensable Hard Blockers
    # ------------------------------------------------------------------
    sections = budget_data.get("sections") or []
    target_min = float(budget_data.get("target_minutes") or 0)
    computed_min = float(budget_data.get("computed_minutes") or 0)
    budget_exact = (
        budget_data.get("status") == "PASS"
        and len(sections) > 0
        and abs(computed_min - target_min) < 1e-6
    )

    sources_total = int(sources_data.get("total") or 0)
    sources_verified = int(sources_data.get("verified") or 0)
    sources_pending = int(sources_data.get("pending") or 0)
    sources_errors = int(sources_data.get("errors") or 0)
    sources_list = sources_data.get("sources") or []
    sources_zero_errors = sources_total > 0 and sources_errors == 0
    issue_9_ready = bool(sources_data.get("issue_9_ready", False))
    ref_checks = sources_data.get("reference_checks") or {}
    dangling_refs_count = len(ref_checks.get("dangling_refs") or [])
    path_leaks_count = len(ref_checks.get("path_leaks") or [])

    rehearsal_cases = rehearsal_data.get("cases") or []
    missing_fallbacks = [
        str(c.get("name") or c.get("id") or "unknown")
        for c in rehearsal_cases
        if not str(c.get("fallback_plan") or "").strip()
    ]
    demo_fallbacks_ok = len(rehearsal_cases) > 0 and len(missing_fallbacks) == 0

    five_roles_ok = len(missing_roles) == 0

    hard_blockers: list[dict[str, Any]] = [
        {
            "id": "exact_budget_sum",
            "name": "时间预算精确闭环",
            "severity": "blocker",
            "passed": budget_exact,
            "detail": (
                f"预算状态 {budget_data.get('status')}，合计 {computed_min}/{target_min} 分钟（{len(sections)} 段）"
                if budget_exact
                else f"未通过精确预算核验：状态 {budget_data.get('status')}，合计 {computed_min}/{target_min} 分钟（{len(sections)} 段）"
            ),
        },
        {
            "id": "zero_source_structural_errors",
            "name": "来源清单零结构错误",
            "severity": "blocker",
            "passed": sources_zero_errors,
            "detail": (
                f"sources.yaml 共 {sources_total} 条记录，结构错误 0（已核验 {sources_verified}，待核 {sources_pending}）"
                if sources_zero_errors
                else f"来源清单阻断：总计 {sources_total} 条，结构错误 {sources_errors} 条"
            ),
        },
        {
            "id": "non_empty_demo_fallback_plans",
            "name": "现场演示降级预案非空",
            "severity": "blocker",
            "passed": demo_fallbacks_ok,
            "detail": (
                f"全部 {len(rehearsal_cases)} 个现场演示案例均配置非空离线/纸面降级预案"
                if demo_fallbacks_ok
                else (
                    "未检测到任何现场演示案例与降级预案"
                    if not rehearsal_cases
                    else f"以下演示案例缺少降级预案：{', '.join(missing_fallbacks)}"
                )
            ),
        },
        {
            "id": "valid_five_role_coverage",
            "name": "五角色技能规范完整覆盖",
            "severity": "blocker",
            "passed": five_roles_ok,
            "detail": (
                f"已完整装载全部 5 个核心角色（共发现 {len(roles_data)} 个角色）"
                if five_roles_ok
                else f"缺少核心角色：{', '.join(missing_roles)}"
            ),
        },
    ]

    failed_blockers = [b["id"] for b in hard_blockers if not b["passed"]]
    blocked = len(failed_blockers) > 0

    # ------------------------------------------------------------------
    # 2. 100-Point Deterministic Rubric (5 Dimensions)
    # ------------------------------------------------------------------
    # Dimension A: Provenance Integrity (25 pts)
    dim_a = 0.0
    dim_a_notes: list[str] = []
    if sources_zero_errors:
        dim_a += 10.0
        dim_a_notes.append("结构校验 0 错误 (+10)")
    else:
        dim_a_notes.append(f"结构错误 {sources_errors} 或清单为空 (+0)")

    boundary_complete = sum(
        1
        for s in sources_list
        if str(s.get("can_prove") or "").strip() and str(s.get("cannot_prove") or "").strip()
    )
    if sources_total > 0:
        boundary_pts = round(5.0 * (boundary_complete / sources_total), 2)
        verified_pts = round(5.0 * (sources_verified / sources_total), 2)
        dim_a += boundary_pts + verified_pts
        dim_a_notes.append(f"证明边界完整 {boundary_complete}/{sources_total} (+{boundary_pts})")
        dim_a_notes.append(f"已核验比例 {sources_verified}/{sources_total} (+{verified_pts})")

    has_audit_doc = any(m.get("category") == "audit" for m in manuscripts_data)
    if has_audit_doc:
        dim_a += 5.0
        dim_a_notes.append("存在独立来源/公理审计文档 (+5)")
    else:
        dim_a_notes.append("缺少独立审计文档 (+0)")

    if (
        sources_zero_errors
        and sources_total > 0
        and sources_verified == sources_total
        and issue_9_ready is True
    ):
        if dim_a < 25.0:
            bonus = round(25.0 - dim_a, 2)
            dim_a = 25.0
            dim_a_notes.append(f"Issue #9 双向引用严格校验 4/4 闭环通过 (+{bonus})")
        else:
            dim_a_notes.append("Issue #9 双向引用严格校验 4/4 闭环通过（满分达标）")
    dim_a = round(min(25.0, dim_a), 2)

    # Dimension B: Budget & Pacing Compliance (20 pts)
    dim_b = 0.0
    dim_b_notes: list[str] = []
    if budget_exact:
        dim_b += 12.0
        dim_b_notes.append("总时长与分段精确闭环 (+12)")
    elif budget_data.get("status") == "WARN" and sections:
        dim_b += 6.0
        dim_b_notes.append("预算存在轻微偏差 (+6)")
    else:
        dim_b_notes.append("预算未通过 (+0)")

    if len(sections) >= 4 and not any(
        tok in w for w in (budget_data.get("warnings") or []) for tok in ("重叠", "空档", "无效")
    ):
        dim_b += 4.0
        dim_b_notes.append(f"分段连续性良好，共 {len(sections)} 段 (+4)")
    elif sections:
        dim_b += 2.0
        dim_b_notes.append(f"共 {len(sections)} 段 (+2)")

    total_spoken_chars = sum(int(s.get("word_count") or 0) for s in sections)
    est_reading_min = round(total_spoken_chars / 220.0, 2) if total_spoken_chars > 0 else 0.0
    if target_min > 0 and 0 < est_reading_min <= target_min:
        dim_b += 4.0
        dim_b_notes.append(f"估算口播 {est_reading_min} 分钟 ≤ {target_min} 分钟，留足互动空间 (+4)")
    elif sections:
        dim_b += 1.0
        dim_b_notes.append(f"估算口播 {est_reading_min} 分钟，需核对节奏余量 (+1)")
    dim_b = round(min(20.0, dim_b), 2)

    # Dimension C: Audience & Live Rehearsal Loop (20 pts)
    dim_c = 0.0
    dim_c_notes: list[str] = []
    if rehearsal_cases:
        structured_cases = sum(
            1
            for c in rehearsal_cases
            if (c.get("prerequisites") or []) and (c.get("steps") or [])
        )
        struct_pts = round(8.0 * (structured_cases / len(rehearsal_cases)), 2)
        dim_c += struct_pts
        dim_c_notes.append(f"前置条件与步骤结构化 {structured_cases}/{len(rehearsal_cases)} (+{struct_pts})")

        fallback_ok_count = len(rehearsal_cases) - len(missing_fallbacks)
        fb_pts = round(6.0 * (fallback_ok_count / len(rehearsal_cases)), 2)
        dim_c += fb_pts
        dim_c_notes.append(f"离线降级预案覆盖 {fallback_ok_count}/{len(rehearsal_cases)} (+{fb_pts})")

        verified_cases = sum(1 for c in rehearsal_cases if c.get("status") == "verified")
        ver_pts = round(6.0 * (verified_cases / len(rehearsal_cases)), 2)
        dim_c += ver_pts
        dim_c_notes.append(f"真机演练实测核验 {verified_cases}/{len(rehearsal_cases)} (+{ver_pts})")

        screenshots_count = int(rehearsal_data.get("screenshots_count") or 0)
        if screenshots_count >= 3:
            dim_c += 2.0
            dim_c_notes.append(f"脱敏实测与离线备用截图证据齐全（{screenshots_count} 张） (+2)")

        reval_policy = rehearsal_data.get("revalidation_policy")
        if isinstance(reval_policy, dict) and reval_policy.get("mandatory") is True:
            dim_c += 1.5
            dim_c_notes.append("已启用版本/权限变更强制重验触发规则 (+1.5)")
    else:
        dim_c_notes.append("尚无结构化现场演练案例 (+0)")
    dim_c = round(min(20.0, dim_c), 2)

    # Dimension D: Five-Role & Pipeline Governance (20 pts)
    dim_d = 0.0
    dim_d_notes: list[str] = []
    covered_canonical = len(CANONICAL_ROLE_IDS) - len(missing_roles)
    role_pts = round(10.0 * (covered_canonical / len(CANONICAL_ROLE_IDS)), 2)
    dim_d += role_pts
    dim_d_notes.append(f"核心五角色覆盖 {covered_canonical}/5 (+{role_pts})")

    manifest_valid = bool(
        manifest
        and isinstance(manifest.get("stages"), list)
        and len(manifest["stages"]) >= 5
    )
    if manifest_valid:
        dim_d += 5.0
        dim_d_notes.append("声明式 roles/manifest.json 流水线契约已装载 (+5)")
    else:
        dim_d_notes.append("缺少 roles/manifest.json 声明式契约 (+0)")

    roles_with_assets = sum(
        1
        for r in roles_data
        if r["id"] in CANONICAL_ROLE_IDS
        and (r.get("templates") or r.get("checklists") or r.get("examples"))
    )
    asset_pts = round(5.0 * (roles_with_assets / len(CANONICAL_ROLE_IDS)), 2)
    dim_d += asset_pts
    dim_d_notes.append(f"角色模板/清单/样例资产完备 {roles_with_assets}/5 (+{asset_pts})")
    dim_d = round(min(20.0, dim_d), 2)

    # Dimension E: Style, Tone & Boundary Compliance (15 pts)
    dim_e = 0.0
    dim_e_notes: list[str] = []
    primary_rel, primary_text = _find_primary_manuscript_text(root)
    banned_hits = [phrase for phrase in BANNED_TROPE_PHRASES if phrase in primary_text]
    if primary_text and not banned_hits:
        dim_e += 6.0
        dim_e_notes.append("主讲稿零焦虑贩卖/绝对化禁语命中 (+6)")
    elif not primary_text:
        dim_e += 3.0
        dim_e_notes.append("未找到主讲稿正文，跳过语体黑名单检查 (+3)")
    else:
        dim_e_notes.append(f"命中禁用措辞：{', '.join(banned_hits)} (+0)")

    combined_boundary_text = primary_text + "\n" + str(rehearsal_data.get("raw_markdown") or "")
    for src in sources_list:
        combined_boundary_text += "\n" + str(src.get("cannot_prove") or "")
    marker_hits = sum(1 for tok in BOUNDARY_MARKERS if tok in combined_boundary_text)
    marker_pts = round(5.0 * min(1.0, marker_hits / 3.0), 2)
    dim_e += marker_pts
    dim_e_notes.append(f"证据与降级边界显式标记 {marker_hits}/{len(BOUNDARY_MARKERS)} (+{marker_pts})")

    isolation_declared = bool(
        manifest
        and isinstance(manifest.get("governance"), dict)
        and manifest["governance"].get("downstream_isolation", {}).get("auto_transition_allowed") is False
    )
    if isolation_declared:
        dim_e += 4.0
        dim_e_notes.append("已声明下游论文/课题模块显式授权隔离边界 (+4)")
    elif covered_canonical >= 3:
        dim_e += 2.0
        dim_e_notes.append("已在角色 SKILL.md 中声明基本边界 (+2)")
    dim_e = round(min(15.0, dim_e), 2)

    dimensions: list[dict[str, Any]] = [
        {
            "id": "provenance_integrity",
            "name": "溯源完整性与证明边界",
            "score": dim_a,
            "max_score": 25,
            "notes": dim_a_notes,
        },
        {
            "id": "budget_and_pacing",
            "name": "时间预算与口播节奏",
            "score": dim_b,
            "max_score": 20,
            "notes": dim_b_notes,
        },
        {
            "id": "audience_and_rehearsal_loop",
            "name": "受众互动与真机演练闭环",
            "score": dim_c,
            "max_score": 20,
            "notes": dim_c_notes,
        },
        {
            "id": "role_and_pipeline_governance",
            "name": "五角色契约与流水线治理",
            "score": dim_d,
            "max_score": 20,
            "notes": dim_d_notes,
        },
        {
            "id": "style_and_boundary_compliance",
            "name": "语体克制与下游隔离边界",
            "score": dim_e,
            "max_score": 15,
            "notes": dim_e_notes,
        },
    ]

    total_score = round(sum(d["score"] for d in dimensions), 1)
    grade = _compute_grade(total_score, blocked)

    recommendations: list[str] = []
    if failed_blockers:
        recommendations.append(
            f"存在 {len(failed_blockers)} 项硬红线阻断（{', '.join(failed_blockers)}），须先修复方可放行。"
        )
    if sources_pending > 0:
        recommendations.append(
            f"Issue #9：仍有 {sources_pending}/{sources_total} 条来源处于待核状态，需补齐公开书目/页码或干净代码版本。"
        )
    elif sources_total > 0 and sources_errors == 0 and not issue_9_ready and (dangling_refs_count > 0 or path_leaks_count > 0):
        recommendations.append(
            f"Issue #9：存在双向引用异常（断链 {dangling_refs_count}、路径泄露 {path_leaks_count}），需修复后重跑 check_sources.py --strict。"
        )
    verified_cases = sum(1 for c in rehearsal_cases if c.get("status") == "verified")
    if rehearsal_cases and verified_cases < len(rehearsal_cases):
        recommendations.append(
            f"Issue #11：{len(rehearsal_cases) - verified_cases}/{len(rehearsal_cases)} 个现场演示案例尚未完成真机实测与离线降级录屏回填。"
        )
    if not manifest_valid:
        recommendations.append("补充 roles/manifest.json 以固化 5 角色输入/输出契约与人工裁定闸门。")
    if not recommendations:
        recommendations.append("所有硬红线与核心维度均达标，可直接导出离线 Marp 演讲交付包。")

    summary_text = (
        f"等级 {grade}（{total_score}/100 分）｜硬红线 "
        f"{len(hard_blockers) - len(failed_blockers)}/{len(hard_blockers)} 通过"
        + ("（存在阻断项）" if blocked else "（无硬阻断）")
    )

    return {
        "rubric_version": "1.0",
        "evaluated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "primary_manuscript": primary_rel,
        "score": total_score,
        "max_score": 100,
        "grade": grade,
        "blocked": blocked,
        "failed_blockers": failed_blockers,
        "hard_blockers": hard_blockers,
        "dimensions": dimensions,
        "manifest_loaded": manifest_valid,
        "summary": summary_text,
        "recommendations": recommendations,
    }
