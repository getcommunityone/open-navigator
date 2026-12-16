"""#2762: a place with no government of its own says which town or county governs it (GET /api/jurisdictions/{id}/bodies)."""

from __future__ import annotations

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import api.routes.governing_bodies as gb
from test_api_governing_bodies import FakePool

ARLINGTON_CDP = {
    "jurisdiction_id": "arlington_5103000", "name": "Arlington", "state_code": "VA", "state_name": "Virginia",
    "governing_jurisdiction_id": "arlington_county_51013", "governing_basis": "county",
    "governing_name": "Arlington County",
}
ARLINGTON_COUNTY = {
    "jurisdiction_id": "arlington_county_51013", "name": "Arlington County", "state_code": "VA",
    "state_name": "Virginia", "governing_jurisdiction_id": None, "governing_basis": None, "governing_name": None,
}
BOARD = {
    "governing_body_id": "g-board", "jurisdiction_id": "arlington_county_51013", "body_name": "County Board",
    "body_type": "council", "is_primary": True, "meeting_count": 3, "first_meeting_date": None,
    "last_meeting_date": None,
}


class Conn:
    def __init__(self, pre_governing: bool = False) -> None:
        self.pre_governing = pre_governing
        self.sql: list[str] = []

    async def fetchrow(self, sql, *args):
        self.sql.append(sql)
        if self.pre_governing and "governing_basis," in sql and "NULL::text AS governing_basis" not in sql:
            raise asyncpg.exceptions.UndefinedColumnError('column j.governing_jurisdiction_id does not exist')
        rows = {"arlington_5103000": ARLINGTON_CDP, "5103000": ARLINGTON_CDP, "arlington_county_51013": ARLINGTON_COUNTY}
        row = rows.get(args[0])
        if row and self.pre_governing:
            row = {**row, "governing_jurisdiction_id": None, "governing_basis": None, "governing_name": None}
        return row

    async def fetch(self, sql, *args):
        if "FROM public.governing_body" in sql:
            return [BOARD] if args[0] == "arlington_county_51013" else []
        return []


def _client(monkeypatch, conn):
    async def pool():
        return FakePool(conn)

    monkeypatch.setattr(gb, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(gb.router, prefix="/api")
    return TestClient(app)


def test_community_names_the_county_that_governs_it(monkeypatch):
    conn = Conn()
    data = _client(monkeypatch, conn).get("/api/jurisdictions/5103000/bodies").json()
    assert data["jurisdiction_name"] == "Arlington" and data["bodies"] == []
    assert data["governing_jurisdiction_id"] == "arlington_county_51013"
    assert data["governing_basis"] == "county" and data["governing_name"] == "Arlington County"
    assert "LEFT JOIN public.jurisdictions g" in conn.sql[0]


def test_government_has_no_governing_place(monkeypatch):
    data = _client(monkeypatch, Conn()).get("/api/jurisdictions/arlington_county_51013/bodies").json()
    assert data["governing_jurisdiction_id"] is None and data["governing_name"] is None
    assert [b["body_name"] for b in data["bodies"]] == ["County Board"]


@pytest.mark.parametrize("jid", ["arlington_5103000"])
def test_served_copy_before_2753_still_loads(monkeypatch, jid):
    conn = Conn(pre_governing=True)
    r = _client(monkeypatch, conn).get(f"/api/jurisdictions/{jid}/bodies")
    assert r.status_code == 200 and r.json()["governing_jurisdiction_id"] is None
    assert len(conn.sql) == 2
