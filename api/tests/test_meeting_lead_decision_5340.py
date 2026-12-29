"""The one decision a meeting card leads with (#5340)."""

from __future__ import annotations

import asyncio

from api.privacy_redaction import TEXT_FIELDS
from api.routes.meeting_browse import _LEAD_DECISION_SQL, MeetingCard, _add_lead_decisions


def _row(meeting_id, decision_id, no=None, against=0):
    return {
        "event_meeting_id": meeting_id, "meeting_summary": "Test summary.", "event_decision_id": decision_id,
        "decision_headline": "Test decision", "decision_statement": None, "outcome": None,
        "primary_theme": None, "yes": None, "no": no, "against": against,
    }


class _Conn:
    def __init__(self, rows):
        self.rows = rows

    async def fetch(self, sql, ids, themes=None):
        assert sql == _LEAD_DECISION_SQL
        return [r for r in self.rows if r["event_meeting_id"] in ids]


def _cards(rows):
    cards = [MeetingCard.model_construct(meeting_id=r["event_meeting_id"], lead_decision=None) for r in rows]
    asyncio.run(_add_lead_decisions(_Conn(rows), cards))
    return cards


def test_reason_names_a_split_vote_before_views_on_both_sides():
    cards = _cards([_row(1, "a", no=2, against=1), _row(2, "b", against=1), _row(3, "c")])
    assert [c.lead_decision.reason for c in cards] == ["split_vote", "both_sides", None]


def test_a_meeting_with_no_decision_keeps_its_summary_only():
    card = _cards([_row(1, None)])[0]
    assert card.lead_decision is None and card.meeting_summary == "Test summary."


def test_residents_names_are_shortened_in_every_new_text_field():
    assert {"meeting_summary", "decision_headline", "decision_statement"} <= TEXT_FIELDS
