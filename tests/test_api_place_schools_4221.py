"""A town's schools and older recordings (#4221). The DB layer is mocked; names and figures are test stand-ins."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import place_schools

CITY = {"jurisdiction_id": "testville_0100001", "name": "Testville", "jurisdiction_type": "city"}
DISTRICT = {"jurisdiction_id": "test_school_district_0100009", "name": "Test Schools", "jurisdiction_type": "school_district"}


def _school(n: int, district: str | None) -> dict[str, Any]:
    return {
        "ncessch": str(n), "name": f"School {n}", "school_type": "Regular School", "is_charter": district is None,
        "district_name": "Test Schools", "school_district_jurisdiction_id": district, "address": "1 Test St",
        "city": "Testville", "zip": "00000", "phone": None, "website_url": None, "school_year_start": 2024,
    }  # fmt: skip


def _recording(title: str, body_type: str = "school_board") -> dict[str, Any]:
    return {"video_id": "v1", "body_type": body_type, "body_type_label": "School board", "body_name": title,
            "meeting_date": date(2025, 5, 20), "total": 16}  # fmt: skip


class _Conn:
    def __init__(self, place: Any, *answers: Any) -> None:
        self.place, self.answers = place, list(answers)
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        return self.place

    async def fetchval(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        return self.answers.pop(0)

    async def fetch(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def acquire(self) -> _Conn:
        return self

    async def __aenter__(self) -> _Conn:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, path: str) -> httpx.Response:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(place_schools, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(place_schools.router, prefix="/api")

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                return await client.get(path)

        return asyncio.run(call())

    return _get


def test_a_town_lists_its_schools_and_the_districts_that_run_them(get) -> None:
    did = DISTRICT["jurisdiction_id"]
    info = {"jurisdiction_id": did, "name": "Test Schools", "website_url": None, "meetings": 16, "last_meeting_date": date(2026, 1, 13)}
    conn = _Conn(CITY, [_school(1, did), _school(2, did), _school(3, None)], [info])
    body = get(conn, "/api/places/testville_0100001/schools").json()
    assert "WHERE jurisdiction_id = $1" in conn.calls[0][0]
    assert [d["schools"] for d in body["districts"]] == [2]
    assert body["districts"][0]["meetings"] == 16
    assert len(body["schools"]) == 3 and body["school_year"] == "2024-2025"


@pytest.mark.parametrize(
    ("kind", "column"),
    [("town", "jurisdiction_id"), ("county", "county_jurisdiction_id"), ("school_district", "school_district_jurisdiction_id")],
)
def test_each_kind_of_place_reads_its_own_column(get, kind: str, column: str) -> None:
    conn = _Conn({**CITY, "jurisdiction_type": kind}, [])
    assert get(conn, "/api/places/testville_0100001/schools").json()["schools"] == []
    assert f"WHERE {column} = $1" in conn.calls[0][0]


def test_the_tab_check_reads_only_a_count(get) -> None:
    conn = _Conn(CITY, 26)
    assert get(conn, "/api/places/testville_0100001/schools?summary=true").json() == {
        "total": 26, "districts": [], "schools": [], "school_year": None,
    }  # fmt: skip
    assert "count(*)" in conn.calls[0][0]


def test_the_video_id_pattern_keeps_its_length() -> None:
    # The braces must survive Python's string formatting, or the pattern matches no video.
    assert "{11}$" in place_schools._DISTRICT_SQL


def test_a_state_has_no_school_list(get) -> None:
    conn = _Conn({**CITY, "jurisdiction_type": "state"})
    assert get(conn, "/api/places/testville_0100001/schools").json()["schools"] == []
    assert conn.calls == []


def test_a_district_recording_never_shows_its_title(get) -> None:
    conn = _Conn(DISTRICT, [_recording("Board Meeting: Student of the Month Jamie Doe"), _recording("Finance Committee Meeting", "committee")])
    res = get(conn, f"/api/places/{DISTRICT['jurisdiction_id']}/recordings")
    assert "Jamie" not in res.text
    assert [r["title"] for r in res.json()["recordings"]] == ["School board meeting", "Committee meeting"]
    assert res.json()["total"] == 16


def test_a_city_recording_keeps_its_title(get) -> None:
    conn = _Conn(CITY, [_recording("City Council Meeting", "council")])
    assert get(conn, "/api/places/testville_0100001/recordings").json()["recordings"][0]["title"] == "City Council Meeting"


def test_a_district_lists_only_titles_that_name_a_sitting_of_a_body() -> None:
    strict, loose = (place_schools.recording_filter("m", district=d) for d in (True, False))
    assert "meetings?" in strict and "trustees" in strict
    assert "trustees" not in loose
    assert "m.body_type IS NOT NULL" in strict and "m.body_type IS NOT NULL" in loose


def test_missing_tables_are_empty_and_unknown_places_404(get) -> None:
    missing = asyncpg.exceptions.UndefinedTableError("not here")
    assert get(_Conn(CITY, missing), "/api/places/testville_0100001/schools").json()["schools"] == []
    assert get(_Conn(CITY, missing), "/api/places/testville_0100001/recordings").json()["total"] == 0
    assert get(_Conn(None), "/api/places/nowhere_1/recordings").status_code == 404
    assert get(_Conn(CITY), "/api/places/bad id;/schools").status_code == 422
