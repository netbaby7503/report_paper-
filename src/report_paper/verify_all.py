"""Unified v1.0.0 platform readiness aggregator (`verify-all` CLI & `/api/verify-all`).

Strictly top-down DAG imports (zero circular dependencies).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import audit_budget, audit_code_baseline, audit_sources
from report_paper.doctor import run_doctor
from report_paper.quality_scorer import CANONICAL_ROLE_IDS, evaluate_quality
from report_paper.rehearsal_service import audit_rehearsal
from report_paper.roles_registry import discover_roles
from report_paper.story_bank import list_stories


def run_verify_all(repo_root: Path, port: int = 8765) -> dict[str, Any]:
    """Aggregate live checks across doctor, roles, audits, rehearsal, quality, and story bank."""
    root = repo_root.resolve()

    doctor_report = run_doctor(root, port=port)
    roles = discover_roles(root)
    budget = audit_budget(root)
    sources = audit_sources(root)
    baseline = audit_code_baseline(root)
    rehearsal = audit_rehearsal(root)
    quality = evaluate_quality(
        root,
        budget=budget,
        sources=sources,
        rehearsal=rehearsal,
        roles=roles,
    )
    stories = list_stories(root)

    gates: list[dict[str, str]] = []

    # 1. Doctor self-check
    doc_summary = doctor_report.get("summary") or {}
    doc_status = str(doctor_report.get("status") or "FAIL")
    gates.append(
        {
            "id": "doctor",
            "name": "工作台环境自检 (Doctor)",
            "status": doc_status if doc_status in {"PASS", "WARN", "FAIL"} else "FAIL",
            "detail": (
                f"自检 {doc_summary.get('passed', 0)}/{doc_summary.get('total', 0)} 通过"
                f"（WARN={doc_summary.get('warned', 0)}，FAIL={doc_summary.get('failed', 0)}）"
            ),
        }
    )

    # 2. 5 Specialist Roles
    role_ids = {str(r.get("id") or "") for r in roles if isinstance(r, dict)}
    missing_roles = [rid for rid in CANONICAL_ROLE_IDS if rid not in role_ids]
    gates.append(
        {
            "id": "roles",
            "name": "五角色体系完备性",
            "status": "PASS" if not missing_roles else "FAIL",
            "detail": (
                f"全部 {len(CANONICAL_ROLE_IDS)} 个核心专职角色就绪（共发现 {len(roles)} 个角色）"
                if not missing_roles
                else f"缺少核心角色：{', '.join(missing_roles)}"
            ),
        }
    )

    # 3. Budget audit
    budget_status = str(budget.get("status") or "WARN")
    gates.append(
        {
            "id": "budget",
            "name": "主讲稿时长预算审计",
            "status": budget_status if budget_status in {"PASS", "WARN", "FAIL"} else "WARN",
            "detail": (
                f"{budget.get('computed_minutes', 0)}/{budget.get('target_minutes', 150)} 分钟"
                f"（{len(budget.get('sections') or [])} 段，状态 {budget_status}）"
            ),
        }
    )

    # 4. Sources verification
    src_total = int(sources.get("total") or 0)
    src_verified = int(sources.get("verified") or 0)
    src_pending = int(sources.get("pending") or 0)
    src_errors = int(sources.get("errors") or 0)
    if src_errors > 0 or src_total == 0:
        src_status = "FAIL"
    elif src_pending == 0 or bool(sources.get("issue_9_ready")):
        src_status = "PASS"
    else:
        src_status = "WARN"
    gates.append(
        {
            "id": "sources",
            "name": "来源账本与核验完备度",
            "status": src_status,
            "detail": f"共 {src_total} 条来源（已核 {src_verified}，待核 {src_pending}，错误 {src_errors}）",
        }
    )

    # 5. Code baseline
    base_status_raw = str(baseline.get("status") or "WARN")
    if base_status_raw in {"PASS", "WARN", "FAIL"}:
        base_status = base_status_raw
    elif baseline.get("issue_7_ready"):
        base_status = "PASS"
    else:
        base_status = "WARN"
    gates.append(
        {
            "id": "code_baseline",
            "name": "代码基线与仓库门禁",
            "status": base_status,
            "detail": str(baseline.get("summary") or f"代码基线状态 {base_status}"),
        }
    )

    # 6. Rehearsal & offline fallback readiness
    reh_cases = rehearsal.get("cases") or []
    drift_status = str(rehearsal.get("drift_status") or "UNKNOWN")
    fallback_info = rehearsal.get("offline_fallback") or {}
    decks_ready = int(fallback_info.get("decks_ready") or 0)
    decks_total = int(fallback_info.get("decks_total") or 3)
    if not reh_cases:
        reh_status = "FAIL"
    elif drift_status == "REVALIDATION_REQUIRED":
        reh_status = "WARN"
    elif fallback_info.get("manifest_valid") and decks_ready == decks_total:
        reh_status = "PASS"
    else:
        reh_status = "WARN"
    gates.append(
        {
            "id": "rehearsal",
            "name": "现场演练与离线兜底就绪度",
            "status": reh_status,
            "detail": (
                f"{len(reh_cases)} 个演练案例，离线备用演示页 {decks_ready}/{decks_total}，"
                f"漂移检测 {drift_status}"
            ),
        }
    )

    # 7. Quality rubric & hard blockers
    q_blocked = bool(quality.get("blocked"))
    q_score = quality.get("score", 0)
    q_max = quality.get("max_score", 100)
    q_grade = str(quality.get("grade") or "C")
    if q_blocked:
        q_status = "FAIL"
    elif q_grade in {"A", "B"}:
        q_status = "PASS"
    else:
        q_status = "WARN"
    gates.append(
        {
            "id": "quality",
            "name": "质量 Rubric 与硬阻断门禁",
            "status": q_status,
            "detail": (
                f"质量分 {q_score}/{q_max}（等级 {q_grade}，"
                f"硬阻断 {len(quality.get('failed_blockers') or [])} 项）"
            ),
        }
    )

    # 8. Role-4 Story Bank readiness
    stories_total = int(stories.get("total") or 0)
    stories_builtin = int(stories.get("builtin_count") or 0)
    stories_custom = int(stories.get("custom_count") or 0)
    gates.append(
        {
            "id": "story_bank",
            "name": "故事素材库 (Role 4)",
            "status": "PASS" if stories_builtin >= 1 else "WARN",
            "detail": f"共 {stories_total} 张故事卡（内置 {stories_builtin} 张，自定义 {stories_custom} 张）",
        }
    )

    gates_passed = sum(1 for g in gates if g["status"] == "PASS")
    gates_warned = sum(1 for g in gates if g["status"] == "WARN")
    gates_failed = sum(1 for g in gates if g["status"] == "FAIL")

    if gates_failed > 0:
        overall = "FAIL"
    elif gates_warned > 0:
        overall = "WARN"
    else:
        overall = "PASS"

    return {
        "version": __version__,
        "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repo_root": str(root),
        "overall": overall,
        "gates_passed": gates_passed,
        "gates_total": len(gates),
        "gates": gates,
        "summary": {
            "passed": gates_passed,
            "warned": gates_warned,
            "failed": gates_failed,
            "doctor_status": doc_status,
            "roles_count": len(roles),
            "budget_status": budget_status,
            "computed_minutes": budget.get("computed_minutes", 0),
            "target_minutes": budget.get("target_minutes", 150),
            "sources_total": src_total,
            "sources_verified": src_verified,
            "sources_pending": src_pending,
            "sources_errors": src_errors,
            "baseline_status": base_status,
            "rehearsal_cases": len(reh_cases),
            "rehearsal_drift": drift_status,
            "quality_score": q_score,
            "quality_grade": q_grade,
            "quality_blocked": q_blocked,
            "stories_total": stories_total,
            "stories_builtin": stories_builtin,
            "stories_custom": stories_custom,
        },
    }


def format_verify_all_report(report: dict[str, Any]) -> str:
    """Format `run_verify_all()` output into a crisp terminal summary."""
    lines = [
        f"Report Paper Studio v{report['version']} Verify-All · {report['overall']}",
        f"Repo Root: {report['repo_root']}",
        "=" * 72,
    ]
    for gate in report["gates"]:
        tag = f"[{gate['status']}]"
        lines.append(f"{tag:<7} {gate['name']} — {gate['detail']}")
    summary = report["summary"]
    lines.append("=" * 72)
    lines.append(
        f"Gates: {report['gates_passed']}/{report['gates_total']} PASS "
        f"(WARN={summary['warned']}, FAIL={summary['failed']}) -> Overall: {report['overall']}"
    )
    return "\n".join(lines)


__all__ = [
    "format_verify_all_report",
    "run_verify_all",
]
