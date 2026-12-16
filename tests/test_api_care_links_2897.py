"""#2897: GET /api/help/care-links. Links only, the 911 notice first, the phone fallback. The DB layer is a fake."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import care_links as cl

PATH = "/api/help/care-links"
CHECKED = date(2026, 12, 1)


class _Conn:
    def __init__(self, rows=None, error: Exception | None = None):
        self.rows, self.error = rows or [], error
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


class _Acquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_):
        return None


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        return _Acquire(self.conn)


def _get(monkeypatch, conn: _Conn, params: dict[str, Any]) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(cl, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cl.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(PATH, params=params)

    return asyncio.run(go())


def _row(name: str, kind: str, value: str, ccn: str | None = "010001", publisher: str = "health_system") -> dict:
    return {
        "facility_care_link_id": f"{name}:{kind}", "ccn": ccn, "facility_name": name, "jurisdiction_id": "j1",
        "link_kind": kind, "url_or_phone": value, "publisher": publisher, "checked_on": CHECKED,
    }


# Test-only values: example.org addresses and a 555 number, never served.
ER = [
    _row("Test Hospital", "phone", "205-555-0100"),
    _row("Test Hospital", "online_check_in", "https://example.org/check-in"),
    _row("Test Hospital", "er_wait", "https://example.org/er-wait"),
]


def test_links_come_in_order_with_the_911_notice_first(monkeypatch) -> None:
    conn = _Conn(rows=ER)
    body = _get(monkeypatch, conn, {"jurisdiction_id": "j1", "kind": "er"}).json()
    assert body["available"] is True
    assert body["emergency_notice"].startswith("In an emergency, call 911")
    assert "isn't medical advice" in body["not_medical_advice"]
    (fac,) = body["facilities"]
    assert [lk["link_kind"] for lk in fac["links"]] == ["er_wait", "online_check_in", "phone"]
    assert fac["links"][-1]["label"] == "Call to ask if they're running behind"
    assert fac["links"][0]["checked_on"] == "2026-12-01" and fac["fallback"] is None
    sql, params = conn.calls[0]
    assert "checked_on >= current_date - 180" in sql
    assert params == ("j1", ["er_wait", "online_check_in", "phone"])


def test_facility_with_only_a_phone_gets_the_phone_fallback(monkeypatch) -> None:
    rows = [_row("Test Clinic", "phone", "205-555-0199", ccn=None, publisher="facility")]
    (fac,) = _get(monkeypatch, _Conn(rows=rows), {"jurisdiction_id": "j1", "kind": "clinic"}).json()["facilities"]
    assert fac["ccn"] is None
    assert fac["fallback"] == (
        "Test Clinic posts no wait or booking page we could check. Call 205-555-0199 and ask if they're running behind."
    )


def test_no_facility_is_an_honest_empty_list(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(rows=[]), {"jurisdiction_id": "j1"}).json()
    assert body["available"] is True and body["facilities"] == []
    assert body["note"] == "No facility here has wait-time or booking links on record yet."
    assert body["emergency_notice"] == cl.EMERGENCY_NOTICE


def test_unpublished_table_is_unavailable_not_made_up(monkeypatch) -> None:
    conn = _Conn(error=asyncpg.exceptions.UndefinedTableError("facility_care_link"))
    body = _get(monkeypatch, conn, {"jurisdiction_id": "j1"}).json()
    assert body["available"] is False and body["facilities"] == []
    assert body["emergency_notice"] == cl.EMERGENCY_NOTICE


def test_other_errors_still_carry_the_911_notice(monkeypatch) -> None:
    resp = _get(monkeypatch, _Conn(error=RuntimeError("boom")), {"jurisdiction_id": "j1"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is False and body["facilities"] == []
    assert body["emergency_notice"] == cl.EMERGENCY_NOTICE and "couldn't be loaded" in body["note"]


def test_bad_kind_and_missing_place_are_422(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(), {"jurisdiction_id": "j1", "kind": "dentist"}).status_code == 422
    assert _get(monkeypatch, _Conn(), {}).status_code == 422


def test_rows_outside_the_kind_or_blank_are_dropped() -> None:
    rows = [*ER, _row("Test Hospital", "find_care_schedule", "https://example.org/book"), _row("Other", "er_wait", " ")]
    (fac,) = cl.build_facilities(rows, "er")
    assert "find_care_schedule" not in [lk.link_kind for lk in fac.links]
    # with no kind, every kind of link, the wait pages first and the phone last
    (every,) = cl.build_facilities(rows, None)
    assert [lk.link_kind for lk in every.links] == ["er_wait", "online_check_in", "find_care_schedule", "phone"]
