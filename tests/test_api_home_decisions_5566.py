"""Home's decisions (#5566): the short list of topics, the ``topic`` and ``decided`` filters, and the watch moment.

The DB layer is mocked; names and dates are test stand-ins, not warehouse values.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

import pytest

from api.decision_topics import DECISION_TOPICS, themes_for, topic_by_slug, topic_of
from api.routes import meeting_browse as mb
from tests.test_api_meetings_recent_unanalyzed import _analyzed, _Conn, _Row, get  # noqa: F401 — `get` is a fixture

LEAD = {
    "event_meeting_id": 4021, "meeting_summary": None, "event_decision_id": "d1", "decision_headline": "Test rezoning",
    "decision_statement": "The council approved a test rezoning.", "outcome": "Approved", "primary_theme": "Zoning and Land Use",
    "yes": 4, "no": 2, "against": 0,
}  # fmt: skip


class _HomeConn(_Conn):
    """Answers the lead decision, the clip and the themes, and keeps what each was asked."""

    def __init__(self, themes: list[str] | None = None, clips: list[dict[str, Any]] | None = None, **kw: Any) -> None:
        super().__init__(rows=[_analyzed()], total=1, **kw)
        self.themes, self.clips = themes or [], clips or []
        self.lead_params: tuple[Any, ...] = ()

    async def fetch(self, sql: str, *params: Any) -> Any:
        if sql == mb._LEAD_DECISION_SQL:
            self.lead_params = params
            return [_Row(LEAD)]
        if sql == mb._MOMENTS_SQL:
            return [_Row(c) for c in self.clips]
        if "DISTINCT" in sql and "primary_theme" in sql and "mb.meeting_id" not in sql.split("FROM")[0]:
            self.calls.append((sql, params))
            return [_Row(primary_theme=t) for t in self.themes]
        return await super().fetch(sql, *params)


@pytest.mark.parametrize(
    ("theme", "label"),
    [
        ("Zoning and Land Use", "Housing and zoning"),
        ("Land Use & Zoning", "Housing and zoning"),
        ("public_safety", "Public safety"),
        ("Budget and Finance", "Taxes and spending"),
        ("Public Health", "Health and social services"),
        ("Transportation Infrastructure", "Streets and transit"),
        ("Public Works", "Public works and utilities"),
        ("Governance", "How government runs"),
    ],
)
def test_a_theme_gets_a_plain_topic(theme: str, label: str) -> None:
    topic = topic_of(theme)
    assert topic is not None and topic.label == label


@pytest.mark.parametrize("theme", [None, "", "  ", "Historic Preservation", "Something new"])
def test_a_theme_no_rule_fits_has_no_topic(theme: str | None) -> None:
    assert topic_of(theme) is None


def test_the_list_is_short_and_its_names_are_plain() -> None:
    assert len(DECISION_TOPICS) <= 12
    assert len({t.slug for t in DECISION_TOPICS}) == len(DECISION_TOPICS)
    assert not [t.label for t in DECISION_TOPICS if t.label.isupper() or "_" in t.label]


def test_a_button_and_a_label_read_the_same_table() -> None:
    held = ["Zoning and Land Use", "Housing", "Public Works", None, "Something new"]
    assert themes_for("housing-and-zoning", held) == ["Housing", "Zoning and Land Use"]
    assert topic_by_slug(" Housing-And-Zoning ") is topic_of("Housing")
    assert topic_by_slug("nope") is None


def test_a_card_names_its_topic_and_the_moment_to_watch_from(get) -> None:  # noqa: F811
    conn = _HomeConn(clips=[{"event_decision_id": "d1", "video_id": "abc123", "window_start_seconds": 446.0}])
    lead = get(conn).json()["items"][0]["lead_decision"]
    assert lead["topic_label"] == "Housing and zoning"
    assert lead["start_seconds"] == 446


@pytest.mark.parametrize(
    "clips",
    [
        [],
        [{"event_decision_id": "d1", "video_id": "another", "window_start_seconds": 446.0}],
        [{"event_decision_id": "d1", "video_id": "abc123", "window_start_seconds": None}],
    ],
)
def test_no_moment_is_given_when_we_do_not_hold_one_in_this_recording(get, clips) -> None:  # noqa: F811
    lead = get(_HomeConn(clips=clips)).json()["items"][0]["lead_decision"]
    assert lead["start_seconds"] is None


def test_topic_keeps_meetings_with_a_decision_on_it_and_leads_with_that_decision(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Zoning and Land Use", "Public Works"])
    r = get(conn, {"topic": "housing-and-zoning", "sort": "recent"})
    assert r.status_code == 200
    listed = [(sql, params) for sql, params in conn.calls if "FROM meeting_browse mb" in sql]
    assert listed and all("x.primary_theme = ANY(" in sql for sql, _ in listed)
    assert all(["Zoning and Land Use"] in params for _, params in listed)
    # The card's own decision is picked from the same wordings, so its label is the topic asked for.
    assert conn.lead_params[1] == ["Zoning and Land Use"]
    # A meeting nobody has read yet has no topic, so it never shows under one.
    assert not any("recent_transcribed_meeting" in sql for sql, _ in conn.calls)


def test_an_unknown_topic_is_refused_and_says_which_there_are(get) -> None:  # noqa: F811
    r = get(_HomeConn(), {"topic": "nope"})
    assert r.status_code == 422 and "housing-and-zoning" in r.json()["detail"]


def test_a_sermon_or_a_ball_game_on_a_town_channel_never_leads_a_card(get) -> None:  # noqa: F811
    themes = re.search(r"primary_theme, ''\) !~\* '([^']+)'", mb._CAN_LEAD)
    outcomes = re.search(r"outcome, ''\) !~\* '([^']+)'", mb._CAN_LEAD)
    assert themes and outcomes
    for theme in ("Theology", "religion", "Church History", "Sports", "Sports Competition"):
        assert re.search(themes[1], theme, re.IGNORECASE), theme
    # A government's own decisions about parks, a historic church building or a youth league keep their place.
    for theme in ("Parks and Recreation", "Historic Preservation", "Sports Facilities", "Zoning and Land Use", ""):
        assert not re.search(themes[1], theme, re.IGNORECASE), theme
    assert re.search(outcomes[1].replace(r"\y", r"\b"), "Sermon delivered, no formal vote taken", re.IGNORECASE)
    assert mb._CAN_LEAD in mb._LEAD_DECISION_SQL


def test_decided_keeps_only_meetings_a_card_can_lead_with(get) -> None:  # noqa: F811
    conn = _HomeConn()
    assert get(conn, {"decided": "true", "sort": "recent"}).status_code == 200
    listed = [sql for sql, _ in conn.calls if "FROM meeting_browse mb" in sql]
    assert listed and all("EXISTS (SELECT 1 FROM event_decision x" in sql and "agenda|minutes" in sql for sql in listed)
    assert not any("recent_transcribed_meeting" in sql for sql in listed)
    assert conn.lead_params[1] is None


def test_split_keeps_meetings_where_the_leading_decision_has_a_no_vote(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Zoning and Land Use"])
    assert get(conn, {"split": "true", "topic": "housing-and-zoning", "sort": "recent"}).status_code == 200
    listed = [sql for sql, _ in conn.calls if "FROM meeting_browse mb" in sql]
    # One decision that is both: a split vote on something else in the same meeting is not enough.
    one = [sql[sql.index("EXISTS (SELECT 1 FROM event_decision x"):] for sql in listed]
    assert one and all(mb._SPLIT_VOTE in sql and "x.primary_theme = ANY(" in sql for sql in one)
    assert all(sql.count("EXISTS (SELECT 1 FROM event_decision x") == 1 for sql in listed)
    # The card's own pick puts a No vote first too.
    assert f"ORDER BY (CASE WHEN {mb._SPLIT_VOTE}" in mb._LEAD_DECISION_SQL


def test_across_the_country_every_place_has_its_turn(get) -> None:  # noqa: F811
    conn = _HomeConn()
    assert get(conn, {"decided": "true", "sort": "places"}).status_code == 200
    listed = next(sql for sql, _ in conn.calls if "ORDER BY" in sql and "FROM meeting_browse mb" in sql)
    order = listed[listed.rindex("WHERE"):]
    assert "PARTITION BY mb.state_code, coalesce(mb.jurisdiction_name, mb.city)" in order
    # A date in the future is a wrong date, and would lead the list.
    assert "<= current_date" in listed


def _topics(monkeypatch, conn: Any, **params: Any) -> list[str]:
    async def pool() -> Any:
        class _P:
            def acquire(self) -> Any:
                class _A:
                    async def __aenter__(self) -> Any:
                        return conn

                    async def __aexit__(self, *_: object) -> None:
                        return None

                return _A()

        return _P()

    monkeypatch.setattr(mb, "get_db_pool", pool)
    given = {"state": None, "city": None, "jurisdiction_id": None, **params}
    return [t.label for t in asyncio.run(mb.list_meeting_topics(**given)).topics]


def test_the_buttons_are_only_topics_a_decision_in_scope_belongs_to(monkeypatch) -> None:
    conn = _HomeConn(themes=["Governance", "Something new", "Housing"])
    # The list's own order, not the order or the number of the rows.
    assert _topics(monkeypatch, conn, jurisdiction_id="testville_0100001") == ["Housing and zoning", "How government runs"]
    sql, params = conn.calls[-1]
    assert "testville_0100001" in str(params) and "agenda|minutes" in sql


def _linked(get, card: dict[str, Any], linked: list[dict[str, Any]], places: list[dict[str, Any]]) -> dict[str, Any]:  # noqa: F811
    conn = _Conn(rows=[card], total=1, places=places)
    real = conn.fetch

    async def fetch(sql: str, *params: Any) -> Any:
        return [_Row(r) for r in linked] if sql == mb._LINKED_PLACE_SQL else await real(sql, *params)

    conn.fetch = fetch  # type: ignore[method-assign]
    return get(conn).json()["items"][0]


def test_a_new_meeting_links_its_town_before_its_body_type_is_known(get) -> None:  # noqa: F811
    """The newest meetings have no body type yet, which is where the list reads the place id from."""
    town = {"jurisdiction_id": "testville_0100001", "name": "Testville", "state_code": "AL"}
    card = _analyzed(jurisdiction_name="Testville", city="Testville", jurisdiction_id=None)
    linked = [{"event_meeting_id": card["event_meeting_id"], "jurisdiction_id": "testville_0100001"}]
    item = _linked(get, card, linked, [town])
    assert (item["jurisdiction_id"], item["jurisdiction_place_name"]) == ("testville_0100001", "Testville")
    # It is checked like any other id: a link to a place the card doesn't name is not served.
    assert _linked(get, card | {"jurisdiction_name": "Otherton", "city": None}, linked, [town])["jurisdiction_id"] is None
