"""A town's public safety stations (#4225). The DB layer is mocked; names are test stand-ins, not warehouse figures."""

from __future__ import annotations

import asyncio
from typing import Any, Self

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import place_public_safety

CITY = {
    "jurisdiction_id": "testville_0100001",
    "name": "Testville",
    "jurisdiction_type": "city",
}


def _station(sid: str, kind: str, name: str) -> dict[str, Any]:
    return {"public_safety_station_id": sid, "station_kind": kind, "name": name, "address": "1 Test St",
            "city": "Testville", "zip": "00000", "latitude": 33.2098765, "longitude": -87.5691234}  # fmt: skip


class _Conn:
    def __init__(self, place: Any, *answers: Any) -> None:
        self.place, self.answers = place, list(answers)
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *params: Any) -> Any:
        return self.place

    async def fetch(self, sql: str, *params: Any) -> Any:
        self.calls.append((sql, params))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def acquire(self) -> _Conn:
        return self

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None


@pytest.fixture
def get(monkeypatch):
    def _get(conn: _Conn, path: str) -> httpx.Response:
        async def pool() -> _Conn:
            return conn

        monkeypatch.setattr(place_public_safety, "get_db_pool", pool)
        app = FastAPI()
        app.include_router(place_public_safety.router, prefix="/api")

        async def call() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                return await client.get(path)

        return asyncio.run(call())

    return _get


def test_a_town_lists_fire_and_ems_first_then_police_by_name(get) -> None:
    rows = [_station("p1", "police", "Testville Police"), _station("f2", "fire_ems", "Station 2"),
            _station("f1", "fire_ems", "Station 1")]  # fmt: skip
    body = get(_Conn(CITY, rows), "/api/places/testville_0100001/public-safety").json()
    assert [s["name"] for s in body["stations"]] == [
        "Station 1",
        "Station 2",
        "Testville Police",
    ]
    assert (body["total"], body["fire_ems"], body["police"]) == (3, 2, 1)
    assert body["stations"][0]["lat"] == 33.20988
    assert "USGS" in body["attribution"] or "Geological Survey" in body["attribution"]


@pytest.mark.parametrize(
    ("kind", "column"),
    [("town", "jurisdiction_id"), ("county", "county_jurisdiction_id")],
)
def test_each_kind_of_place_reads_its_own_column(get, kind: str, column: str) -> None:
    conn = _Conn({**CITY, "jurisdiction_type": kind}, [])
    assert (
        get(conn, "/api/places/testville_0100001/public-safety").json()["stations"]
        == []
    )
    assert f"WHERE {column} = $1" in conn.calls[0][0]


def test_a_state_or_district_has_no_stations_list(get) -> None:
    conn = _Conn({**CITY, "jurisdiction_type": "school_district"})
    body = get(conn, "/api/places/testville_0100001/public-safety").json()
    assert body["total"] == 0 and body["stations"] == [] and conn.calls == []


def test_summary_counts_without_the_list(get) -> None:
    conn = _Conn(
        CITY, [{"station_kind": "fire_ems", "n": 4}, {"station_kind": "police", "n": 1}]
    )
    body = get(conn, "/api/places/testville_0100001/public-safety?summary=true").json()
    assert (body["total"], body["fire_ems"], body["police"]) == (5, 4, 1)
    assert body["stations"] == [] and "count(*)" in conn.calls[0][0]


def test_not_published_yet_is_empty_not_an_error(get) -> None:
    conn = _Conn(CITY, asyncpg.exceptions.UndefinedTableError("public_safety_station"))
    res = get(conn, "/api/places/testville_0100001/public-safety")
    assert res.status_code == 200 and res.json()["total"] == 0


def test_an_unknown_place_is_404(get) -> None:
    assert (
        get(_Conn(None), "/api/places/nowhere_0000000/public-safety").status_code == 404
    )
