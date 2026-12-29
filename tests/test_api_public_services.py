"""GET /api/public-services (#2357, #5588): how to use a common public service where a person lives."""

from __future__ import annotations

import asyncio
import datetime as dt
from pathlib import Path
from typing import Any

import asyncpg
import httpx
import pytest
import yaml
from fastapi import FastAPI

from api.routes import public_services as ps


class _Conn:
    def __init__(self, rows=None, missing=False):
        self.rows = rows or []
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, params: dict) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ps, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ps.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/public-services", params=params)

    return asyncio.run(go())


ROW = {
    "jurisdiction_id": "tuscaloosa_0177256",
    "service": "311",
    "service_name": "Tuscaloosa 311",
    "scope": "local",
    "portal_url": "https://www.tuscaloosa.com/tuscaloosa311",
    "steps": ["Dial 311 within City limits, or call 205-248-5311."],
    "documents": None,
    "fees_text": None,
    "phone": "311 or 205-248-5311",
    "source_url": "https://www.tuscaloosa.com/tuscaloosa311",
    "checked_date": dt.date(2026, 12, 7),
    "stale": False,
    "notes": None,
    "state_code": "AL",
    "state": "Alabama",
}


def test_returns_rows_with_source_and_date(monkeypatch):
    conn = _Conn([ROW])
    r = _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256", "service": "311"})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    item = body["items"][0]
    assert item["source_url"] and item["checked_date"] == "2026-12-07" and item["documents"] == []
    assert conn.calls[0][1][:2] == ("tuscaloosa_0177256", "311")


@pytest.mark.parametrize(
    "service", ["local_code", "permits", "business_license", "trash", "short_term_rental", "property_tax"]
)
def test_the_six_services_of_5588_are_accepted(monkeypatch, service):
    conn = _Conn([])
    assert _get(monkeypatch, conn, {"jurisdiction_id": "tuscaloosa_0177256", "service": service}).status_code == 200
    assert conn.calls[0][1][1] == service


def test_a_found_link_has_its_source_and_date_and_empty_lists(monkeypatch):
    found = {
        **ROW, "service": "local_code", "service_name": "Municipal Code",
        "portal_url": "https://library.municode.com/al/tuscaloosa", "source_url": "https://www.tuscaloosa.com/",
        "steps": None, "phone": None, "checked_date": dt.date(2026, 12, 16),
    }
    item = _get(monkeypatch, _Conn([found]), {"jurisdiction_id": "tuscaloosa_0177256"}).json()["items"][0]
    assert item["steps"] == [] and item["documents"] == [] and item["fees_text"] is None and item["phone"] is None
    assert item["source_url"] == "https://www.tuscaloosa.com/" and item["checked_date"] == "2026-12-16"


def test_the_data_contract_lists_the_same_services():
    """The dbt test on public_service_link.service, the seed's and the API's list are one list."""
    root = Path(__file__).resolve().parents[1] / "dbt_project"
    for path, kind in (
        ("models/marts/_schema_public_service_link.yml", "models"),
        ("seeds/_schema_public_service_link_curated.yml", "seeds"),
    ):
        columns = yaml.safe_load((root / path).read_text(encoding="utf-8"))[kind][0]["columns"]
        tests = next(c["tests"] for c in columns if c["name"] == "service")
        accepted = next(t["accepted_values"]["arguments"]["values"] for t in tests if isinstance(t, dict))
        assert tuple(accepted) == ps.SERVICES, path


def test_no_row_is_empty_with_a_note_not_invented(monkeypatch):
    r = _get(monkeypatch, _Conn([]), {"jurisdiction_id": "x_0100000"})
    body = r.json()
    assert body["available"] is True and body["items"] == [] and "No checked source" in body["note"]


def test_unpublished_relation_is_not_available(monkeypatch):
    body = _get(monkeypatch, _Conn(missing=True), {"jurisdiction_id": "x_0100000"}).json()
    assert body["available"] is False and body["items"] == []


def test_bad_service_and_id_are_422(monkeypatch):
    assert _get(monkeypatch, _Conn(), {"jurisdiction_id": "x", "service": "parking"}).status_code == 422
    assert _get(monkeypatch, _Conn(), {"jurisdiction_id": "x y;"}).status_code == 422
