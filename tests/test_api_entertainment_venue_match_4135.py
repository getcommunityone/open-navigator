"""Venues and parks layer (#4135): a place's card carries the meeting count of its matched venue, null when unmatched."""

from __future__ import annotations

import asyncpg

from api.routes import entertainment_locations as el
from tests.test_api_entertainment_locations_3978 import VIEW, _Conn, _get, _row


def _one(**extra):
    r = _row(
        "park",
        1,
        entertainment_location_id="osm:way/7",
        name="Test Park",
        town="Testville",
        state_code="AL",
        source_url="https://www.openstreetmap.org/way/7",
    )
    r.update(extra)
    return r


def test_a_matched_place_carries_its_meeting_count(monkeypatch):
    conn = _Conn([_one(meeting_count=12)])
    p = _get(monkeypatch, conn, VIEW).json()["points"][0]
    assert p["meeting_count"] == 12
    sql, _ = conn.calls[0]
    assert "venue_meeting_count" in sql


def test_an_unmatched_place_is_null_not_zero(monkeypatch):
    p = _get(monkeypatch, _Conn([_one(meeting_count=None)]), VIEW).json()["points"][0]
    assert p["meeting_count"] is None


def test_clusters_carry_no_count():
    out = el.build_locations([_row("park", 5)], None, None, 7)
    assert out.clusters[0].count == 5 and out.points == []


class _OldMartConn(_Conn):
    """A mart published before #4135: the count column is missing, the places are not."""

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if "venue_meeting_count" in sql:
            raise asyncpg.exceptions.UndefinedColumnError("venue_meeting_count")
        return self.rows


def test_before_the_rebuild_places_still_show_with_a_null_count(monkeypatch):
    conn = _OldMartConn([_one()])
    d = _get(monkeypatch, conn, VIEW).json()
    assert d["available"] is True
    assert (
        d["points"][0]["name"] == "Test Park"
        and d["points"][0]["meeting_count"] is None
    )
    assert len(conn.calls) == 2 and "venue_meeting_count" not in conn.calls[1][0]
