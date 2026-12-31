"""#3514: GET /api/editions and GET /api/editions/{jurisdiction_id}/{week_start}. The pool is faked; no database."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime

import httpx
import pytest

import api.routes.editions as ed
from api.main import app


@pytest.fixture(autouse=True)
def _no_response_cache(monkeypatch):
    """#3540 caches /api/editions; these tests ask the same paths with different fake data, so the cache is off here."""
    from core_lib.http.response_cache import ResponseCacheMiddleware

    monkeypatch.setattr(ResponseCacheMiddleware, "_cacheable_request", lambda self, scope: False)

PUBLISHED = datetime(2026, 12, 7, 12, 0, tzinfo=UTC)


def _edition(week: date, *, kind="place", name="Sherborn, Massachusetts", meetings=2, decisions=3, pending=1,
             upcoming=1, topics=4, prev=None, nxt=None, last_meeting=None) -> dict:
    return {
        "week_start": week, "edition_kind": kind, "display_name": name, "meeting_count": meetings,
        "decision_count": decisions, "pending_analysis_count": pending, "upcoming_count": upcoming,
        "topic_count": topics, "is_quiet": meetings == 0, "published_at": PUBLISHED, "previous_week_start": prev, "next_week_start": nxt,
        "last_meeting_week_start": last_meeting,
    }


def _line(section, kind, rank, source_id, *, frm="sherborn_2501761380", frm_name="Sherborn, Massachusetts", **kw) -> dict:
    row = {
        "weekly_edition_item_id": f"id-{section}-{source_id}", "section": section, "rank_in_section": rank,
        "from_jurisdiction_id": frm, "from_name": frm_name, "title": kw.get("title", f"{kind} {source_id}"),
        "summary": kw.get("summary"), "source_kind": kind, "source_id": source_id,
        "source_url": kw.get("source_url", "https://www.youtube.com/watch?v=abcdefghijk"),
        "start_seconds": kw.get("start_seconds"), "occurred_on": kw.get("occurred_on", date(2026, 12, 1)),
        "body_name": kw.get("body_name"), "outcome": kw.get("outcome"), "votes_yes": kw.get("votes_yes"),
        "votes_no": kw.get("votes_no"), "decision_count": kw.get("decision_count"),
        "meeting_count": kw.get("meeting_count"), "start_time": kw.get("start_time"),
        "location": kw.get("location"), "subject": kw.get("subject"),
    }
    return row


class FakeConn:
    def __init__(self, *, editions=None, edition=None, lines=None, resolved=None, place=None, live=None, live_lines=None):
        self.editions, self.edition, self.lines, self.resolved = editions or [], edition, lines or [], resolved
        self.live, self.live_lines = live or [], live_lines or []  # #4584: the week in progress
        self.place = place  # what the id/geoid lookup (#3555) finds; None: no jurisdiction matches
        self.calls: list[tuple[str, tuple]] = []
        self.place_calls: list[tuple] = []

    async def fetchval(self, sql, *a):
        self.calls.append((sql, a))
        return self.resolved

    async def fetchrow(self, sql, *a):
        if sql == ed.RESOLVE_ID_SQL:
            self.place_calls.append(a)
            return self.place
        self.calls.append((sql, a))
        return self.edition

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        if sql == ed.LIVE_SUMMARY_SQL:
            return [r for r in self.live if a[1] is None or r["week_start"] == a[1]]
        if sql == ed.LIST_SQL:
            return self.editions
        if "weekly_edition_live_item" in sql:
            return self.live_lines
        return self.lines if "weekly_edition_item" in sql else self.editions


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def acquire(self):
        yield self.conn


def _get(monkeypatch, conn, path, **kw):
    async def pool():
        return FakePool(conn)

    monkeypatch.setattr(ed, "get_db_pool", pool)

    async def go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
            return await c.get(path, **kw)

    return asyncio.run(go())


def test_list_newest_first_with_iso_weeks(monkeypatch) -> None:
    rows = [_edition(date(2026, 11, 30)), _edition(date(2026, 11, 23), meetings=0, decisions=0, pending=0)]
    conn = FakeConn(editions=rows)
    r = _get(monkeypatch, conn, "/api/editions", params={"jurisdiction_id": "sherborn_2501761380"})
    assert r.status_code == 200
    body = r.json()
    assert body["display_name"] == "Sherborn, Massachusetts" and body["reason"] is None
    assert [e["week_start"] for e in body["editions"]] == ["2026-11-30", "2026-11-23"]
    assert body["editions"][0]["week_end"] == "2026-12-06"
    assert body["editions"][1]["is_quiet"] is True
    assert body["editions"][0]["topic_count"] == 4
    assert "ORDER BY week_start DESC" in conn.calls[0][0] and conn.calls[0][1] == ("sherborn_2501761380",)


def test_place_with_no_editions_is_200_with_a_reason(monkeypatch) -> None:
    r = _get(monkeypatch, FakeConn(editions=[]), "/api/editions", params={"jurisdiction_id": "nowhere_1"})
    assert r.status_code == 200
    assert r.json() == {
        "jurisdiction_id": "nowhere_1", "display_name": None, "edition_kind": None, "editions": [],
        "reason": "no editions yet for this place",
    }


def test_saved_place_resolves_by_state_and_city(monkeypatch) -> None:
    conn = FakeConn(editions=[_edition(date(2026, 11, 30))], resolved="sherborn_2501761380")
    r = _get(monkeypatch, conn, "/api/editions", params={"state": "ma", "city": "Sherborn"})
    assert r.status_code == 200 and r.json()["jurisdiction_id"] == "sherborn_2501761380"
    assert conn.calls[0][1] == ("MA", "Sherborn")


def test_saved_place_with_no_match_says_so(monkeypatch) -> None:
    r = _get(monkeypatch, FakeConn(resolved=None), "/api/editions", params={"state": "MA", "city": "Atlantis"})
    assert r.status_code == 200
    assert r.json()["editions"] == [] and r.json()["reason"] == "no place matches this state and city"


def test_list_needs_a_place(monkeypatch) -> None:
    assert _get(monkeypatch, FakeConn(), "/api/editions").status_code == 422


def test_full_week_groups_lines_by_section(monkeypatch) -> None:
    lines = [
        _line("decisions", "decision", 1, "d1", outcome="approved", votes_yes=5, votes_no=0, body_name="Select Board",
              subject="Zoning and Land Use"),
        _line("meetings", "meeting", 1, "m1", decision_count=3),
        _line("meetings", "meeting", 2, "m2", decision_count=None),
        _line("topics", "topic", 1, "t1", meeting_count=2, summary="the <mark>housing</mark> plan", start_seconds=95),
        _line("next_week", "upcoming", 1, "u1", source_url="https://example.gov/agenda.pdf", occurred_on=date(2026, 12, 8),
              start_time="5:30 PM", location="Council Chamber"),
    ]
    conn = FakeConn(edition=_edition(date(2026, 11, 30), prev=date(2026, 11, 23), nxt=None), lines=lines)
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-11-30")
    assert r.status_code == 200
    body = r.json()
    assert body["week_start"] == "2026-11-30" and body["previous_week_start"] == "2026-11-23"
    assert body["next_week_start"] is None and body["last_meeting_week_start"] is None
    s = body["sections"]
    assert [l["source_id"] for l in s["meetings"]] == ["m1", "m2"]
    assert s["meetings"][1]["decision_count"] is None
    assert s["decisions"][0]["votes_yes"] == 5 and s["decisions"][0]["outcome"] == "approved"
    assert s["decisions"][0]["subject"] == "Zoning and Land Use" and s["meetings"][0]["subject"] is None
    assert s["topics"][0]["meeting_count"] == 2 and s["next_week"][0]["occurred_on"] == "2026-12-08"
    assert s["next_week"][0]["start_time"] == "5:30 PM" and s["next_week"][0]["location"] == "Council Chamber"
    assert s["decisions"][0]["start_time"] is None and s["decisions"][0]["location"] is None
    assert s["meetings"][0]["start_time"] is None and s["topics"][0]["location"] is None
    assert s["analysed_since"] == []
    assert conn.calls[0][1] == ("sherborn_2501761380", date(2026, 11, 30))


def test_quiet_week_points_to_the_last_week_with_meetings(monkeypatch) -> None:
    edition = _edition(date(2026, 11, 23), meetings=0, decisions=0, pending=0, upcoming=0, last_meeting=date(2026, 11, 9))
    r = _get(monkeypatch, FakeConn(edition=edition, lines=[]), "/api/editions/sherborn_2501761380/2026-11-23")
    body = r.json()
    assert r.status_code == 200 and body["is_quiet"] is True
    assert body["last_meeting_week_start"] == "2026-11-09"
    assert body["sections"]["meetings"] == []


def test_county_rollup_lines_name_their_government(monkeypatch) -> None:
    edition = _edition(date(2026, 11, 30), kind="county_rollup", name="Middlesex County, Massachusetts")
    lines = [
        _line("meetings", "meeting", 1, "m-c", frm="middlesex_25017", frm_name="Middlesex County, Massachusetts"),
        _line("meetings", "meeting", 2, "m-nr", frm="north_reading_2501748955", frm_name="North Reading, Massachusetts"),
    ]
    r = _get(monkeypatch, FakeConn(edition=edition, lines=lines), "/api/editions/middlesex_25017/2026-11-30")
    body = r.json()
    assert body["edition_kind"] == "county_rollup"
    assert [l["from_name"] for l in body["sections"]["meetings"]] == [
        "Middlesex County, Massachusetts", "North Reading, Massachusetts",
    ]


def test_previous_and_next_skip_weeks_with_no_edition(monkeypatch) -> None:
    # #3518: before the launch week only weeks with a recorded meeting have an edition, so the edition before the
    # launch week can be months back. The route passes on what the query found; it never computes week - 7.
    edition = _edition(date(2026, 12, 7), meetings=0, decisions=0, pending=0, prev=date(2026, 9, 14),
                       nxt=None, last_meeting=date(2026, 9, 14))
    conn = FakeConn(edition=edition, lines=[])
    body = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-12-07").json()
    assert body["previous_week_start"] == "2026-09-14" and body["next_week_start"] is None
    sql = conn.calls[0][0]
    assert "max(p.week_start) FROM weekly_edition p" in sql and "min(n.week_start) FROM weekly_edition n" in sql


def test_edition_reports_the_full_topic_count(monkeypatch) -> None:
    lines = [_line("topics", "topic", i, f"t{i}", meeting_count=1) for i in range(1, 11)]
    conn = FakeConn(edition=_edition(date(2026, 11, 30), topics=23), lines=lines)
    body = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-11-30").json()
    assert body["topic_count"] == 23 and len(body["sections"]["topics"]) == 10


def test_unknown_week_is_404(monkeypatch) -> None:
    conn = FakeConn(edition=None)
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-12-01")
    assert r.status_code == 404
    assert all(sql not in (ed.LINES_SQL, ed.LINES_LEGACY_SQL) for sql, _ in conn.calls)


def test_week_must_be_a_date(monkeypatch) -> None:
    assert _get(monkeypatch, FakeConn(), "/api/editions/sherborn_2501761380/last-week").status_code == 422


# #3555: the Places list links a place by its census geoid; the place paper needs the name even with no editions.


def test_list_takes_the_census_geoid_and_answers_the_canonical_id(monkeypatch) -> None:
    conn = FakeConn(
        editions=[_edition(date(2026, 12, 7), name="Tuscaloosa, Alabama")],
        place={"jurisdiction_id": "tuscaloosa_0177256", "display_name": "Tuscaloosa, Alabama"},
    )
    body = _get(monkeypatch, conn, "/api/editions", params={"jurisdiction_id": "0177256"}).json()
    assert conn.place_calls == [("0177256",)]
    assert body["jurisdiction_id"] == "tuscaloosa_0177256" and body["display_name"] == "Tuscaloosa, Alabama"
    assert conn.calls[0][1] == ("tuscaloosa_0177256",)


def test_place_with_no_editions_still_has_its_name(monkeypatch) -> None:
    conn = FakeConn(editions=[], place={"jurisdiction_id": "bucyrus_3910030", "display_name": "Bucyrus, Ohio"})
    body = _get(monkeypatch, conn, "/api/editions", params={"jurisdiction_id": "3910030"}).json()
    assert body == {
        "jurisdiction_id": "bucyrus_3910030", "display_name": "Bucyrus, Ohio", "edition_kind": None, "editions": [],
        "reason": "no editions yet for this place",
    }


def test_edition_takes_the_census_geoid(monkeypatch) -> None:
    conn = FakeConn(
        edition=_edition(date(2026, 12, 7), name="Tuscaloosa, Alabama"), lines=[],
        place={"jurisdiction_id": "tuscaloosa_0177256", "display_name": "Tuscaloosa, Alabama"},
    )
    r = _get(monkeypatch, conn, "/api/editions/0177256/2026-12-07")
    assert r.status_code == 200 and r.json()["jurisdiction_id"] == "tuscaloosa_0177256"
    assert conn.calls[0][1] == ("tuscaloosa_0177256", date(2026, 12, 7))


def test_geoid_lookup_prefers_an_exact_id_then_a_government_with_editions() -> None:
    sql = ed.RESOLVE_ID_SQL
    assert "j.jurisdiction_id = $1 OR j.geoid = $1" in sql
    assert sql.index("(j.jurisdiction_id = $1) DESC") < sql.index("EXISTS (SELECT 1 FROM weekly_edition e")
    assert sql.index("EXISTS (SELECT 1 FROM weekly_edition e") < sql.index("array_position(ARRAY['city'")


# #4584: the website is current; the newsletter is weekly.
BUILT = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)


def _live(week: date, *, meetings=2, decisions=1) -> dict:
    row = _edition(week, meetings=meetings, decisions=decisions, pending=meetings, upcoming=0, topics=0,
                   prev=date(2026, 12, 7))
    row.update(published_at=BUILT, is_live=True)
    return row


def test_list_leaves_out_the_live_week_unless_asked(monkeypatch) -> None:
    conn = FakeConn(editions=[_edition(date(2026, 12, 7))], live=[_live(date(2026, 12, 14))])
    r = _get(monkeypatch, conn, "/api/editions", params={"jurisdiction_id": "sherborn_2501761380"})
    assert [e["week_start"] for e in r.json()["editions"]] == ["2026-12-07"]
    assert r.json()["editions"][0]["is_live"] is False
    assert all(sql != ed.LIVE_SUMMARY_SQL for sql, _ in conn.calls)


def test_list_puts_the_live_week_first_when_asked(monkeypatch) -> None:
    conn = FakeConn(editions=[_edition(date(2026, 12, 7))], live=[_live(date(2026, 12, 14))])
    r = _get(monkeypatch, conn, "/api/editions", params={"jurisdiction_id": "sherborn_2501761380", "include_live": "true"})
    editions = r.json()["editions"]
    assert [(e["week_start"], e["is_live"]) for e in editions] == [("2026-12-14", True), ("2026-12-07", False)]
    assert editions[0]["published_at"].startswith("2026-12-18T09:00:00")


def test_live_week_detail_reads_the_live_lines(monkeypatch) -> None:
    lines = [_line("meetings", "meeting", 1, "m-1", occurred_on=date(2026, 12, 15))]
    conn = FakeConn(edition=None, live=[_live(date(2026, 12, 14))], live_lines=lines)
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-12-14")
    assert r.status_code == 200
    body = r.json()
    assert body["is_live"] is True and body["week_start"] == "2026-12-14"
    assert body["previous_week_start"] == "2026-12-07" and body["next_week_start"] is None
    assert [m["source_id"] for m in body["sections"]["meetings"]] == ["m-1"]


def test_a_week_with_neither_edition_nor_live_lines_is_404(monkeypatch) -> None:
    conn = FakeConn(edition=None, live=[_live(date(2026, 12, 14))])
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-12-21")
    assert r.status_code == 404


def test_live_lines_sql_reads_the_live_table() -> None:
    assert "FROM weekly_edition_live_item i" in ed.LIVE_LINES_SQL
    assert "weekly_edition_live_item_id AS weekly_edition_item_id" in ed.LIVE_LINES_SQL


# ── GET /api/editions/sample (#5489) ─────────────────────────────────────────────────────────────────────────────────


def test_sample_names_one_real_edition_and_its_week(monkeypatch) -> None:
    row = {"jurisdiction_id": "sherborn_2501761380", "display_name": "Sherborn, Massachusetts", "week_start": date(2026, 11, 30)}
    conn = FakeConn(edition=row)
    r = _get(monkeypatch, conn, "/api/editions/sample")
    assert r.status_code == 200
    assert r.json() == {
        "jurisdiction_id": "sherborn_2501761380", "display_name": "Sherborn, Massachusetts",
        "week_start": "2026-11-30", "week_end": "2026-12-06", "reason": None,
    }
    assert conn.calls == [(ed.SAMPLE_SQL, ())]


def test_sample_with_no_edition_is_200_with_a_reason_and_nothing_made_up(monkeypatch) -> None:
    r = _get(monkeypatch, FakeConn(edition=None), "/api/editions/sample")
    assert r.status_code == 200
    assert r.json() == {
        "jurisdiction_id": None, "display_name": None, "week_start": None, "week_end": None, "reason": "no editions yet",
    }


def test_sample_before_the_table_exists_is_the_same_empty_answer(monkeypatch) -> None:
    class NoTable(FakeConn):
        async def fetchrow(self, sql, *a):
            raise ed.asyncpg.exceptions.UndefinedTableError("relation weekly_edition does not exist")

    r = _get(monkeypatch, NoTable(), "/api/editions/sample")
    assert r.status_code == 200 and r.json()["reason"] == "no editions yet" and r.json()["jurisdiction_id"] is None


def test_sample_rule_is_fixed_in_the_query() -> None:
    """The pick is a rule a reader can check, not a choice: place editions that recorded a meeting, the four newest
    weeks, most decisions first, then the newer week, the most meetings and the place id."""
    sql = ed.SAMPLE_SQL
    assert "FROM weekly_edition e JOIN jurisdictions j ON j.jurisdiction_id = e.jurisdiction_id" in sql
    # A school district's edition is kind 'place' too; the link sits beside "your town's weekly email", so only a
    # city or a town is offered.
    assert "e.edition_kind = 'place' AND j.jurisdiction_type IN ('city', 'town') AND NOT e.is_quiet" in sql
    assert "school_district" not in sql and "county" not in sql
    assert "max(w.week_start)" in sql and ") - 21" in sql
    assert "ORDER BY e.decision_count DESC, e.week_start DESC, e.meeting_count DESC, e.jurisdiction_id LIMIT 1" in sql
    # The counts order the rows and are not served: the edition's own page counts late meetings too.
    assert "count" not in sql.split("FROM")[0]


def test_sample_says_500_when_the_read_fails_and_names_no_place(monkeypatch) -> None:
    class Broken(FakeConn):
        async def fetchrow(self, sql, *a):
            raise RuntimeError("connection lost")

    r = _get(monkeypatch, Broken(), "/api/editions/sample")
    assert r.status_code == 500
    assert "jurisdiction_id" not in r.text


def test_sample_is_not_read_as_a_place_and_a_week(monkeypatch) -> None:
    """/sample has one segment, so it can't be taken for /{jurisdiction_id}/{week_start}; the place lookup isn't asked."""
    conn = FakeConn(edition=None)
    _get(monkeypatch, conn, "/api/editions/sample")
    assert conn.place_calls == []


def test_lines_go_through_the_privacy_filter(monkeypatch) -> None:
    """#5551; every name and address here is made up."""
    from api import privacy_redaction as pr

    by_place, by_state = pr.build_official_index(
        [{"state_code": "MA", "jurisdiction": "Sherborn", "full_name": "Alex Thistlewood", "office": "government"}]
    )
    monkeypatch.setattr(pr, "_cache", {"at": pr.time.monotonic(), "loaded_at": pr.time.monotonic(), "ok": True, "by_place": by_place, "by_state": by_state})
    place = {"state_code": "MA", "jurisdiction_name": "Sherborn"}
    lines = [
        {
            **_line("decisions", "decision", 1, "d1", title="Patio permit at 4127 Elmwood deferred two weeks",
                    summary="<mark>Permit</mark> for Dana Quillfeather. Alex Thistlewood voted yes."),
            **place,
            "decision_statement": "The board deferred the patio permit for the home at 4127 Elmwood Drive.",
        },
        {**_line("meetings", "meeting", 1, "m1", title="Select Board"), **place, "decision_statement": None},
    ]
    conn = FakeConn(edition=_edition(date(2026, 11, 30)), lines=lines)
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-11-30")
    assert r.status_code == 200
    decision = r.json()["sections"]["decisions"][0]
    assert decision["title"] == "Patio permit at an address (not shown) deferred two weeks"
    assert decision["summary"] == "<mark>Permit</mark> for Dana Q. Alex Thistlewood voted yes."
    assert not {"decision_statement", "state_code", "jurisdiction_name"} & set(decision)
    assert r.json()["sections"]["meetings"][0]["title"] == "Select Board"


def test_a_school_districts_lines_give_no_name_at_all(monkeypatch) -> None:
    """#5551: the government's type says school even when its name doesn't. The name is made up."""
    from api import privacy_redaction as pr

    monkeypatch.setattr(pr, "_cache", {"at": pr.time.monotonic(), "loaded_at": pr.time.monotonic(), "ok": True, "by_place": {}, "by_state": {}})
    line = {
        **_line("decisions", "decision", 1, "d1", title="Transfer approved for Dana Quillfeather"),
        "state_code": "MA", "jurisdiction_name": "Sherborn", "jurisdiction_type": "school_district",
        "decision_statement": None,
    }
    conn = FakeConn(edition=_edition(date(2026, 11, 30)), lines=[line])
    r = _get(monkeypatch, conn, "/api/editions/sherborn_2501761380/2026-11-30")
    served = r.json()["sections"]["decisions"][0]
    assert served["title"] == "Transfer approved for [name]"
    assert "jurisdiction_type" not in served


def test_every_edition_query_reads_what_the_filter_needs() -> None:
    """The live week and the older-table fallbacks are built from one another, so each is checked."""
    from api.routes import editions

    for name in ("LINES_SQL", "LIVE_LINES_SQL", "LINES_LEGACY_SQL", "LIVE_LINES_LEGACY_SQL"):
        sql = getattr(editions, name)
        for part in ("d.decision_statement", "j.state_code", "j.name AS jurisdiction_name", "j.jurisdiction_type", "i.body_name"):
            assert part in sql, (name, part)
