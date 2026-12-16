"""POST /api/conversion-events (#2297): one identity-free row per action step, or 422 / 503."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import conversion_events as ce


class _Conn:
    def __init__(self, fail: bool = False):
        self.fail = fail
        self.calls: list[tuple[str, tuple]] = []

    async def execute(self, sql: str, *args: Any):
        if self.fail:
            raise asyncpg.exceptions.InsufficientPrivilegeError("no bronze")
        self.calls.append((sql, args))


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


@pytest.fixture(autouse=True)
def _fresh_table_flag(monkeypatch):
    monkeypatch.setattr(ce, "_table_ready", False)


def _post(monkeypatch, conn, body: dict, headers: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(ce, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ce.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.post(
                "/api/conversion-events", json=body, headers=headers or {}
            )

    return asyncio.run(go())


def _inserts(conn: _Conn) -> list[tuple]:
    return [args for sql, args in conn.calls if sql.strip().startswith("INSERT")]


FULL = {
    "action": "attend",
    "step": "calendar_added",
    "surface": "site",
    "topic_slug": "data-centers",
    "state_code": "AL",
    "jurisdiction_id": "tuscaloosa_0177256",
    "meeting_id": "c" * 32,
    "calendar": "ics",
}


def test_valid_event_is_stored_and_answers_204(monkeypatch):
    conn = _Conn()
    r = _post(monkeypatch, conn, FULL)
    assert r.status_code == 204
    assert r.content == b""
    (row,) = _inserts(conn)
    assert row[1:9] == (
        "attend",
        "calendar_added",
        "site",
        "data-centers",
        "AL",
        "tuscaloosa_0177256",
        "c" * 32,
        "ics",
    )
    assert isinstance(row[0], date)


def test_minimal_event_needs_only_action_step_surface(monkeypatch):
    conn = _Conn()
    r = _post(
        monkeypatch, conn, {"action": "letter", "step": "copied", "surface": "mcp"}
    )
    assert r.status_code == 204
    (row,) = _inserts(conn)
    assert row[1:4] == ("letter", "copied", "mcp")
    assert row[4:9] == (None, None, None, None, None)


@pytest.mark.parametrize(
    "key",
    [
        "name",
        "email",
        "phone",
        "address",
        "ip",
        "user_agent",
        "session_id",
        "user_id",
        "letter",
        "letter_text",
        "stance",
        "points",
        "lat",
        "lon",
        "location",
    ],
)
def test_identity_keys_are_refused_and_nothing_stored(monkeypatch, key):
    conn = _Conn()
    r = _post(monkeypatch, conn, {**FULL, key: "x"})
    assert r.status_code == 422
    assert conn.calls == []


def test_attribute_list_is_closed():
    assert set(ce.ConversionEventIn.model_fields) == set(ce.EVENT_ATTRIBUTES)
    assert ce.ConversionEventIn.model_config.get("extra") == "forbid"


def test_stored_row_carries_no_request_identity(monkeypatch):
    """Headers (IP, user agent, cookies) never reach the row: it holds the body's values and the hour only."""
    conn = _Conn()
    r = _post(
        monkeypatch,
        conn,
        {"action": "call", "step": "number_opened", "surface": "site"},
        headers={
            "User-Agent": "Secret-Agent/1.0",
            "X-Forwarded-For": "203.0.113.7",
            "Cookie": "sid=abc",
        },
    )
    assert r.status_code == 204
    (row,) = _inserts(conn)
    flat = " ".join(str(v) for v in row)
    for leaked in ("Secret-Agent", "203.0.113.7", "sid=abc"):
        assert leaked not in flat
    assert len(row) == 10
    create_sql = conn.calls[0][0].lower()
    for col in ("ip", "user_agent", "session", "user_id", "email", "name text"):
        assert f" {col} " not in create_sql


def test_received_at_is_truncated_to_the_hour():
    now = datetime(2027, 1, 12, 18, 47, 31, 123, tzinfo=timezone.utc)
    row = ce.event_row(
        ce.ConversionEventIn(action="attend", step="opened", surface="site"), now
    )
    assert row[9] == datetime(2027, 1, 12, 18, 0, tzinfo=timezone.utc)
    assert row[0] == date(2027, 1, 12)


@pytest.mark.parametrize(
    "body",
    [
        {
            "action": "letter",
            "step": "number_opened",
            "surface": "site",
        },  # a call step on a letter
        {"action": "vote", "step": "opened", "surface": "site"},
        {"action": "attend", "step": "opened", "surface": "email"},
        {
            "action": "attend",
            "step": "calendar_added",
            "surface": "site",
        },  # calendar missing
        {
            "action": "attend",
            "step": "opened",
            "surface": "site",
            "calendar": "ics",
        },  # calendar off its step
        {
            "action": "attend",
            "step": "calendar_added",
            "surface": "site",
            "calendar": "yahoo",
        },
        {
            "action": "attend",
            "step": "opened",
            "surface": "site",
            "state_code": "Alabama",
        },
        {
            "action": "attend",
            "step": "opened",
            "surface": "site",
            "topic_slug": "Data Centers",
        },
        {
            "action": "attend",
            "step": "opened",
            "surface": "site",
            "jurisdiction_id": "jane@example.com",
        },
        {
            "action": "attend",
            "step": "opened",
            "surface": "site",
            "meeting_id": "123 Main St",
        },
        {"step": "opened", "surface": "site"},
    ],
)
def test_invalid_values_are_refused(monkeypatch, body):
    conn = _Conn()
    assert _post(monkeypatch, conn, body).status_code == 422
    assert conn.calls == []


def test_every_designed_step_is_accepted(monkeypatch):
    for action, steps in ce.ACTION_STEPS.items():
        for step in steps:
            body = {"action": action, "step": step, "surface": "site"}
            if step == "calendar_added":
                body["calendar"] = "google"
            assert _post(monkeypatch, _Conn(), body).status_code == 204, (action, step)


def test_store_unavailable_answers_503(monkeypatch):
    assert _post(monkeypatch, _Conn(fail=True), FULL).status_code == 503


def test_no_database_answers_503(monkeypatch):
    async def pool():
        raise ValueError("no db")

    monkeypatch.setattr(ce, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ce.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.post("/api/conversion-events", json=FULL)

    assert asyncio.run(go()).status_code == 503


def test_pool_that_cannot_connect_answers_503(monkeypatch):
    async def pool():
        raise OSError("connection refused")

    monkeypatch.setattr(ce, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(ce.router)

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.post("/api/conversion-events", json=FULL)

    assert asyncio.run(go()).status_code == 503


def test_table_is_created_once_per_process(monkeypatch):
    conn = _Conn()
    _post(monkeypatch, conn, FULL)
    _post(monkeypatch, conn, FULL)
    creates = [sql for sql, _ in conn.calls if "CREATE TABLE" in sql]
    assert len(creates) == 1
    assert len(_inserts(conn)) == 2
