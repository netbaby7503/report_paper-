"""Pure stdlib text measurement utilities (zero internal package imports).

Leaf module extracted to eliminate Axiom-1 circular coupling between
`audit_engine.py` and `storage.py` (defect C-1).
"""

from __future__ import annotations

import re

FENCED_BLOCK_RE = re.compile(r"(?ms)^\s*```[^\n]*\n.*?^\s*```\s*$")
INLINE_LINK_RE = re.compile(r"!?(?:\[([^\]]*)\])\(([^)]*)\)")
HTML_TAG_RE = re.compile(r"</?(?:br|p|div|span|em|strong)(?:\s[^>]*)?>", re.I)
STAGE_CUE_RE = re.compile(r"\[[^\]]*\]", re.S)
HEADING_MARKUP_RE = re.compile(r"^\s{0,3}#{1,6}\s+.*$", re.M)
HORIZONTAL_RULE_RE = re.compile(r"(?m)^\s*(?:[-*_]\s*){3,}$")
LIST_MARKER_RE = re.compile(r"(?m)^\s*(?:[-*+]|\d+[.)])\s+")
BLOCKQUOTE_MARKER_RE = re.compile(r"(?m)^\s{0,3}>\s?")
MARKDOWN_DECORATION_RE = re.compile(r"(?:\*\*|__|~~|`|\*|_)")


def readable_text(markdown: str) -> str:
    """Strip Markdown structure and stage cues while retaining spoken prose."""
    text = FENCED_BLOCK_RE.sub("\n", markdown)
    text = INLINE_LINK_RE.sub(lambda match: match.group(1), text)
    text = STAGE_CUE_RE.sub(" ", text)
    text = HEADING_MARKUP_RE.sub("\n", text)
    text = HORIZONTAL_RULE_RE.sub("\n", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = LIST_MARKER_RE.sub("", text)
    text = BLOCKQUOTE_MARKER_RE.sub("", text)
    text = MARKDOWN_DECORATION_RE.sub("", text)
    return text


def count_readable_chars(text: str) -> int:
    """Count non-whitespace Unicode codepoints in readable prose."""
    return sum(1 for ch in readable_text(text) if not ch.isspace())


__all__ = [
    "BLOCKQUOTE_MARKER_RE",
    "FENCED_BLOCK_RE",
    "HEADING_MARKUP_RE",
    "HORIZONTAL_RULE_RE",
    "HTML_TAG_RE",
    "INLINE_LINK_RE",
    "LIST_MARKER_RE",
    "MARKDOWN_DECORATION_RE",
    "STAGE_CUE_RE",
    "count_readable_chars",
    "readable_text",
]
