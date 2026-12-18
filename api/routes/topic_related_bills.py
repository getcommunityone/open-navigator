"""State bills related to a meeting, for the story maps' meeting cards (#1136).

``topic_legislation_bill`` (#1130) holds the state bills matched to each curated topic, with a ``category``. A meeting
relates to a bill on the same topic in the same state when the meeting falls between a year before the bill was
introduced and a year after its last action. Up to three bills per meeting, closest in time first.

Each bill says what it does to the subject (``restrict`` / ``incentive`` / ``protect``; other categories are not
shown, never guessed) and whether that agrees with the story's title: a title against the subject ("America hates
data centers") agrees with a bill that restricts it. Nothing is estimated: a serving copy without the table (or a
column) gives no bills, never a failure.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any, Literal

import asyncpg
from loguru import logger
from pydantic import BaseModel, Field

BillCategory = Literal["restrict", "incentive", "protect"]
TitleStance = Literal["against", "for"]

_CATEGORY_MAP: dict[str, BillCategory] = {
    "ban": "restrict",
    "restriction": "restrict",
    "restrict": "restrict",
    "moratorium": "restrict",
    "incentive": "incentive",
    "incentives": "incentive",
    "protection": "protect",
    "protect": "protect",
}


def bill_category(raw: str | None) -> BillCategory | None:
    """topic_legislation_bill's category in the card's three words; None for anything else (never guessed)."""
    return _CATEGORY_MAP.get((raw or "").strip().lower())


def aligns_with_title(category: BillCategory, title_stance: TitleStance) -> bool:
    """Whether a bill points the same way as the story's title: a title against the subject agrees with a bill that
    restricts it; a title for it agrees with one that incentivizes or protects it."""
    if title_stance == "against":
        return category == "restrict"
    return category in ("incentive", "protect")


class RelatedBill(BaseModel):
    """A state bill on the story's subject, matched to a meeting by its state and a date window (#1136)."""

    bill_id: str
    identifier: str | None = None
    title: str | None = None
    category: BillCategory = Field(..., description="restrict (a ban, moratorium or restriction), incentive, or protect.")
    aligns_with_title: bool = Field(
        ...,
        description="True when the bill points the same way as the story's title (a restricting bill under a "
        "title that says residents spoke against data centers).",
    )
    status: str | None = Field(None, description="The bill's status in topic_legislation_bill, when it has one.")
    url: str | None = None


BILL_WINDOW_DAYS = 365
MAX_BILLS_PER_MEETING = 3

RELATED_BILLS_SQL = (
    "SELECT q.video_id, b.bill_id, b.identifier, b.title, b.category, b.status, b.url "
    "FROM unnest($2::text[], $3::text[], $4::date[]) AS q(video_id, state_code, meeting_date) "
    "JOIN topic_legislation_bill b ON b.topic_id = $1::int AND b.state_code = q.state_code "
    "AND q.meeting_date BETWEEN coalesce(b.introduced_date, b.last_action_date) - $5::int "
    "AND coalesce(b.last_action_date, b.introduced_date) + $5::int "
    "ORDER BY q.video_id, abs(q.meeting_date - coalesce(b.last_action_date, b.introduced_date)), b.bill_id"
)


async def fetch_related_bills(
    conn: Any,
    topic_id: int,
    meetings: Iterable[tuple[str | None, str | None, date | None]],
    title_stance: TitleStance,
    window_days: int = BILL_WINDOW_DAYS,
    per_meeting: int = MAX_BILLS_PER_MEETING,
) -> dict[str, list[RelatedBill]]:
    """Each meeting's related bills (closest in time first), keyed by video id. A meeting without a state or a date
    matches nothing. Empty when topic_legislation_bill (or a column) isn't in this database."""
    seen: set[str] = set()
    vids: list[str] = []
    states: list[str] = []
    dates: list[date] = []
    for vid, state_code, meeting_date in meetings:
        if not vid or not state_code or not isinstance(meeting_date, date) or vid in seen:
            continue
        seen.add(vid)
        vids.append(vid)
        states.append(state_code)
        dates.append(meeting_date)
    if not vids:
        return {}
    try:
        rows = await conn.fetch(RELATED_BILLS_SQL, topic_id, vids, states, dates, window_days)
    except asyncpg.exceptions.PostgresError as e:
        logger.warning("related-bills: topic_legislation_bill unavailable ({}); none", e)
        return {}
    out: dict[str, list[RelatedBill]] = {}
    for r in rows or []:
        row = dict(r)
        cat = bill_category(row.get("category"))
        vid = str(row.get("video_id") or "")
        if not cat or not vid or not row.get("bill_id"):
            continue
        lst = out.setdefault(vid, [])
        if len(lst) >= per_meeting or any(b.bill_id == str(row["bill_id"]) for b in lst):
            continue
        lst.append(
            RelatedBill(
                bill_id=str(row["bill_id"]),
                identifier=row.get("identifier"),
                title=row.get("title"),
                category=cat,
                aligns_with_title=aligns_with_title(cat, title_stance),
                status=row.get("status"),
                url=row.get("url"),
            )
        )
    return out
