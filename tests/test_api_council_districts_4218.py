"""GET /api/jurisdictions/{id}/council-districts (#4218): a city's council districts from its own map."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import asyncpg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import council_districts as cd

READ = datetime(2026, 12, 17, 23, 9, tzinfo=UTC)
SQUARE = {
    "type": "Polygon",
    "coordinates": [
        [[-87.6, 33.2], [-87.5, 33.2], [-87.5, 33.3], [-87.6, 33.3], [-87.6, 33.2]]
    ],
}


def district(n, member, vacant=False, pid=None):
    return {
        "council_district_id": f"tuscaloosa_0177256:{n}",
        "district_number": n,
        "district_label": f"District {n}",
        "is_vacant": vacant,
        "member_name": member,
        "person_id": pid,
        "contact_email": "council@city.example.gov",
        "contact_phone": "(205) 555-0100",
        "district_url": f"https://city.example.gov/district-{n}",
        "polling_place": "City Hall",
        "polling_note": "Next Election: March 2029",
        # asyncpg returns jsonb as text without a codec.
        "geometry": json.dumps(SQUARE),
        "label_lat": 33.25,
        "label_lon": -87.55,
        "source_map_url": "https://city.example.gov/council-lookup",
        "read_at": READ,
    }


class FakeConn:
    def __init__(self, known=True, rows=None, published=True):
        self.known, self.rows, self.published = known, rows or [], published

    async def fetchrow(self, sql, *args):
        if self.known and args[0] in ("tuscaloosa_0177256", "0177256"):
            return {"jurisdiction_id": "tuscaloosa_0177256", "name": "Tuscaloosa"}
        return None

    async def fetch(self, sql, *args):
        assert "FROM public.council_district" in sql and args[0] == "tuscaloosa_0177256"
        if not self.published:
            raise asyncpg.exceptions.UndefinedTableError("relation does not exist")
        return self.rows


class FakePool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class _Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False

        return _Ctx()


def client_for(monkeypatch, conn):
    async def fake_pool():
        return FakePool(conn)

    monkeypatch.setattr(cd, "get_db_pool", fake_pool)
    app = FastAPI()
    app.include_router(cd.router, prefix="/api")
    return TestClient(app)


def test_districts_with_members_and_shapes(monkeypatch):
    rows = [district(3, "Richard Henry", pid="p-henry"), district(5, None, vacant=True)]
    r = client_for(monkeypatch, FakeConn(rows=rows)).get(
        "/api/jurisdictions/0177256/council-districts"
    )
    assert r.status_code == 200
    data = r.json()
    assert data["available"] is True and data["jurisdiction_name"] == "Tuscaloosa"
    assert data["source_map_url"] == "https://city.example.gov/council-lookup"
    three, five = data["districts"]
    assert three["member_name"] == "Richard Henry" and three["person_id"] == "p-henry"
    assert three["geometry"] == SQUARE
    # A vacant seat names no one.
    assert five["is_vacant"] is True and five["member_name"] is None


def test_a_place_with_no_map_says_so(monkeypatch):
    data = (
        client_for(monkeypatch, FakeConn(rows=[]))
        .get("/api/jurisdictions/tuscaloosa_0177256/council-districts")
        .json()
    )
    assert (
        data["available"] is False
        and data["districts"] == []
        and data["source_map_url"] is None
    )


def test_not_yet_published_reads_as_no_map(monkeypatch):
    data = (
        client_for(monkeypatch, FakeConn(published=False))
        .get("/api/jurisdictions/0177256/council-districts")
        .json()
    )
    assert data["available"] is False


def test_unknown_place_is_404(monkeypatch):
    r = client_for(monkeypatch, FakeConn(known=False)).get(
        "/api/jurisdictions/nowhere/council-districts"
    )
    assert r.status_code == 404


@pytest.mark.parametrize(
    "path", ["/api/jurisdictions/{jurisdiction_id}/council-districts"]
)
def test_route_is_served_by_the_main_app(path):
    from api.main import app

    assert path in {getattr(r, "path", None) for r in app.routes}
