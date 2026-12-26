"""Tests for GET /api/places/{jurisdiction_id}/decisions (#3354)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch

import asyncpg
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import place_decisions


def _make_client() -> TestClient:
    app = FastAPI()
    app.include_router(place_decisions.router, prefix="/api")
    return TestClient(app)


class _FakeConn:
    def __init__(self, rows=None, error=None):
        self._rows = rows or []
        self._error = error
        self.calls: list[tuple] = []

    async def fetch(self, sql, *params):
        self.calls.append((sql, params))
        if self._error is not None:
            raise self._error
        return self._rows


class _FakeAcquire:
    def __init__(self, conn):
        self._conn = conn

    async def __aenter__(self):
        return self._conn

    async def __aexit__(self, *_):
        return False


class _FakePool:
    def __init__(self, conn):
        self._conn = conn

    def acquire(self):
        return _FakeAcquire(self._conn)


def _sample_row(**overrides):
    row = {
        "meeting_decision_item_id": "abc123",
        "video_id": "vid1",
        "item_id": "I9",
        "title": "Contract with KNA Builders for River Run Park maintenance building ($505,000)",
        "result": "passed",
        "ayes": 4,
        "nays": 0,
        "is_split": False,
        "amount_usd": Decimal(505000),
        "location_text": ["River Run Park"],
        "location_lat": None,
        "location_lon": None,
        "businesses": ["KNA Builders Incorporated"],
        "topic_id": None,
        "topic_query_id": None,
        "topic_title": None,
        "start_seconds": 1245,
        "meeting_date": date(2026, 5, 4),
        "jurisdiction_id": "northport_0155200",
        "state_code": "AL",
        "state": "Alabama",
        "video_url": "https://www.youtube.com/watch?v=vid1",
        "total": 1,
        "close_count": 0,
    }
    row.update(overrides)
    return row


def test_place_decisions_returns_contract_fields() -> None:
    conn = _FakeConn(rows=[_sample_row()])
    with patch("api.routes.place_decisions.get_db_pool", new=AsyncMock(return_value=_FakePool(conn))):
        client = _make_client()
        resp = client.get("/api/places/northport_0155200/decisions?filter=all")
    assert resp.status_code == 200
    body = resp.json()
    assert body["jurisdiction_id"] == "northport_0155200"
    assert body["filter"] == "all"
    assert body["total"] == 1
    assert body["close_count"] == 0
    item = body["items"][0]
    assert item["amount_usd"] == 505000.0
    assert item["location_text"] == ["River Run Park"]
    assert item["location_lat"] is None
    assert item["businesses"] == ["KNA Builders Incorporated"]
    assert item["meeting_date"] == "2026-05-04"
    assert item["video_url"] == "https://www.youtube.com/watch?v=vid1"
    assert conn.calls[0][1][0] == "northport_0155200"
    assert conn.calls[0][1][1] == "all"
    sql = conn.calls[0][0]
    # #4876: civicsearch_topic has `name`, not `title`.
    assert "t.name AS topic_title" in sql
    assert "t.title" not in sql


def test_place_decisions_close_filter_passed_to_sql() -> None:
    conn = _FakeConn(rows=[_sample_row(result="failed", ayes=2, nays=3, is_split=True, close_count=1)])
    with patch("api.routes.place_decisions.get_db_pool", new=AsyncMock(return_value=_FakePool(conn))):
        client = _make_client()
        resp = client.get("/api/places/northport_0155200/decisions?filter=close&limit=25")
    assert resp.status_code == 200
    body = resp.json()
    assert body["filter"] == "close"
    assert body["close_count"] == 1
    assert body["items"][0]["is_split"] is True
    assert conn.calls[0][1][1] == "close"
    assert conn.calls[0][1][2] == 25


def test_place_decisions_handles_missing_table_gracefully() -> None:
    conn = _FakeConn(error=asyncpg.UndefinedTableError("meeting_decision_item"))
    with patch("api.routes.place_decisions.get_db_pool", new=AsyncMock(return_value=_FakePool(conn))):
        client = _make_client()
        resp = client.get("/api/places/northport_0155200/decisions")
    assert resp.status_code == 200
    assert resp.json() == {
        "jurisdiction_id": "northport_0155200",
        "filter": "all",
        "items": [],
        "total": 0,
        "close_count": 0,
    }


def test_place_decisions_rejects_invalid_filter() -> None:
    client = _make_client()
    resp = client.get("/api/places/northport_0155200/decisions?filter=bogus")
    assert resp.status_code == 422


def test_place_decisions_mounted_on_main_app() -> None:
    from api.main import app as main_app

    paths = {getattr(r, "path", "") for r in main_app.routes}
    assert "/api/places/{jurisdiction_id}/decisions" in paths


def test_place_decisions_redacts_private_applicant_and_home_address() -> None:
    from core_lib.privacy import official_name_key, place_key

    pk = place_key("AL", "Northport")
    snapshot = ({pk: frozenset({official_name_key("Robert Chen")})}, {})
    row = _sample_row(
        jurisdiction_name="Northport",
        title="Variance request by Jane Doe at 412 Elm Street",
        location_text=["412 Elm Street"],
        location_lat=33.23,
        location_lon=-87.58,
        businesses=[],
    )
    conn = _FakeConn(rows=[row])
    with (
        patch("api.routes.place_decisions.get_db_pool", new=AsyncMock(return_value=_FakePool(conn))),
        patch("api.routes.place_decisions.ensure_officials", new=AsyncMock()),
        patch("api.routes.place_decisions.current_officials_snapshot", return_value=snapshot),
    ):
        resp = _make_client().get("/api/places/northport_0155200/decisions?filter=all")
    assert resp.status_code == 200
    item = resp.json()["items"][0]
    assert item["title"] == "Variance request by Jane D. at (address removed)"
    assert "Jane Doe" not in item["title"]
    assert "412 Elm" not in item["title"]
    assert item["location_text"] == []
    assert item["location_lat"] is None
    assert item["location_lon"] is None
    assert "jurisdiction_name" not in item


def test_place_decisions_keeps_public_officials_and_business_addresses() -> None:
    from core_lib.privacy import official_name_key, place_key

    pk = place_key("AL", "Northport")
    snapshot = ({pk: frozenset({official_name_key("Robert Chen")})}, {})
    official_row = _sample_row(
        meeting_decision_item_id="off1",
        jurisdiction_name="Northport",
        title="Appointment of Robert Chen to Planning Commission",
        location_text=[],
        businesses=[],
    )
    business_row = _sample_row(
        meeting_decision_item_id="biz1",
        jurisdiction_name="Northport",
        title="Liquor license for Acme Grill LLC at 120 Main Street",
        location_text=["120 Main Street"],
        location_lat=33.21,
        location_lon=-87.57,
        businesses=["Acme Grill LLC"],
    )
    conn = _FakeConn(rows=[official_row, business_row])
    with (
        patch("api.routes.place_decisions.get_db_pool", new=AsyncMock(return_value=_FakePool(conn))),
        patch("api.routes.place_decisions.ensure_officials", new=AsyncMock()),
        patch("api.routes.place_decisions.current_officials_snapshot", return_value=snapshot),
    ):
        resp = _make_client().get("/api/places/northport_0155200/decisions?filter=all")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert items[0]["title"] == "Appointment of Robert Chen to Planning Commission"
    assert items[1]["title"] == "Liquor license for Acme Grill LLC at 120 Main Street"
    assert items[1]["location_text"] == ["120 Main Street"]
    assert items[1]["location_lat"] == 33.21
    assert items[1]["location_lon"] == -87.57
