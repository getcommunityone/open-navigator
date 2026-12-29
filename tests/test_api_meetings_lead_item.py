"""GET /api/meetings ``lead_item``: the item people argued about most, with one quote a side.

The DB layer is mocked: rows are test stand-ins shaped like public.decision_speaker_side.
"""

from __future__ import annotations

import asyncpg

from api.routes import meeting_browse
from tests.test_api_meetings_body_type import _analyzed, _Conn, _Row, get  # noqa: F401 — `get` is a fixture


def _side(no, side, name, group="public", quote="I ask you to vote on this item.", rank=None, **kw):
    return _Row({
        "video_id": "abc123", "item_title": "New zoning code", "outcome": "No vote", "ayes": None, "nays": None,
        "speaker_no": no, "speaker_display": name, "speaker_group": group, "side": side, "quote": quote,
        "start_seconds": 60 * no, "quote_rank": rank, **kw})


class _LeadConn(_Conn):
    """Answers the lead-item query with ``sides`` (or raises it); every other query as before."""

    def __init__(self, sides):
        super().__init__([_analyzed()], total=1)
        self.sides = sides

    async def fetch(self, sql, *params):
        if "decision_speaker_side" in sql:
            if isinstance(self.sides, Exception):
                raise self.sides
            return self.sides
        if sql is meeting_browse._LEAD_DECISION_SQL:
            return []
        return await super().fetch(sql, *params)


def _card(get, sides):  # noqa: F811
    r = get(_LeadConn(sides), "/api/meetings")
    assert r.status_code == 200, r.text
    return r.json()["items"][0]


def test_counts_both_sides_and_gives_the_first_ranked_quote(get):  # noqa: F811
    item = _card(get, [
        _side(1, "against", "Ann B.", rank=2),
        _side(2, "against", "Cal D. (Elm Street Association)", "organization", rank=1),
        _side(3, "for", "Pat Quill, Housing Officer", "staff", quote=None),
    ])["lead_item"]
    assert (item["decision_headline"], item["outcome"], item["spoke_for"], item["spoke_against"]) == (
        "New zoning code", "No vote", 1, 2)
    assert item["quote_against"]["speaker"] == "Cal D. (Elm Street Association)"
    assert item["quote_against"]["start_seconds"] == 120
    assert item["quote_for"] is None  # someone spoke, but their captions were garbled


def test_nobody_spoke(get):  # noqa: F811
    item = _card(get, [_side(0, None, None, None, quote=None)])["lead_item"]
    assert (item["spoke_for"], item["spoke_against"], item["quote_for"], item["quote_against"]) == (0, 0, None, None)


def test_residents_are_shortened_and_addresses_removed(get):  # noqa: F811
    item = _card(get, [
        _side(1, "against", "Annabel Brightwater", rank=1,
              quote="My name is Annabel Brightwater and I live at 412 Oak Street and I oppose this."),
        _side(2, "for", "Council Member Dana Example", "official", rank=1),
    ])["lead_item"]
    against = item["quote_against"]
    assert against["speaker"] == "Annabel B."
    assert "Brightwater" not in against["quote"] and "412" not in against["quote"]
    assert item["quote_for"]["speaker"] == "Council Member Dana Example"


def test_list_is_served_without_the_table(get):  # noqa: F811
    card = _card(get, asyncpg.UndefinedTableError("no such table"))
    assert card["meeting_id"] == 4021 and card["lead_item"] is None
    assert "moment" not in card
