"""Deterministic 100-point quality rubric with non-compensable hard blockers.

Operationalizes `roles/talk-lecture-architect/checklists.md` alongside CrewAI-style
deterministic guardrails and STORM provenance checks using pure Python stdlib.
Core invariant: a high aggregate score NEVER masks a failed hard blocker.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from report_paper.audit_engine import (
    audit_budget,
    audit_rehearsal,
    audit_sources,
    find_primary_manuscript_text,
)
from report_paper.roles_registry import discover_manuscripts, discover_roles, load_roles_manifest
from report_paper.scoring_rules import (
    BANNED_TROPE_PHRASES,
    BOUNDARY_MARKERS,
    CANONICAL_ROLE_IDS,
    compute_grade,
    score_audit_snapshots,
)

# Backward-compatible private aliases
_compute_grade = compute_grade
_find_primary_manuscript_text = find_primary_manuscript_text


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
    primary_rel, primary_text = find_primary_manuscript_text(root, manuscripts=manuscripts_data)

    return score_audit_snapshots(
        budget_data,
        sources_data,
        rehearsal_data,
        roles_data,
        manuscripts=manuscripts_data,
        manifest=manifest,
        primary_manuscript_path=primary_rel,
        primary_manuscript_text=primary_text,
    )


__all__ = [
    "BANNED_TROPE_PHRASES",
    "BOUNDARY_MARKERS",
    "CANONICAL_ROLE_IDS",
    "evaluate_quality",
    "score_audit_snapshots",
]
