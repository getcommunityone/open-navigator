"""AI meeting headlines on meeting cards (#1846).

``public.meeting_headline`` holds one AI title, summary and list of decisions per ``video_id`` (street numbers
already removed in dbt). Routes LEFT JOIN it on ``video_id`` and expose the result as nullable ``headline_*`` fields.
A meeting without a headline gets ``None`` in every field: nothing is ever invented. The UI decides precedence (a full
analysis summary wins; the headline fills in where there is none).
"""

from __future__ import annotations

import json
from typing import Any, Literal, Optional

from pydantic import BaseModel


class HeadlineDecision(BaseModel):
    """One decision from the AI headline: what was decided and how it came out.

    ``outcome`` is one of approved | denied | tabled | continued | discussed | unclear.
    """

    headline: Optional[str] = None
    outcome: Optional[str] = None


class HeadlineFields(BaseModel):
    """Nullable AI-headline fields, mixed into meeting card responses."""

    headline_title: Optional[str] = None
    headline_summary: Optional[str] = None
    headline_decisions: Optional[list[HeadlineDecision]] = None
    headline_source: Optional[Literal["ai_headline"]] = None


# Select-list fragment; ``mh`` is the alias in ``LEFT JOIN meeting_headline mh ON mh.video_id = <x>.video_id``.
HEADLINE_COLS = """
    mh.title AS headline_title,
    mh.summary AS headline_summary,
    mh.decisions AS headline_decisions
"""


def headline_join(video_id_col: str) -> str:
    """The LEFT JOIN clause that attaches a meeting's headline by ``video_id``."""
    return f"LEFT JOIN meeting_headline mh ON mh.video_id = {video_id_col}"


def headline_fields(row: Any) -> dict[str, Any]:
    """``headline_*`` kwargs from a row selected with ``HEADLINE_COLS``; empty (all None) when no headline."""
    keys = set(row.keys())
    title = row["headline_title"] if "headline_title" in keys else None
    summary = row["headline_summary"] if "headline_summary" in keys else None
    raw = row["headline_decisions"] if "headline_decisions" in keys else None
    if isinstance(raw, str):  # asyncpg returns jsonb as text unless a codec is registered
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = None
    decisions = (
        [HeadlineDecision(headline=d.get("headline"), outcome=d.get("outcome")) for d in raw if isinstance(d, dict)]
        if isinstance(raw, list)
        else None
    )
    if title is None and summary is None and not decisions:
        return {}
    return {
        "headline_title": title,
        "headline_summary": summary,
        "headline_decisions": decisions or None,
        "headline_source": "ai_headline",
    }
