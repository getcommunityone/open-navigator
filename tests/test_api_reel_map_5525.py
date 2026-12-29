"""GET /api/reels/overview and /api/reels/meetings/{id} (#5525). The DB layer is mocked: the rows are test stand-ins."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any, Self

import httpx
import pytest
from fastapi import FastAPI

from api import privacy_redaction
from api.content_safety import safe_sql
from api.routes import reel_map, reels

SAFE = safe_sql("c.headline", "c.body_name", "c.jurisdiction_name", "c.outcome")
TOWN = {"town_latitude": 42.578, "town_longitude": -71.084, "town_area": 13.157}


BAR = "Outdoor seating approved for The Test Bar and Grill"


def _row(decision_id: str = "d1", **over: Any) -> dict[str, Any]:
    return {
        "event_decision_id": decision_id, "event_meeting_id": 7, "video_id": "abcdefghijk",
        "window_start_seconds": 12.5, "clip_end_seconds": 72.5, "headline": "Council approves sidewalk repairs",
        "jurisdiction_name": "Testville", "state_code": "MA", "state": "Massachusetts", "body_name": "City Council",
        "meeting_date": date(2026, 12, 1), "jurisdiction_id": "testville_2500000", "outcome": "Approved", "vote_yes": 5,
        "vote_no": 0, "primary_theme": "Transportation and Mobility", "jurisdiction_type": "city", "competing_views": None,
        "speaker_ids": None, "place_label": None, "latitude": None, "longitude": None, **TOWN, **over,
    }  # fmt: skip


class _Conn:
    """Answers each query by a word only that query has."""

    def __init__(self, **answers: Any) -> None:
        self.answers = answers
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any) -> list[Any]:
        self.calls.append((sql, params))
        if self.answers.get("fail"):
            raise RuntimeError("down")
        for word, key in (
            ("person_government", "roster"),
            ("AS theme", "themes"),
            ("latest_meeting_id", "towns"),
            ("place_label", "meeting"),
            ("AS moments", "town_meetings"),
        ):
            if word in sql:
                return list(self.answers.get(key, []))
        return list(self.answers.get("town_names", []))

    async def fetchval(self, sql: str, *params: Any) -> int:
        self.calls.append((sql, params))
        return self.answers.get("total", 0)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def acquire(self) -> _Conn:
        return self


@pytest.fixture(autouse=True)
def _no_officials_load(monkeypatch: pytest.MonkeyPatch) -> None:
    async def loaded() -> None:
        return None

    async def no_index(*_: Any) -> None:
        return None

    monkeypatch.setattr(privacy_redaction, "ensure_officials", loaded)
    monkeypatch.setattr(reel_map, "load_officials", no_index)


def _get(monkeypatch: pytest.MonkeyPatch, conn: _Conn, path: str) -> httpx.Response:
    async def pool() -> _Conn:
        return conn

    monkeypatch.setattr(reel_map, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(reels.router, prefix="/api")
    app.include_router(reel_map.router, prefix="/api")

    async def go() -> httpx.Response:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get(f"/api/reels/{path}")

    return asyncio.run(go())


def _names(monkeypatch: pytest.MonkeyPatch) -> None:
    """`decision_people` answers with these people for a row whose `competing_views` lists them."""

    def people(views: Any, **_: Any) -> dict[str, list[dict[str, Any]]]:
        return {"supported_by": views or [], "opposed_by": [], "spoke_on_it": []}

    monkeypatch.setattr(reel_map, "decision_people", people)


def _official(name: str, role: str | None, tier: str = "medium", kind: str = "official") -> dict[str, Any]:
    return {"name": name, "role": role, "kind": kind, "attribution_tier": tier}


def test_a_meeting_serves_its_moments_with_theme_and_place(monkeypatch) -> None:
    conn = _Conn(
        meeting=[_row(headline=BAR, place_label="1 Test St, Testville, MA", latitude=42.58, longitude=-71.09), _row("d2", primary_theme=None)],
        town_meetings=[{"event_meeting_id": 7, "meeting_date": date(2026, 12, 1), "body_name": "City Council", "moments": 2}],
    )  # fmt: skip
    body = _get(monkeypatch, conn, "meetings/7").json()
    assert body["meeting"]["meeting_date"] == "2026-12-01"
    assert (body["meeting"]["latitude"], body["meeting"]["longitude"]) == (42.578, -71.084)
    first, second = body["moments"]
    assert (first["theme"], first["start_seconds"]) == ("Transportation and Mobility", 12.5)
    assert first["place"] == {"label": "1 Test St, Testville, MA", "latitude": 42.58, "longitude": -71.09}
    assert (second["theme"], second["place"], second["officials"]) == (None, None, [])
    assert body["town_meetings"] == [{"event_meeting_id": 7, "meeting_date": "2026-12-01", "body_name": "City Council", "moments": 2}]
    assert all(SAFE in sql for sql, _ in conn.calls if "decision_clip c" in sql)


@pytest.mark.parametrize(
    ("over", "pinned"),
    [
        ({}, True),
        # The same street in the next town, 5 miles south.
        ({"latitude": 42.5076}, False),
        ({"latitude": None, "longitude": None}, False),
        # Nothing to check the pin against.
        ({"town_area": None}, False),
    ],
)
def test_an_address_is_pinned_only_inside_its_town(monkeypatch, over, pinned) -> None:
    row = _row(**{"headline": BAR, "place_label": "1 Test St, Testville, MA", "latitude": 42.58, "longitude": -71.09, **over})
    place = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7").json()["moments"][0]["place"]
    assert place["label"] == "1 Test St, Testville, MA"
    assert (place["latitude"] is not None, place["longitude"] is not None) == (pinned, pinned)


@pytest.mark.parametrize(
    ("headline", "shown"),
    [
        (BAR, True),
        ("Grocery store permit approved", True),
        # Could be somebody's home: the headline's own address is masked, and the map must not give it back.
        ("Demolition order for 1 Test Street", False),
        ("Variance for a fence approved", False),
        ("Resident of 1 Test Street asks about noise", False),
    ],
)
def test_an_address_that_could_be_a_home_is_never_served(monkeypatch, headline, shown) -> None:
    row = _row(headline=headline, place_label="1 Test Street, Testville, MA", latitude=42.58, longitude=-71.09)
    r = _get(monkeypatch, _Conn(meeting=[row]), "meetings/7")
    assert (r.json()["moments"][0]["place"] is not None) == shown
    assert ("1 Test Street" in r.text) == shown


def test_a_name_needs_the_roster_or_a_second_decision(monkeypatch) -> None:
    _names(monkeypatch)
    once, twice = _official("Ann Misheard", "Mayor"), _official("Bo Testman", "Councilmember")
    listed = _official("Cy Rostered", "Mayor", tier="high")
    here = _row(competing_views=json.dumps([once, twice, listed]))
    conn = _Conn(meeting=[here], town_names=[here, _row("d2", competing_views=json.dumps([twice]))], roster=[{"full_name": "Di Today", "title": "Mayor"}])
    body = _get(monkeypatch, conn, "meetings/7").json()
    assert [p["name"] for p in body["moments"][0]["officials"]] == ["Bo Testman", "Cy Rostered"]
    # A clip names someone, so the town's roster isn't offered in their place.
    assert body["roster"] == []


def test_residents_staff_and_half_names_are_never_listed(monkeypatch) -> None:
    _names(monkeypatch)
    people = [
        _official("Rae Resident", None, kind="resident"), _official("Sam Staffer", "Staff"), _official("Smith", "Mayor"),
        _official("Tracy Test Assistant", "City Manager"),
    ]  # fmt: skip
    row = _row(competing_views=json.dumps(people))
    conn = _Conn(meeting=[row], town_names=[row, {**row, "event_decision_id": "d2"}])
    r = _get(monkeypatch, conn, "meetings/7")
    assert r.json()["moments"][0]["officials"] == []
    assert not any(name in r.text for name in ("Resident", "Staffer", "Assistant"))


def test_the_roster_stands_in_only_when_no_clip_names_an_official(monkeypatch) -> None:
    roster = [{"full_name": "Di Today", "title": "Mayor"}, {"full_name": "Di Today", "title": "Councilor"}, {"full_name": "Ed Today", "title": "Councilor"}]
    body = _get(monkeypatch, _Conn(meeting=[_row()], roster=roster), "meetings/7").json()
    assert body["roster"] == [{"name": "Di Today", "role": "Mayor"}, {"name": "Ed Today", "role": "Councilor"}]


def test_a_meeting_without_a_playable_or_safe_clip_is_404(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), "meetings/7").status_code == 404
    unsafe = _Conn(meeting=[_row(headline="Watch free porn videos")])
    assert _get(monkeypatch, unsafe, "meetings/7").status_code == 404
    assert _get(monkeypatch, _Conn(), "meetings/0").status_code == 422


def test_an_unsafe_clip_is_left_out_of_a_meeting(monkeypatch) -> None:
    conn = _Conn(meeting=[_row(), _row("bad", headline="Watch free porn videos")])
    assert [m["event_decision_id"] for m in _get(monkeypatch, conn, "meetings/7").json()["moments"]] == ["d1"]


def test_the_overview_counts_the_clips_the_feed_serves(monkeypatch) -> None:
    town = {
        "jurisdiction_name": "Testville", "state_code": "MA", "state": "Massachusetts", "jurisdiction_id": "testville_2500000",
        "moments": 3, "meetings": 2, "latest_meeting_id": 7, "latest_date": date(2026, 12, 1),
    }  # fmt: skip
    conn = _Conn(total=3, themes=[{"theme": "Parks", "moments": 2}], towns=[town])
    body = _get(monkeypatch, conn, "overview").json()
    assert body == {"total": 3, "themes": [{"theme": "Parks", "moments": 2}], "towns": [{**town, "latest_date": "2026-12-01"}]}
    # The feed's own total and its theme filter read the same rows with the same rules.
    assert conn.calls[0][0] == reels._queries(None, None)[0]
    themes_sql = next(sql for sql, _ in conn.calls if "AS theme" in sql)
    assert reels.THEME_JOIN in themes_sql and reels.THEME_JOIN in reels._queries(None, None, "Parks")[0]
    assert all(SAFE in sql for sql, _ in conn.calls)


@pytest.mark.parametrize("path", ["overview", "meetings/7"])
def test_a_failed_query_is_unavailable_not_empty(monkeypatch, path) -> None:
    assert _get(monkeypatch, _Conn(fail=True), path).status_code == 503
