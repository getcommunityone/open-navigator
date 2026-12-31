"""The data behind /meetings (#5596): the filters of its past meetings, the 18 themes, and every meeting still to come.

Names and dates are test stand-ins, not warehouse values. The list's own database layer is mocked; the coming meetings'
SQL runs on SQLite over a few made-up rows, so a total is counted and not only asked for.
"""

from __future__ import annotations

import asyncio
import re
import sqlite3
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from fastapi import FastAPI

from api.decision_themes import DECISION_THEMES, theme_of, wordings_for
from api.routes import meeting_browse as mb
from api.routes import next_meetings as nm
from api.routes import town_upcoming_meetings as town
from api.routes import upcoming_meetings as um
from tests.test_api_home_decisions_5566 import _HomeConn
from tests.test_api_meetings_recent_unanalyzed import _Conn, _unanalyzed, get  # noqa: F401 — `get` is a fixture

# --- the 18 themes ---------------------------------------------------------------------------------------------------


def test_the_themes_are_the_ones_dbt_files_a_meeting_under() -> None:
    from llm.gemini.policy_themes import THEME_TO_COFOG
    from llm.policy_questions import coarse_theme as ours

    assert {t.label for t in DECISION_THEMES} == set(THEME_TO_COFOG) and len(DECISION_THEMES) == 18
    # The same rules, in the same order, so one wording never has two themes.
    assert [(t.words, t.label) for t in DECISION_THEMES] == [(tuple(words), label) for words, label in ours._RULES]
    for wording in ["Land Use & Zoning", " zoning and land use ", "Public Works", "Taxation", "Sermon", "", None, "Parks", "Health"]:
        found = theme_of(wording)
        assert (found.label if found else ours.UNTHEMED) == ours.coarse_theme(wording), wording


def test_a_theme_is_asked_for_by_the_id_the_link_table_holds() -> None:
    assert DECISION_THEMES[0].slug == "zoning_and_land_use"
    held = ["Land Use", "Zoning and Land Use", "Public Works", None]
    assert wordings_for("zoning_and_land_use", held) == ["Land Use", "Zoning and Land Use"]
    assert wordings_for("nope", held) == []


# --- GET /api/meetings: has_decisions, split_vote, since -------------------------------------------------------------


def _listed(conn: Any) -> list[tuple[str, tuple[Any, ...]]]:
    """The count and the page: both must carry every filter, or the total is another list's."""
    asked = [(sql, params) for sql, params in conn.calls if "FROM meeting_browse mb" in sql]
    assert len(asked) == 2 and "COUNT(*)" in asked[0][0] and "LIMIT" in asked[1][0]
    return asked


def test_has_decisions_leaves_out_recordings_nobody_has_read(get) -> None:  # noqa: F811
    conn = _HomeConn()
    r = get(conn, {"has_decisions": "true", "state": "AL"})
    assert r.status_code == 200 and r.json()["pagination"]["total"] == 1
    for sql, params in _listed(conn):
        # The count worked out earlier can be 0 for a meeting with decisions, so it keeps none out.
        assert "recent_transcribed_meeting" not in sql and "mb.decision_count >" not in sql
        # One of them can head the card, by the rule Home's `decided` reads.
        assert "EXISTS (SELECT 1 FROM event_decision x" in sql and mb._CAN_LEAD in sql
        assert params[0] == "AL"


class _HeldConn(_HomeConn):
    async def fetch(self, sql: str, *params: Any) -> Any:
        return [{"event_meeting_id": params[0][0], "held": 41}] if sql == mb._HELD_SQL else await super().fetch(sql, *params)


def test_a_card_counts_the_decisions_its_own_page_lists(get) -> None:  # noqa: F811
    from api.routes import meetings

    card = get(_HeldConn(), {"has_decisions": "true"}).json()["items"][0]
    assert card["decision_count"] == 41 and card["has_decisions"] is True
    # The page lists every row of event_decision with the meeting's c1_event_id, and so does the count.
    assert "FROM event_decision\n    WHERE c1_event_id = $1\n    ORDER BY" in meetings._MEETING_DECISIONS_SQL
    assert "JOIN event_decision x ON x.c1_event_id = em.c1_event_id\n    WHERE em.event_meeting_id" in mb._HELD_SQL
    # Other callers get what they got.
    assert get(_HeldConn(), {"decided": "true"}).json()["items"][0]["decision_count"] != 41


def test_the_total_is_the_one_home_gives(get) -> None:  # noqa: F811
    here, home = _HomeConn(), _HomeConn()
    get(here, {"has_decisions": "true", "state": "AL"})
    get(home, {"decided": "true", "state": "AL"})
    assert _listed(here)[0] == _listed(home)[0]


def test_without_the_new_filters_unread_recordings_are_still_listed(get) -> None:  # noqa: F811
    conn = _Conn(rows=[_unanalyzed()], total=7)
    body = get(conn).json()
    assert body["pagination"]["total"] == 7 and body["items"][0]["analyzed"] is False
    assert all("recent_transcribed_meeting" in sql and "::date) held" not in sql and "held" not in sql for sql, _ in conn.calls)


def test_split_vote_needs_a_decision_with_a_no_vote(get) -> None:  # noqa: F811
    conn = _HomeConn()
    assert get(conn, {"split_vote": "true"}).json()["pagination"]["total"] == 1
    assert all(mb._SPLIT_VOTE in sql for sql, _ in _listed(conn))


def test_since_holds_for_read_and_unread_meetings_alike(get) -> None:  # noqa: F811
    conn = _Conn(rows=[_unanalyzed()], total=4)
    assert get(conn, {"since": "2026-12-01"}).json()["pagination"]["total"] == 4
    count, page = conn.calls
    for sql, params in (count, page):
        assert "held.meeting_date >= $1::date" in sql and params[0] == date(2026, 12, 1)
    assert "LIMIT $2 OFFSET $3" in page[0] and page[1][1:] == (24, 0)


def test_since_is_a_day(get) -> None:  # noqa: F811
    assert get(_Conn(), {"since": "last week"}).status_code == 422


def test_under_a_theme_the_card_leads_with_a_decision_on_it(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Land Use", "Public Works", "Zoning and Land Use"])
    r = get(conn, {"theme": "zoning_and_land_use", "has_decisions": "true"})
    lead = r.json()["items"][0]["lead_decision"]
    # The card says which theme it is, in the words of the filter.
    assert r.status_code == 200 and lead["theme"] == theme_of(lead["primary_theme"]).slug
    ours = ["Land Use", "Zoning and Land Use"]
    for sql, params in _listed(conn):
        assert "x.primary_theme = ANY(" in sql and ours in params
        # The link table is built after the decisions are read, so asking it too would drop the newest meetings.
        assert "canonical_theme" not in sql
    assert conn.lead_params[1] == ours


def test_a_theme_alone_means_what_it_did(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Zoning and Land Use"])
    assert get(conn, {"theme": "zoning_and_land_use"}).status_code == 200
    assert all("canonical_theme" in sql and "event_decision x" not in sql for sql, _ in _listed(conn))
    assert conn.lead_params[1] is None


def test_a_theme_we_do_not_have_lists_nothing_rather_than_everything(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Zoning and Land Use"])
    get(conn, {"theme": "nope", "has_decisions": "true"})
    assert all([] in params for _, params in _listed(conn))


def test_every_filter_together_narrows_the_list_and_its_total(get) -> None:  # noqa: F811
    conn = _HomeConn(themes=["Zoning and Land Use"])
    asked = {
        "state": "Alabama", "theme": "zoning_and_land_use", "body_type": "council", "has_decisions": "true",
        "split_vote": "true", "since": "2026-01-01",
    }  # fmt: skip
    assert get(conn, asked).status_code == 200
    (count, given), (page, paged) = _listed(conn)
    assert given == ("AL", "council", ["Zoning and Land Use"], date(2026, 1, 1))
    assert paged == (*given, 24, 0)
    for sql in (count, page):
        # One decision that is on the theme and has the No vote, not one of each.
        assert sql.count("EXISTS (SELECT 1 FROM event_decision x") == 1
        assert "bt0.body_type = $2" in sql and ">= $4::date" in sql


def test_a_state_that_is_none_lists_nothing(get) -> None:  # noqa: F811
    conn = _HomeConn()
    get(conn, {"state": "ZZ", "has_decisions": "true"})
    assert all(params[0] == "ZZ" for _, params in _listed(conn))


# --- GET /api/meetings/upcoming --------------------------------------------------------------------------------------

DAY = date.today() + timedelta(days=40)
COLS = [
    "upcoming_meeting_id", "jurisdiction_id", "jurisdiction_name", "state_code", "state", "meeting_date", "meeting_time",
    "body_name", "title", "location", "agenda_url", "source_url", "agenda_items", "last_meeting_date", "last_meeting_items",
]  # fmt: skip


def _entry(n: int, town_no: int = 1, title: str | None = "City Council Meeting", day: date = DAY, **over: Any) -> dict[str, Any]:
    base = {
        "upcoming_meeting_id": f"{n:032d}", "jurisdiction_id": f"testville_010000{town_no}", "jurisdiction_name": f"Testville {town_no}",
        "state_code": "AL", "state": "Alabama", "meeting_date": day.isoformat(), "meeting_time": None, "body_name": None,
        "title": title, "location": None, "agenda_url": None, "source_url": "https://example.gov/calendar",
        "agenda_items": None, "last_meeting_date": None, "last_meeting_items": None,
    }  # fmt: skip
    return base | over


def _sqlite(sql: str) -> str:
    """Postgres's spelling as SQLite writes it. The query itself is the one the route runs."""
    sql = re.sub(r"\$(\d)(?:::\w+)?", r"?\1", sql).replace("::int", "").replace("'infinity'::date", "'9999-12-31'")
    # SQLite's own current_date is UTC's day, so an evening run in the US would drop today's meetings.
    return sql.replace("!~*", "NOT REGEXP").replace("current_date", "date('now', 'localtime')")


class _Sql:
    """The routes' connection, answering from made-up rows."""

    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.create_function("regexp", 2, lambda p, s: bool(re.search(p.replace(r"\y", r"\b"), s or "", re.IGNORECASE)))
        self.db.execute(f"CREATE TABLE upcoming_meeting ({', '.join(COLS)})")
        self.db.executemany(f"INSERT INTO upcoming_meeting VALUES ({', '.join('?' * len(COLS))})", [[e[c] for c in COLS] for e in entries])

    async def fetchval(self, sql: str, *params: Any) -> Any:
        return self.db.execute(_sqlite(sql), params).fetchone()[0]

    async def fetch(self, sql: str, *params: Any) -> list[dict[str, Any]]:
        return [dict(r) for r in self.db.execute(_sqlite(sql), params)]

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        return None

    def acquire(self) -> Any:
        return self

    async def __aenter__(self) -> Any:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def coming(monkeypatch):
    def _coming(entries: list[dict[str, Any]], path: str = "/api/meetings/upcoming", **params: Any) -> httpx.Response:
        async def pool() -> Any:
            return _Sql(entries)

        async def place(_conn: Any, jid: str) -> dict[str, Any]:
            return {"jurisdiction_id": jid, "name": "Testville", "state_code": "AL"}

        for module in (um, town, nm):
            monkeypatch.setattr(module, "get_db_pool", pool)
        monkeypatch.setattr(town, "place_by_id", place)
        app = FastAPI()
        for module in (town, nm, um):
            app.include_router(module.router, prefix="/api")

        async def go() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
                return await c.get(path, params=params)

        return asyncio.run(go())

    return _coming


def test_each_meeting_to_come_is_one_row_with_its_town(coming) -> None:
    body = coming([_entry(1, meeting_time="6:00 PM", location="Test Hall", agenda_url="https://example.gov/a.pdf")], state="AL").json()
    assert body == {
        "total": 1,
        "items": [{
            "upcoming_meeting_id": f"{1:032d}", "date": DAY.isoformat(), "time": "6:00 PM", "body_name": None,
            "title": "City Council Meeting", "location": "Test Hall", "source_url": "https://example.gov/calendar",
            "agenda_url": "https://example.gov/a.pdf", "tentative": False, "canceled": False,
            "agenda_items": [], "last_meeting_date": None, "last_meeting_items": [],
            "jurisdiction_id": "testville_0100001", "jurisdiction_name": "Testville 1", "state_code": "AL", "state": "Alabama",
        }],
    }  # fmt: skip


def test_a_towns_total_is_the_one_on_its_meetings_tab(coming) -> None:
    entries = [
        _entry(1), _entry(2, title="Finance Committee"), _entry(3, title="CANCELED - Library Board"), _entry(4, title=None),
        # On the calendar and in both totals, though no meeting is listed for it.
        _entry(5, title="City Offices Closed"),
        _entry(6, day=date.today()),
        # Not to come, and not the town's.
        _entry(7, day=date.today() - timedelta(days=40)), _entry(8, town_no=2),
    ]  # fmt: skip
    jid = "testville_0100001"
    tab = coming(entries, f"/api/places/{jid}/upcoming-meetings").json()
    here = coming(entries, jurisdiction_id=jid, limit=50).json()
    assert here["total"] == tab["total"] == 6
    # Its rows come in the tab's order, too.
    assert [i["upcoming_meeting_id"] for i in here["items"]] == [i["upcoming_meeting_id"] for i in tab["items"] if "Closed" not in i["title"]]
    # And a state's total is its towns' together.
    assert coming(entries, state="AL").json()["total"] == 7


def test_the_soonest_day_comes_first_and_every_town_before_a_towns_second(coming) -> None:
    busy = [_entry(n, title=f"Board {n}") for n in range(1, 5)]
    entries = [*busy, _entry(9, town_no=2, title="Zoning Board"), _entry(10, town_no=3, day=DAY - timedelta(days=1))]
    items = coming(entries, limit=4).json()["items"]
    assert [i["jurisdiction_name"] for i in items] == ["Testville 3", "Testville 1", "Testville 2", "Testville 1"]


def test_pages_hold_every_meeting_once(coming) -> None:
    entries = [_entry(n, town_no=n % 3 + 1, day=DAY + timedelta(days=n % 4)) for n in range(1, 24)]
    seen = [i["upcoming_meeting_id"] for at in range(0, 30, 5) for i in coming(entries, limit=5, offset=at).json()["items"]]
    assert len(seen) == len(set(seen)) == 23


def test_another_states_meetings_stay_out(coming) -> None:
    entries = [_entry(1), _entry(2, town_no=2, state_code="GA", state="Georgia")]
    body = coming(entries, state="georgia").json()
    assert body["total"] == 1 and body["items"][0]["state_code"] == "GA"
    assert coming(entries).json()["total"] == 2


def test_a_state_with_nothing_coming_says_none(coming) -> None:
    assert coming([_entry(1)], state="WY").json() == {"items": [], "total": 0}


@pytest.mark.parametrize("state", ["ZZ", "Atlantis"])
def test_a_state_we_do_not_know_is_refused(coming, state: str) -> None:
    assert coming([_entry(1)], state=state).status_code == 422


@pytest.mark.parametrize("title", ["CANCELED - City Council", "City Council (Cancelled)"])
def test_a_meeting_called_off_is_marked_as_on_the_towns_page(coming, title: str) -> None:
    here = coming([_entry(1, title=title)]).json()["items"][0]
    tab = coming([_entry(1, title=title)], "/api/places/testville_0100001/upcoming-meetings").json()["items"][0]
    assert here["canceled"] is tab["canceled"] is True


@pytest.mark.parametrize("title", ["HOLIDAY -- GOVERNMENT OFFICES CLOSED", "Bid Opening", "Commissioners Court - TEST - DO NOT USE"])
def test_an_entry_that_is_no_meeting_is_not_listed_and_leaves_no_gap(coming, title: str) -> None:
    entries = [_entry(1, title=title, day=DAY - timedelta(days=1)), *[_entry(n) for n in range(2, 7)]]
    assert [i["title"] for i in coming(entries, limit=5).json()["items"]] == ["City Council Meeting"] * 5


def test_unsafe_text_is_never_listed(coming, monkeypatch) -> None:
    monkeypatch.setattr(um, "is_unsafe", lambda title, _body: title == "Not for this page")
    items = coming([_entry(1, title="Not for this page"), _entry(2)]).json()["items"]
    assert [i["title"] for i in items] == ["City Council Meeting"]


@pytest.mark.parametrize(
    ("title", "body", "said", "time"),
    [
        # Some calendars give the time only in the title.
        ("Apr 1, 2031 6:30 PM", None, nm.UNTITLED, "6:30 PM"),
        ("Apr 1, 2031 6:30 PM", "Library Board", "Library Board", "6:30 PM"),
        ("4-1-31 School Board Meeting", None, "School Board Meeting", None),
        (None, None, nm.UNTITLED, None),
    ],
)
def test_a_title_is_plain_and_a_time_is_said_only_when_the_notice_gives_one(coming, title, body, said, time) -> None:
    item = coming([_entry(1, title=title, body_name=body)]).json()["items"][0]
    assert (item["title"], item["time"]) == (said, time)


def test_a_residents_name_in_a_title_is_shortened(coming) -> None:
    item = coming([_entry(1, title="Select Board Office Hours with Pat Exampleson")]).json()["items"][0]
    assert "Exampleson" not in item["title"]


def test_an_error_never_shows_the_query(coming, monkeypatch) -> None:
    async def broken(*_: Any) -> Any:
        raise RuntimeError("SELECT secret")

    monkeypatch.setattr(_Sql, "fetchval", broken)
    r = coming([_entry(1)])
    assert r.status_code == 500 and "SELECT" not in r.text


def test_homes_sample_and_the_whole_list_have_addresses_of_their_own() -> None:
    from api.main import app

    paths = {getattr(r, "path", "") for r in app.routes}
    assert {"/api/meetings/next", "/api/meetings/upcoming"} <= paths
