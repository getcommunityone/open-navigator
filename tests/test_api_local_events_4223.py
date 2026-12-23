"""Events in a place (#4223): the scope each list covers, what it counts, and the empty answers.

The DB layer is mocked; names and dates are test stand-ins, not warehouse values.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import local_events

CITY = {"jurisdiction_id": "testville_0100001", "name": "Testville", "jurisdiction_type": "city", "state_code": "AL"}
ROW = {
    "local_event_id": "e1", "host_kind": "venue", "host_name": "Test Hall", "title": "A show", "event_date": date(2031, 4, 1),
    "date_inferred": True, "start_time": "19:00", "location": "Test Hall", "ticket_url": None,
    "source_url": "https://example.gov/shows", "fetched_at": datetime(2031, 1, 1, tzinfo=UTC),
    "jurisdiction_id": "testville_0100001", "place_name": "Testville", "state_code": "AL", "total": 7,
}  # fmt: skip


class _Conn:
    def __init__(
        self,
        place: Any = None,
        rows: list[Any] | None = None,
        error: Exception | None = None,
        execute_errors: list[Exception | None] | None = None,
    ) -> None:
        self.place, self.rows, self.error = place, rows or [], error
        self.execute_errors = list(execute_errors or [])
        self.fetched: list[tuple[str, tuple[Any, ...]]] = []
        self.executed: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        return self.place

    async def fetch(self, sql: str, *params: Any) -> Any:
        self.fetched.append((sql, params))
        if self.error:
            raise self.error
        return self.rows

    async def execute(self, sql: str, *params: Any) -> Any:
        self.executed.append((sql, params))
        if self.execute_errors:
            err = self.execute_errors.pop(0)
            if err is not None:
                raise err
        return "OK"

    def acquire(self) -> _Conn:
        return self

    async def __aenter__(self) -> _Conn:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, path: str, params: dict[str, Any] | None = None) -> httpx.Response:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(local_events, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(local_events.router, prefix="/api")

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.get(path, params=params)

        return asyncio.run(call())

    return _get


def test_a_place_lists_only_its_own_upcoming_events(get) -> None:
    conn = _Conn(CITY, [ROW])
    body = get(conn, "/api/places/testville_0100001/events").json()
    sql, params = conn.fetched[0]
    assert "coalesce(e.event_end_date, e.event_date) >= current_date" in sql and "e.jurisdiction_id = $1" in sql
    assert params == ("testville_0100001", 100)
    assert body["total"] == 7 and body["jurisdiction_id"] == "testville_0100001"
    assert body["events"][0]["title"] == "A show" and "total" not in body["events"][0]


def test_an_unknown_place_is_404_and_a_bad_id_422(get) -> None:
    assert get(_Conn(None), "/api/places/nowhere_1/events").status_code == 404
    assert get(_Conn(CITY), "/api/places/bad id;/events").status_code == 422


def test_a_state_and_a_kind_narrow_the_list(get) -> None:
    conn = _Conn(rows=[ROW])
    get(conn, "/api/events", {"state": "al", "kind": "venue", "limit": 5})
    sql, params = conn.fetched[0]
    assert params == ("AL", "venue", 5)
    assert "e.state_code = $1" in sql and "e.host_kind = $2" in sql


def test_a_city_is_matched_to_one_government(get) -> None:
    conn = _Conn(CITY, [ROW])
    assert get(conn, "/api/events", {"state": "AL", "city": "Testville"}).json()["jurisdiction_id"] == "testville_0100001"
    assert conn.fetched[0][1][0] == "testville_0100001"


def test_an_unknown_city_is_empty_and_never_falls_back_to_the_state(get) -> None:
    conn = _Conn(None, [ROW])
    assert get(conn, "/api/events", {"state": "AL", "city": "Nowhere"}).json()["events"] == []
    assert conn.fetched == []


def test_a_city_needs_its_state(get) -> None:
    assert get(_Conn(), "/api/events", {"city": "Testville"}).status_code == 422
    assert get(_Conn(), "/api/events", {"state": "Alabama"}).status_code == 422


def test_a_table_not_published_yet_is_an_empty_list(get) -> None:
    conn = _Conn(CITY, error=asyncpg.exceptions.UndefinedTableError("no local_event"))
    res = get(conn, "/api/places/testville_0100001/events")
    assert res.status_code == 200 and res.json()["total"] == 0


def test_the_mart_leaves_out_religious_hosts_and_shows_off_the_calendar() -> None:
    sql = (Path(__file__).parents[1] / "dbt_project/models/marts/local_event.sql").read_text()
    assert "not like 'X%'" in sql and "v.on_calendar" in sql


def test_empty_place_events_records_coverage_gap(get) -> None:
    conn = _Conn(CITY, rows=[])
    res = get(conn, "/api/places/testville_0100001/events")
    assert res.status_code == 200 and res.json()["total"] == 0
    assert len(conn.executed) == 1
    sql, params = conn.executed[0]
    assert "bronze.local_event_coverage_gap" in sql
    assert "ON CONFLICT (jurisdiction_id) DO UPDATE" in sql
    assert params == ("testville_0100001", "AL", "Testville")


def test_empty_place_events_creates_gap_table_on_first_run(get) -> None:
    conn = _Conn(CITY, rows=[], execute_errors=[asyncpg.exceptions.UndefinedTableError("missing table"), None, None])
    res = get(conn, "/api/places/testville_0100001/events")
    assert res.status_code == 200 and res.json()["total"] == 0
    assert len(conn.executed) == 3
    assert "CREATE TABLE IF NOT EXISTS bronze.local_event_coverage_gap" in conn.executed[1][0]
    assert "INSERT INTO bronze.local_event_coverage_gap" in conn.executed[2][0]


def test_non_empty_place_events_does_not_record_coverage_gap(get) -> None:
    conn = _Conn(CITY, rows=[ROW])
    res = get(conn, "/api/places/testville_0100001/events")
    assert res.status_code == 200 and res.json()["total"] == 7
    assert conn.executed == []


def test_coverage_gap_write_failure_never_breaks_events_response(get) -> None:
    conn = _Conn(CITY, rows=[], execute_errors=[RuntimeError("read-only role")])
    res = get(conn, "/api/places/testville_0100001/events")
    assert res.status_code == 200 and res.json()["total"] == 0


def test_ticketmaster_shows_are_served_only_at_public_venues_4556(get) -> None:
    # Owner, 2026-12-18: Ticketmaster events only at our public venues, never at a business.
    sql = (Path(__file__).parents[1] / "dbt_project/models/marts/local_event.sql").read_text()
    branch = sql[sql.index("'ticketmaster'::text") :]
    assert "t.is_public_venue" in branch and "t.on_latest_read" in branch
    assert "'canceled'" in branch and "ve.on_calendar" in branch
    conn = _Conn(rows=[{**ROW, "host_kind": "ticketmaster"}])
    assert get(conn, "/api/events?state=AL&kind=ticketmaster").status_code == 200


def test_a_repeating_event_is_listed_once_with_its_more_dates_4426(get) -> None:
    conn = _Conn(CITY, [{**ROW, "title": "Farmers Market", "more_dates": 52}])
    body = get(conn, "/api/places/testville_0100001/events").json()
    sql, _ = conn.fetched[0]
    flat = " ".join(sql.split())
    # One row per series (host, place, title), its next date first; later dates are counted, a run's own days are not.
    assert "PARTITION BY e.host_kind, e.host_name, coalesce(e.jurisdiction_id, ''), lower(e.title)" in flat
    assert "WHERE series_n = 1" in flat
    assert "count(*) FILTER (WHERE up.event_date > up.series_first_end)" in flat
    assert body["events"][0]["more_dates"] == 52
