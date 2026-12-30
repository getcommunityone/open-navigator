"""GET /api/meeting/{id}: an address one decision of a meeting hides is hidden everywhere in that answer (#5559).

Every street and name here is made up.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from api import privacy_redaction as pr
from tests.test_api_meeting_summary import BASE, _Conn, _get

HOME = "4127 Elmwood Road"
#: Only this sentence says the address is somebody's home.
SENTENCE = f"The permit for the house at {HOME} was deferred for two weeks."
#: Read alone, the filter keeps the address here: nothing says what is at it.
SUMMARY = "The board heard about 4127 Elmwood and two reports. Council member Ana Sample led the talk."
SHOP = "a pharmacy at 88 Birch Avenue"


@pytest.fixture(autouse=True)
def _officials(monkeypatch: pytest.MonkeyPatch) -> None:
    async def loaded() -> None:
        return None

    monkeypatch.setattr(pr, "ensure_officials", loaded)
    monkeypatch.setitem(pr._cache, "by_place", {"AL|baldwin": frozenset({"ana sample"})})
    monkeypatch.setitem(pr._cache, "by_state", {})


def _decision(n: int, headline: str, statement: str | None) -> dict[str, Any]:
    return {
        "event_decision_id": f"d{n}", "headline": headline, "decision_statement": statement, "outcome": "Deferred",
        "primary_theme": None, "vote_yes": None, "vote_no": None,
    }  # fmt: skip


class _Meeting(_Conn):
    def __init__(self, decisions: list[dict[str, Any]], money: list[dict[str, Any]] | None = None, **over: Any) -> None:
        super().__init__({**BASE, "meeting_summary": SUMMARY, **over})
        self.decisions, self.money = decisions, money or []

    async def fetch(self, sql: str, *params: Any) -> list[Any]:
        if "FROM event_decision" in sql:
            return self.decisions
        if "FROM event_financial_item" in sql:
            return self.money
        return await super().fetch(sql, *params)


def test_an_address_one_decision_hides_is_nowhere_in_the_answer(monkeypatch) -> None:
    conn = _Meeting(
        [
            _decision(1, "Permit deferred two weeks", SENTENCE),
            _decision(2, "Patio plan at 4127 Elmwood tabled", None),
            _decision(3, f"Council approves {SHOP}", None),
        ],
        money=[{
            "event_financial_item_id": "f1", "financial_item_id": "FIN1", "event_description": "Fee for 4127 Elmwood",
            "amount": 50, "amount_type": "fee",
        }],
        headline_title="Board hears 4127 Elmwood plan", headline_summary="A plan for 4127 Elmwood waits.",
    )  # fmt: skip
    conn.op_summary = "Members spoke about 4127 Elmwood."
    r = _get(monkeypatch, conn)
    body = r.json()
    assert "4127" not in r.text and "decision_statement" not in r.text
    assert body["summary"]["text"] == SUMMARY.replace("4127 Elmwood", "(address removed)")
    assert body["decisions"][1]["headline"] == "Patio plan at (address removed) tabled"
    assert body["financial_items"][0]["event_description"] == "Fee for (address removed)"
    assert body["openpublica"]["summary"] == "Members spoke about (address removed)."
    # An address nothing hides stays, and so does an official's name.
    assert body["decisions"][2]["headline"] == f"Council approves {SHOP}"
    assert "Ana Sample" in body["summary"]["text"]


def test_an_address_no_decision_hides_stays(monkeypatch) -> None:
    conn = _Meeting([_decision(1, "Patio plan at 4127 Elmwood tabled", "The plan was tabled.")])
    body = _get(monkeypatch, conn).json()
    assert body["summary"]["text"] == SUMMARY
    assert body["decisions"][0]["headline"] == "Patio plan at 4127 Elmwood tabled"


def test_a_list_of_records_is_still_compared_one_record_at_a_time() -> None:
    """Two decisions of two meetings in one answer: what one hides says nothing about the other."""
    rows = [{"headline": "Permit", "description": SENTENCE}, {"headline": "Patio plan at 4127 Elmwood tabled"}]
    served = asyncio.run(pr.redact_response(rows, pr.SNIPPET_FIELDS))
    assert served[1]["headline"] == "Patio plan at 4127 Elmwood tabled"
    rows = [{"headline": "Permit", "description": SENTENCE}, {"headline": "Patio plan at 4127 Elmwood tabled"}]
    served = asyncio.run(pr.redact_response(rows, pr.SNIPPET_FIELDS, one_record=True))
    assert served[1]["headline"] == "Patio plan at (address removed) tabled"
