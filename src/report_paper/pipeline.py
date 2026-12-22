"""Deterministic 6-stage Writing PM lecture generator and project store."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from report_paper import __version__
from report_paper.audit_engine import audit_budget_markdown
from report_paper.roles_registry import is_safe_identifier
from report_paper.storage import (
    RESERVED_PROJECT_FILENAMES,
    RESERVED_PROJECT_IDS,
    atomic_write_json,
    atomic_write_text,
    utc_now_iso,
)

EDITORIAL_STAGE_IDS: tuple[str, ...] = (
    "intent",
    "corpus",
    "blueprint",
    "evidence",
    "text",
    "audit",
)
ALLOWED_REVIEW_DECISIONS: frozenset[str] = frozenset(
    {"approved", "revision_requested"}
)


def _default_stage_reviews() -> dict[str, dict[str, Any]]:
    return {
        stage_id: {
            "stage_id": stage_id,
            "status": "pending",
            "reviewer": "",
            "comment": "",
            "updated_at": "",
        }
        for stage_id in EDITORIAL_STAGE_IDS
    }


def _compute_editorial_summary(stage_reviews: dict[str, dict[str, Any]]) -> tuple[int, str]:
    approved_count = sum(
        1
        for sid in EDITORIAL_STAGE_IDS
        if isinstance(stage_reviews.get(sid), dict)
        and stage_reviews[sid].get("status") == "approved"
    )
    has_revision = any(
        isinstance(stage_reviews.get(sid), dict)
        and stage_reviews[sid].get("status") == "revision_requested"
        for sid in EDITORIAL_STAGE_IDS
    )
    if approved_count == len(EDITORIAL_STAGE_IDS):
        editorial_status = "APPROVED"
    elif has_revision:
        editorial_status = "REVISION_REQUESTED"
    else:
        editorial_status = "IN_REVIEW"
    return approved_count, editorial_status


def _ensure_editorial_review_state(project: dict[str, Any]) -> dict[str, Any]:
    """Ensure stage_reviews, review_history, approved_stages_count, and editorial_status exist."""
    raw_reviews = project.get("stage_reviews")
    normalized: dict[str, dict[str, Any]] = _default_stage_reviews()
    if isinstance(raw_reviews, dict):
        for sid in EDITORIAL_STAGE_IDS:
            existing = raw_reviews.get(sid)
            if isinstance(existing, dict):
                st = str(existing.get("status") or "pending").strip()
                if st not in {"pending", "approved", "revision_requested"}:
                    st = "pending"
                normalized[sid] = {
                    "stage_id": sid,
                    "status": st,
                    "reviewer": str(existing.get("reviewer") or ""),
                    "comment": str(existing.get("comment") or ""),
                    "updated_at": str(existing.get("updated_at") or ""),
                }
    project["stage_reviews"] = normalized

    history = project.get("review_history")
    if not isinstance(history, list):
        project["review_history"] = []

    approved_count, editorial_status = _compute_editorial_summary(normalized)
    project["approved_stages_count"] = approved_count
    project["editorial_status"] = editorial_status
    return project


def _sanitize_slug(title: str, salt: str) -> str:
    """Create a safe, collision-resistant ASCII slug with zero path traversal risk."""
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", title).strip("-").lower()
    ascii_part = re.sub(r"-{2,}", "-", ascii_part)[:32].strip("-")
    if not ascii_part:
        ascii_part = "lecture"
    digest = hashlib.sha1(f"{title}:{salt}".encode("utf-8")).hexdigest()[:8]
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    slug = f"{ascii_part}-{timestamp}-{digest}"
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", slug):
        slug = f"lecture-{timestamp}-{digest}"
    return slug


def _normalize_cases(raw_cases: Any) -> list[str]:
    if isinstance(raw_cases, str):
        items = [part.strip() for part in re.split(r"[,，;\n；]+", raw_cases) if part.strip()]
    elif isinstance(raw_cases, list):
        items = [str(item).strip() for item in raw_cases if str(item).strip()]
    else:
        items = []
    if not items:
        return [
            "真实教学痛点工作流拆解（待补本校案例）",
            "课堂人机协同演示与降级预案（待补实操脚本）",
        ]
    return items[:6]


def _allocate_minutes(duration_minutes: int, weights: list[float], fixed: dict[int, int] | None = None) -> list[int]:
    """Allocate integer minutes using Hamilton's largest-remainder method.

    Guarantees:
    - Every section receives at least 1 minute.
    - sum(result) == duration_minutes exactly.
    """
    n = len(weights)
    if n == 0:
        return []
    fixed = fixed or {}
    fixed_total = sum(fixed.values())
    remaining_indices = [i for i in range(n) if i not in fixed]
    remaining_budget = duration_minutes - fixed_total

    if remaining_budget < len(remaining_indices):
        # Fallback if duration is very short: ignore fixed allocations and distribute evenly.
        fixed = {}
        remaining_indices = list(range(n))
        remaining_budget = duration_minutes

    # Reserve 1 minute minimum per flexible section, then distribute surplus by weight.
    allocations: dict[int, int] = dict(fixed)
    surplus = remaining_budget - len(remaining_indices)
    weight_sum = sum(weights[i] for i in remaining_indices) or float(len(remaining_indices))

    raw_extras: list[tuple[int, int, float]] = []
    used_surplus = 0
    for i in remaining_indices:
        exact = surplus * (weights[i] / weight_sum)
        floor_val = int(exact)
        allocations[i] = 1 + floor_val
        used_surplus += floor_val
        raw_extras.append((i, floor_val, exact - floor_val))

    leftover = surplus - used_surplus
    for idx, _, _ in sorted(raw_extras, key=lambda item: (-item[2], item[0]))[:leftover]:
        allocations[idx] += 1

    return [allocations[i] for i in range(n)]


def _build_blueprint_sections(
    *,
    title: str,
    audience: str,
    duration_minutes: int,
    core_thesis: str,
    key_cases: list[str],
) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = [
        {
            "name": "开场锚定：从一线真实难题切入",
            "weight": 0.11,
            "claim": f"围绕《{title}》，先确立{audience}可立即识别的真实教学痛点，避免空泛趋势宣言。",
            "evidence_slot": "个人课堂观察原话 / 现场快问快答（需标注单一案例边界）",
            "audience_shift": "从被动听概念 → 聚焦自己本周课堂的具体卡点",
            "interaction_cue": "[互动 2分钟] 请听众举手或在卡片写下一个最耗时的备课/课堂动作",
        },
        {
            "name": "认知张力：工具热潮与学科本质的错位",
            "weight": 0.15,
            "claim": "单轮生成与技术炫技无法自动转化为学科深度思考，真正缺口在于认知磨合。",
            "evidence_slot": "通用大模型输出样本对照 + 学科核心素养判准",
            "audience_shift": "从‘找更好用的万能工具’ → 看清技术接入的判断门槛",
            "interaction_cue": "[停顿 3秒] 抛出对照样本，请听众找出最容易误导学生的一句话",
        },
        {
            "name": "核心立场：把专业判断放进流程设计",
            "weight": 0.18,
            "claim": core_thesis,
            "evidence_slot": "作者长期教研笔记与核心设计原则（标明价值立场而非群体统计）",
            "audience_shift": "从工具消费者 → 教学流程与确认闸门的设计者",
            "interaction_cue": "[锚点复述] 用一句话收束核心判准并留出记录时间",
        },
    ]

    include_break = duration_minutes >= 120
    fixed: dict[int, int] = {}
    if include_break:
        fixed[len(specs)] = 5
        specs.append(
            {
                "name": "中场休息与演示环境核对",
                "weight": 0.0,
                "claim": "保障后半场实机演示链路与降级录屏就绪，不占讲授密度。",
                "evidence_slot": "演示设备检查表（网络/权限/离线录屏）",
                "audience_shift": "短暂休整并准备进入实操观察状态",
                "interaction_cue": "[场务核对] 检查投屏、快捷键与离线兜底材料",
            }
        )

    case_weight_total = 0.38
    per_case_weight = case_weight_total / max(1, len(key_cases))
    for idx, case_name in enumerate(key_cases, start=1):
        specs.append(
            {
                "name": f"案例 {idx}：{case_name}",
                "weight": per_case_weight,
                "claim": f"通过「{case_name}」展示技术退后、学科判断上前的可复现操作路径。",
                "evidence_slot": f"版本化实机演示脚本 + 证明边界说明 + 离线降级预案（{case_name}）",
                "audience_shift": f"理解「{case_name}」的触发条件、适用边界与可迁移微动作",
                "interaction_cue": f"[现场演示] 先展示目标流程，再明确标注「{case_name}」的证明边界与断网切录屏点",
            }
        )

    specs.append(
        {
            "name": "现场迁移：把自己的难题变成一次小应用",
            "weight": 0.12,
            "claim": "只有当听众带走一张可执行的小应用处方卡，讲座才算真正落地。",
            "evidence_slot": "《教学微应用处方卡》双轨模板（带设备组 / 纸卡组）",
            "audience_shift": "从看懂别人的案例 → 写出自己下周可试的一小步",
            "interaction_cue": "[实操任务] 独立填写 5 分钟，同桌互评边界是否具体",
        }
    )
    specs.append(
        {
            "name": "问答与收束：回到育人原点",
            "weight": 0.06,
            "claim": "回应高频疑虑，再次回扣学科育人底线与后续教研复盘入口。",
            "evidence_slot": "现场开放问答 + 后续可复核资料清单",
            "audience_shift": "形成可持续迭代的教研行动承诺",
            "interaction_cue": "[收束停顿] 给出 1 句带得走的结尾锚点句",
        }
    )

    minutes_list = _allocate_minutes(
        duration_minutes,
        [spec["weight"] for spec in specs],
        fixed=fixed,
    )

    sections: list[dict[str, Any]] = []
    cursor = 0
    for idx, (spec, mins) in enumerate(zip(specs, minutes_list), start=1):
        start_m = cursor
        end_m = cursor + mins
        cursor = end_m
        sections.append(
            {
                "index": idx,
                "name": spec["name"],
                "start_minute": start_m,
                "end_minute": end_m,
                "minutes": mins,
                "share_pct": round((mins / duration_minutes) * 100.0, 2),
                "claim": spec["claim"],
                "evidence_slot": spec["evidence_slot"],
                "audience_shift": spec["audience_shift"],
                "interaction_cue": spec["interaction_cue"],
            }
        )
    return sections


def _render_blueprint_markdown(project: dict[str, Any]) -> str:
    """Render a clean, timed Markdown blueprint compatible with audit_budget."""
    inp = project["inputs"]
    intent = project["stages"]["intent_gate"]
    corpus = project["stages"]["corpus_plan"]
    sections = project["stages"]["blueprint"]["sections"]
    evidence_cards = project["stages"]["evidence_cards"]
    opening = project["stages"]["opening_draft"]

    lines: list[str] = [
        f"# {inp['title']}",
        "",
        f"- **项目标识**：`{project['slug']}`",
        f"- **目标受众**：{inp['audience']}",
        f"- **总时长预算**：{inp['duration_minutes']} 分钟",
        f"- **语体定位**：{inp['tone']}",
        f"- **核心立意**：{inp['core_thesis']}",
        f"- **意图闸门状态**：`{intent['gate_status']}`（候选放行，待主理人确认）",
        "",
        "## 一、 意图澄清与本体检索前置",
        "",
        f"- **【明确】**：{'；'.join(intent['known'])}",
        f"- **【推断】**：{'；'.join(intent['inferred'])}",
        f"- **【待确认】**：{'；'.join(intent['pending_confirmations'])}",
        f"- **内部知识库优先顺序**：{' → '.join(corpus['internal_sources'])}",
        "",
    ]

    for sec in sections:
        lines.extend(
            [
                f"## {sec['start_minute']}–{sec['end_minute']}分钟｜{sec['name']}",
                "",
                f"- **核心主张**：{sec['claim']}",
                f"- **证据与素材位**：{sec['evidence_slot']}",
                f"- **听众认知变化**：{sec['audience_shift']}",
                f"- **互动与节奏**：{sec['interaction_cue']}",
                "",
            ]
        )
        if sec["index"] == 1:
            lines.append("### 开场口语成稿（试讲版）")
            lines.append("")
            lines.append(opening["script"])
            lines.append("")

    lines.extend(
        [
            "## 二、 故事与实证素材卡（证明边界清单）",
            "",
        ]
    )
    for card in evidence_cards:
        lines.extend(
            [
                f"### {card['card_id']}｜{card['case_name']}",
                f"- **角色定位**：{card['role']} | **核验状态**：`{card['verification_status']}`",
                f"- **支撑主张**：{card['claim_supported']}",
                f"- **能证明**：{card['can_prove']}",
                f"- **不能证明（边界）**：{card['cannot_prove']}",
                f"- **降级预案**：{card['fallback_plan']}",
                "",
            ]
        )

    lines.extend(
        [
            "## 三、 讲前品控与真机演练提示（不朗读）",
            "",
            "- 本蓝图由 Report Paper Studio 6 阶段流水线自动生成，所有待核事实与实机演示案例均已显式标注边界，真机录屏与出处复核完成前不得标为已验收。",
        ]
    )
    return "\n".join(lines).strip() + "\n"


def generate_project(repo_root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """Run the 6-stage deterministic Writing PM generator and persist artifacts."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    title = str(payload.get("title") or "").strip()
    if not title:
        raise ValueError("Field 'title' is required and must be a non-empty string")
    if len(title) > 160:
        raise ValueError("Field 'title' must be 160 characters or fewer")

    raw_duration = payload.get("duration_minutes", 90)
    if isinstance(raw_duration, bool):
        raise ValueError("Field 'duration_minutes' must be an integer")
    try:
        duration_minutes = int(raw_duration)
    except (TypeError, ValueError) as exc:
        raise ValueError("Field 'duration_minutes' must be an integer") from exc
    if duration_minutes < 15 or duration_minutes > 480:
        raise ValueError("Field 'duration_minutes' must be between 15 and 480")

    audience = str(payload.get("audience") or "").strip() or "一线教师与教研团队"
    tone = str(payload.get("tone") or "").strip() or "沉稳务实、可朗读的教研口语体"
    core_thesis = (
        str(payload.get("core_thesis") or "").strip()
        or f"围绕「{title}」，以真实学科问题驱动应用落地，守住教师专业判断与学生深度思考。"
    )
    key_cases = _normalize_cases(payload.get("key_cases"))

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    slug = _sanitize_slug(title, now_iso)

    # Stage 1: Intent Clarification Gate
    intent_gate = {
        "role_id": "intent-auditor",
        "gate_status": "CANDIDATE_RELEASE",
        "known": [
            f"主题：{title}",
            f"受众：{audience}",
            f"时长：{duration_minutes} 分钟",
            f"语体：{tone}",
            f"核心立意：{core_thesis}",
        ],
        "inferred": [
            "默认采用「先确立课堂真实痛点，再展示案例，最后落地迁移任务」的讲座推进结构",
            "现场听众可能同时包含带设备与无设备两类群体，需预留双轨互动卡片",
        ],
        "pending_confirmations": [
            "主理人需最终确认核心立意措辞与现场实机演示范围",
            "需明确是否公开点名具体学校/学生个案（默认脱敏处理）",
        ],
    }

    # Stage 2: Internal-First Corpus Plan
    corpus_plan = {
        "role_id": "corpus-curator",
        "strategy": "internal_first_then_gap_driven_external",
        "internal_sources": ["Tana 个人笔记", "Obsidian 教研库", "Readwise/Reader 摘录", "Working Memory"],
        "retrieval_questions": [
            f"关于「{title}」，主理人过往真实课堂中遇到过哪些最具体的摩擦与反例？",
            f"针对「{audience}」，已有笔记中哪些表述最能打破泛泛而谈的培训套话？",
            f"围绕案例（{'、'.join(key_cases)}），哪些原始证据或代码版本已有明确锚点？",
        ],
        "external_search_boundary": "仅在内部语料存在事实/史料/版本缺口时触发外部权威核查，绝不以网文替换作者原话。",
    }

    # Stage 3: Time-Budgeted Module Blueprint
    sections = _build_blueprint_sections(
        title=title,
        audience=audience,
        duration_minutes=duration_minutes,
        core_thesis=core_thesis,
        key_cases=key_cases,
    )
    blueprint = {
        "role_id": "talk-lecture-architect",
        "target_minutes": duration_minutes,
        "total_minutes": sum(s["minutes"] for s in sections),
        "sections": sections,
    }

    # Stage 4: Story & Evidence Slot Cards
    evidence_cards: list[dict[str, Any]] = []
    for idx, case_name in enumerate(key_cases, start=1):
        evidence_cards.append(
            {
                "card_id": f"CARD-{idx:02d}",
                "case_name": case_name,
                "role": "现场示范与边界对照",
                "claim_supported": f"说明「{case_name}」如何把教师专业判断嵌入具体步骤，而非黑箱替代。",
                "can_prove": f"在明确前置条件下，「{case_name}」能够减少具体环节的操作或认知摩擦。",
                "cannot_prove": "单一案例演示不能推导出大样本教学提分结论，亦不代表离线/跨版本环境自动无故障。",
                "verification_status": "needs_verification",
                "fallback_plan": f"准备「{case_name}」的高清字幕录屏与静态关键步骤图，网络或权限异常时 10 秒内切换。",
            }
        )

    # Stage 5: Opening Speech Draft
    opening_script = (
        f"各位{audience}，大家好。今天我们一起聊《{title}》，一共 {duration_minutes} 分钟。\n\n"
        f"[停顿 2秒] 在正式展开之前，我不想先讲宏大的技术趋势，而是想请大家回想一个本周刚发生过的真实瞬间："
        f"当你真正站上讲台、或者深夜备课的时候，哪一个具体环节最让你觉得‘明明花了很多时间，但学生的思考还是没有真正发生’？\n\n"
        f"我今天的全部讨论，其实就围绕一句话展开——{core_thesis}。"
        f"接下来的 {duration_minutes} 分钟里，我们会结合「{'」「'.join(key_cases[:3])}」这些可拆解的案例，"
        f"一边看工具能帮到哪一步，一边把‘哪些判断必须留在教师手里’划得清清楚楚。"
        f"[互动 1分钟] 先请大家把脑海里那个最具体的课堂难题记在手边卡片的第一行，我们马上开始。"
    )
    spoken_chars = sum(1 for ch in opening_script if not ch.isspace())
    opening_draft = {
        "role_id": "text-master",
        "tone": tone,
        "anchor_sentence": core_thesis,
        "char_count": spoken_chars,
        "estimated_minutes": round(spoken_chars / 220.0, 2),
        "script": opening_script,
    }

    root = repo_root.resolve()
    projects_dir = (root / "projects").resolve()
    projects_dir.mkdir(parents=True, exist_ok=True)

    json_path = (projects_dir / f"{slug}.json").resolve()
    project_subdir = (projects_dir / slug).resolve()
    blueprint_path = (project_subdir / "blueprint.md").resolve()

    if not json_path.is_relative_to(projects_dir) or not blueprint_path.is_relative_to(projects_dir):
        raise ValueError("Unsafe project artifact path")

    project: dict[str, Any] = {
        "id": slug,
        "slug": slug,
        "created_at": now_iso,
        "updated_at": now_iso,
        "inputs": {
            "title": title,
            "audience": audience,
            "duration_minutes": duration_minutes,
            "tone": tone,
            "core_thesis": core_thesis,
            "key_cases": key_cases,
        },
        "stages": {
            "intent_gate": intent_gate,
            "corpus_plan": corpus_plan,
            "blueprint": blueprint,
            "evidence_cards": evidence_cards,
            "opening_draft": opening_draft,
            "quality_gate": {},
        },
        "artifacts": {
            "json_path": json_path.relative_to(root).as_posix(),
            "blueprint_path": blueprint_path.relative_to(root).as_posix(),
        },
    }

    blueprint_md = _render_blueprint_markdown(project)
    budget_check = audit_budget_markdown(
        blueprint_md,
        target_minutes=duration_minutes,
        source_label=project["artifacts"]["blueprint_path"],
    )

    # Stage 6: Automated Budget & Provenance Gate Check
    project["stages"]["quality_gate"] = {
        "role_id": "writing-pm",
        "budget_status": budget_check["status"],
        "target_minutes": duration_minutes,
        "computed_minutes": budget_check["computed_minutes"],
        "budget_exact_match": int(round(budget_check["computed_minutes"])) == duration_minutes,
        "provenance_boundary_marked": True,
        "rehearsal_required_cases": len(evidence_cards),
        "warnings": budget_check["warnings"],
        "overall_status": "PASS" if budget_check["status"] == "PASS" else "WARN",
    }
    project["blueprint_markdown"] = blueprint_md
    char_count = sum(1 for ch in blueprint_md if not ch.isspace())
    project["word_count"] = char_count
    project["estimated_minutes"] = round(char_count / 220.0, 2)
    _ensure_editorial_review_state(project)

    project_subdir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(blueprint_path, blueprint_md)
    atomic_write_json(json_path, project)
    return project


def _resolve_project_paths(repo_root: Path, project_id: str) -> tuple[Path, Path, Path, Path]:
    """Validate project_id and return (projects_dir, json_path, project_subdir, blueprint_path)."""
    if not is_safe_identifier(project_id):
        raise ValueError("Invalid project identifier")

    root = repo_root.resolve()
    projects_dir = (root / "projects").resolve()
    json_path = (projects_dir / f"{project_id}.json").resolve()
    project_subdir = (projects_dir / project_id).resolve()
    blueprint_path = (project_subdir / "blueprint.md").resolve()

    if (
        not json_path.is_relative_to(projects_dir)
        or not project_subdir.is_relative_to(projects_dir)
        or not blueprint_path.is_relative_to(projects_dir)
    ):
        raise ValueError("Unsafe project identifier")
    return projects_dir, json_path, project_subdir, blueprint_path


def _hydrate_project_metrics(project: dict[str, Any], blueprint_path: Path) -> dict[str, Any]:
    """Ensure blueprint_markdown, word_count, estimated_minutes, and updated_at are present."""
    bp = project.get("blueprint_markdown")
    if not isinstance(bp, str) or not bp:
        if blueprint_path.is_file():
            try:
                bp = blueprint_path.read_text(encoding="utf-8")
            except OSError:
                bp = ""
        else:
            bp = ""
        project["blueprint_markdown"] = bp

    char_count = sum(1 for ch in bp if not ch.isspace())
    project.setdefault("word_count", char_count)
    project.setdefault("estimated_minutes", round(char_count / 220.0, 2))
    project.setdefault("updated_at", project.get("created_at") or "")
    _ensure_editorial_review_state(project)
    return project


def get_project(repo_root: Path, project_id: str) -> dict[str, Any] | None:
    """Return a single saved project by ID, or None if not found."""
    _, json_path, _, blueprint_path = _resolve_project_paths(repo_root, project_id)
    if project_id in RESERVED_PROJECT_IDS or not json_path.is_file():
        return None
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    return _hydrate_project_metrics(data, blueprint_path)


def update_project(
    repo_root: Path,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """Update an existing project's metadata, opening draft, and/or blueprint markdown."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    _, json_path, project_subdir, blueprint_path = _resolve_project_paths(repo_root, project_id)
    if project_id in RESERVED_PROJECT_IDS or not json_path.is_file():
        return None

    try:
        project = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to load project '{project_id}': {exc}") from exc
    if not isinstance(project, dict):
        return None

    inputs = project.setdefault("inputs", {})
    stages = project.setdefault("stages", {})
    opening_stage = stages.setdefault("opening_draft", {})
    if not isinstance(opening_stage, dict):
        opening_stage = {}
        stages["opening_draft"] = opening_stage

    if "title" in payload and payload["title"] is not None:
        if not isinstance(payload["title"], str):
            raise ValueError("Field 'title' must be a string")
        title = payload["title"].strip()
        if not title:
            raise ValueError("Field 'title' must be a non-empty string")
        if len(title) > 160:
            raise ValueError("Field 'title' must be 160 characters or fewer")
        inputs["title"] = title

    if "audience" in payload and payload["audience"] is not None:
        if not isinstance(payload["audience"], str):
            raise ValueError("Field 'audience' must be a string")
        audience = payload["audience"].strip()
        if audience:
            inputs["audience"] = audience

    if "duration_minutes" in payload and payload["duration_minutes"] is not None:
        raw_dur = payload["duration_minutes"]
        if isinstance(raw_dur, bool):
            raise ValueError("Field 'duration_minutes' must be an integer")
        try:
            dur = int(raw_dur)
        except (TypeError, ValueError) as exc:
            raise ValueError("Field 'duration_minutes' must be an integer") from exc
        if dur < 15 or dur > 480:
            raise ValueError("Field 'duration_minutes' must be between 15 and 480")
        inputs["duration_minutes"] = dur

    if "tone" in payload and payload["tone"] is not None:
        if not isinstance(payload["tone"], str):
            raise ValueError("Field 'tone' must be a string")
        tone = payload["tone"].strip()
        if tone:
            inputs["tone"] = tone
            opening_stage["tone"] = tone

    if "core_thesis" in payload and payload["core_thesis"] is not None:
        if not isinstance(payload["core_thesis"], str):
            raise ValueError("Field 'core_thesis' must be a string")
        thesis = payload["core_thesis"].strip()
        if thesis:
            inputs["core_thesis"] = thesis
            opening_stage["anchor_sentence"] = thesis

    old_opening_script = str(opening_stage.get("script") or "")
    opening_updated = False
    if "opening_draft" in payload and payload["opening_draft"] is not None:
        raw_od = payload["opening_draft"]
        if isinstance(raw_od, str):
            opening_stage["script"] = raw_od
            opening_updated = True
        elif isinstance(raw_od, dict):
            if "script" in raw_od:
                if not isinstance(raw_od["script"], str):
                    raise ValueError("Field 'opening_draft.script' must be a string")
                opening_stage["script"] = raw_od["script"]
                opening_updated = True
            if "tone" in raw_od and isinstance(raw_od["tone"], str) and raw_od["tone"].strip():
                opening_stage["tone"] = raw_od["tone"].strip()
            if (
                "anchor_sentence" in raw_od
                and isinstance(raw_od["anchor_sentence"], str)
                and raw_od["anchor_sentence"].strip()
            ):
                opening_stage["anchor_sentence"] = raw_od["anchor_sentence"].strip()
        else:
            raise ValueError("Field 'opening_draft' must be a string or object")

        od_script = str(opening_stage.get("script") or "")
        od_chars = sum(1 for ch in od_script if not ch.isspace())
        opening_stage["char_count"] = od_chars
        opening_stage["estimated_minutes"] = round(od_chars / 220.0, 2)

    if "blueprint_markdown" in payload and payload["blueprint_markdown"] is not None:
        if not isinstance(payload["blueprint_markdown"], str):
            raise ValueError("Field 'blueprint_markdown' must be a string")
        blueprint_md = payload["blueprint_markdown"]
    else:
        existing_bp = project.get("blueprint_markdown")
        if isinstance(existing_bp, str) and existing_bp:
            blueprint_md = existing_bp
        elif blueprint_path.is_file():
            blueprint_md = blueprint_path.read_text(encoding="utf-8")
        else:
            blueprint_md = _render_blueprint_markdown(project)
        if opening_updated and old_opening_script and old_opening_script in blueprint_md:
            blueprint_md = blueprint_md.replace(
                old_opening_script,
                str(opening_stage.get("script") or ""),
                1,
            )

    duration_minutes = int(inputs.get("duration_minutes") or 90)
    bp_rel = (
        project.get("artifacts", {}).get("blueprint_path")
        if isinstance(project.get("artifacts"), dict)
        else None
    ) or f"projects/{project_id}/blueprint.md"
    budget_check = audit_budget_markdown(
        blueprint_md,
        target_minutes=duration_minutes,
        source_label=str(bp_rel),
    )

    quality_gate = stages.setdefault("quality_gate", {})
    if isinstance(quality_gate, dict):
        quality_gate["budget_status"] = budget_check["status"]
        quality_gate["target_minutes"] = duration_minutes
        quality_gate["computed_minutes"] = budget_check["computed_minutes"]
        quality_gate["budget_exact_match"] = int(round(budget_check["computed_minutes"])) == duration_minutes
        quality_gate["warnings"] = budget_check["warnings"]
        quality_gate["overall_status"] = "PASS" if budget_check["status"] == "PASS" else "WARN"

    char_count = sum(1 for ch in blueprint_md if not ch.isspace())
    project["blueprint_markdown"] = blueprint_md
    project["word_count"] = char_count
    project["estimated_minutes"] = round(char_count / 220.0, 2)
    project["updated_at"] = utc_now_iso()
    _ensure_editorial_review_state(project)

    project_subdir.mkdir(parents=True, exist_ok=True)
    atomic_write_text(blueprint_path, blueprint_md)
    atomic_write_json(json_path, project)
    return project


def review_project_stage(
    repo_root: Path,
    project_id: str,
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """Record an editorial gate decision for one of the 6 pipeline stages."""
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be a JSON object")

    raw_stage_id = payload.get("stage_id")
    if not isinstance(raw_stage_id, str) or raw_stage_id.strip() not in EDITORIAL_STAGE_IDS:
        raise ValueError(
            f"Field 'stage_id' must be one of: {', '.join(EDITORIAL_STAGE_IDS)}"
        )
    stage_id = raw_stage_id.strip()

    raw_decision = payload.get("decision")
    if not isinstance(raw_decision, str) or raw_decision.strip() not in ALLOWED_REVIEW_DECISIONS:
        raise ValueError("Field 'decision' must be 'approved' or 'revision_requested'")
    decision = raw_decision.strip()

    raw_reviewer = payload.get("reviewer")
    if raw_reviewer is not None and not isinstance(raw_reviewer, str):
        raise ValueError("Field 'reviewer' must be a string")
    reviewer = (
        raw_reviewer.strip()
        if isinstance(raw_reviewer, str) and raw_reviewer.strip()
        else "周老师"
    )

    raw_comment = payload.get("comment", "")
    if raw_comment is None:
        raw_comment = ""
    if not isinstance(raw_comment, str):
        raise ValueError("Field 'comment' must be a string")
    comment = raw_comment.strip()

    _, json_path, _, blueprint_path = _resolve_project_paths(repo_root, project_id)
    if project_id in RESERVED_PROJECT_IDS or not json_path.is_file():
        return None

    try:
        project = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Failed to load project '{project_id}': {exc}") from exc
    if not isinstance(project, dict):
        return None

    _hydrate_project_metrics(project, blueprint_path)

    now_iso = utc_now_iso()
    project["stage_reviews"][stage_id] = {
        "stage_id": stage_id,
        "status": decision,
        "reviewer": reviewer,
        "comment": comment,
        "updated_at": now_iso,
    }
    project["review_history"].append(
        {
            "stage_id": stage_id,
            "decision": decision,
            "reviewer": reviewer,
            "comment": comment,
            "timestamp": now_iso,
        }
    )

    approved_count, editorial_status = _compute_editorial_summary(project["stage_reviews"])
    project["approved_stages_count"] = approved_count
    project["editorial_status"] = editorial_status
    project["updated_at"] = now_iso

    atomic_write_json(json_path, project)
    return project


def delete_project(repo_root: Path, project_id: str) -> bool:
    """Delete a saved project JSON and its blueprint directory. Returns False if missing."""
    _, json_path, project_subdir, _ = _resolve_project_paths(repo_root, project_id)
    if project_id in RESERVED_PROJECT_IDS:
        return False

    existed = False
    if json_path.is_file():
        json_path.unlink()
        existed = True
    if project_subdir.is_dir():
        shutil.rmtree(project_subdir)
        existed = True
    return existed


def _sanitize_marp_comment(text: str) -> str:
    return text.replace("-->", "—>").replace("<!--", "<—").strip()


def _render_project_marp(project: dict[str, Any]) -> str:
    """Render a saved project into a clean Marp Markdown deck with speaker notes."""
    inputs = project.get("inputs") or {}
    stages = project.get("stages") or {}
    title = str(inputs.get("title") or project.get("slug") or "未命名讲座")
    audience = str(inputs.get("audience") or "一线教师与教研团队")
    duration = inputs.get("duration_minutes") or 90
    tone = str(inputs.get("tone") or "沉稳务实、可朗读")
    thesis = str(inputs.get("core_thesis") or "")
    slug = str(project.get("slug") or project.get("id") or "lecture")

    opening = stages.get("opening_draft") or {}
    opening_script = str(opening.get("script") or "").strip()
    blueprint = stages.get("blueprint") or {}
    sections = blueprint.get("sections") or []
    evidence_cards = stages.get("evidence_cards") or []

    header_title = title.replace('"', "'")
    frontmatter = "\n".join(
        [
            "---",
            "marp: true",
            "theme: default",
            "paginate: true",
            f'header: "{header_title}"',
            f'footer: "Report Paper Studio v{__version__} · Project Marp Deck"',
            "---",
        ]
    )

    slides: list[str] = []

    cover_note = _sanitize_marp_comment(
        "\n".join(
            [
                f"讲者开场提示｜项目：{slug}",
                f"受众：{audience}｜预算：{duration} 分钟｜语体：{tone}",
                f"核心立意：{thesis}" if thesis else "",
            ]
        )
    )
    slides.append(
        "\n".join(
            [
                f"# {title}",
                "",
                f"> {thesis}" if thesis else "> Report Paper Studio 讲座工作台导出",
                "",
                f"- **目标受众**：{audience}",
                f"- **时长预算**：`{duration} 分钟`",
                f"- **语体定位**：{tone}",
                f"- **项目标识**：`{slug}`",
                "",
                "<!--",
                cover_note,
                "-->",
            ]
        )
    )

    if opening_script:
        od_note = _sanitize_marp_comment(f"开场口播完整提词：\n\n{opening_script}")
        slides.append(
            "\n".join(
                [
                    "## 开场导入与核心锚点",
                    "",
                    f"- **核心锚点句**：{opening.get('anchor_sentence') or thesis or title}",
                    f"- **语体风格**：{opening.get('tone') or tone}",
                    f"- **试讲估算**：约 `{opening.get('char_count') or sum(1 for c in opening_script if not c.isspace())}` 字"
                    f"（`{opening.get('estimated_minutes') or round(sum(1 for c in opening_script if not c.isspace()) / 220.0, 2)}` 分钟）",
                    "",
                    "<!--",
                    od_note,
                    "-->",
                ]
            )
        )

    for idx, sec in enumerate(sections, start=1):
        start_m = sec.get("start_minute", 0)
        end_m = sec.get("end_minute", 0)
        mins = sec.get("minutes", 0)
        name = str(sec.get("name") or f"模块 {idx}")
        claim = str(sec.get("claim") or "")
        evidence_slot = str(sec.get("evidence_slot") or "")
        audience_shift = str(sec.get("audience_shift") or "")
        cue = str(sec.get("interaction_cue") or "")

        note_parts = [
            f"模块 {idx}/{len(sections)}｜{start_m}–{end_m} 分钟（{mins} 分钟）",
            f"互动与节奏提示：{cue}" if cue else "",
            f"听众认知跃迁：{audience_shift}" if audience_shift else "",
        ]
        if idx == 1 and opening_script:
            note_parts.append(f"\n开场口播衔接：\n{opening_script[:320]}")
        note_body = _sanitize_marp_comment("\n".join(p for p in note_parts if p))

        slides.append(
            "\n".join(
                [
                    f"## {start_m}–{end_m}分钟｜{name}",
                    "",
                    f"- **核心主张**：{claim}",
                    f"- **证据与素材位**：{evidence_slot}",
                    f"- **听众认知变化**：{audience_shift}",
                    f"- **现场节奏**：{cue}",
                    "",
                    "<!--",
                    note_body,
                    "-->",
                ]
            )
        )

    if evidence_cards:
        ev_lines = ["## 证明边界与离线降级速查卡", ""]
        for card in evidence_cards:
            ev_lines.append(
                f"- **{card.get('case_name', card.get('card_id', '案例'))}**"
                f"（`{card.get('verification_status', 'needs_verification')}`）："
                f"降级预案：{card.get('fallback_plan', '切换静态录屏/纸卡')}"
            )
        ev_note = _sanitize_marp_comment(
            "品控边界提示：未完成真机演练与来源复核的案例严禁在现场外推结论；断网或权限异常 15 秒内切入离线录屏。"
        )
        ev_lines.extend(["", "<!--", ev_note, "-->"])
        slides.append("\n".join(ev_lines))

    return frontmatter + "\n\n" + "\n\n---\n\n".join(slides) + "\n"


def export_project(
    repo_root: Path,
    project_id: str,
    fmt: str = "markdown",
) -> tuple[str, str] | None:
    """Export a saved project as downloadable Markdown or Marp deck.

    Returns (filename, content) or None if project does not exist.
    """
    normalized_fmt = fmt.strip().lower()
    if normalized_fmt not in {"markdown", "marp"}:
        raise ValueError("Query parameter 'format' must be 'markdown' or 'marp'")

    project = get_project(repo_root, project_id)
    if project is None:
        return None

    safe_id = re.sub(r"[^a-zA-Z0-9._-]", "-", project_id) or "project"
    filename = f"{safe_id}-{normalized_fmt}.md"
    if normalized_fmt == "markdown":
        content = str(project.get("blueprint_markdown") or _render_blueprint_markdown(project))
        return filename, content

    return filename, _render_project_marp(project)


def list_projects(repo_root: Path) -> list[dict[str, Any]]:
    """List saved generated projects from `<repo_root>/projects/*.json`, newest first."""
    root = repo_root.resolve()
    projects_dir = root / "projects"
    if not projects_dir.is_dir():
        return []

    projects: list[dict[str, Any]] = []
    for path in projects_dir.glob("*.json"):
        if not path.is_file() or path.name.startswith(".") or path.name in RESERVED_PROJECT_FILENAMES:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(data, dict) and ("slug" in data or "inputs" in data):
            slug = str(data.get("slug") or path.stem)
            bp_path = projects_dir / slug / "blueprint.md"
            projects.append(_hydrate_project_metrics(data, bp_path))

    projects.sort(key=lambda item: (str(item.get("created_at", "")), str(item.get("slug", ""))), reverse=True)
    return projects
