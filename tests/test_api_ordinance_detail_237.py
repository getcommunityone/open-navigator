"""GET /api/ordinances/{local_legislation_id} (CORE-1.1.3, #237): one ordinance from local_legislation, with its actions."""
from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import ordinances as od

UID = "0" * 32


class _Conn:
    def __init__(self, row=None, actions=None, missing=False, broken=False, actions_missing=False):
        self.actions_missing = actions_missing
        self.row = row
        self.actions = actions or []
        self.missing = missing
        self.broken = broken
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    def _check(self):
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if self.broken:
            raise RuntimeError("connection reset")

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._check()
        return self.row

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        self._check()
        if self.actions_missing:
            raise asyncpg.exceptions.UndefinedTableError("local_legislation_action")
        return self.actions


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


def _get(monkeypatch, conn: _Conn, uid: str = UID) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(od, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(od.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(f"/api/ordinances/{uid}")

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    # A test fixture, not a real ordinance.
    base = {
        "local_legislation_id": UID, "item_subtype": "ordinance", "jurisdiction_id": "example_city__0100000",
        "jurisdiction_name": "Example City", "state_code": "ZZ", "identifier": "Ordinance 4343",
        "title": "An example ordinance", "status": "passed", "status_raw": "Adopted",
        "source_url": "https://example.org/meetings/1", "introduced_date": date(2026, 1, 5),
        "final_action_date": date(2026, 2, 2),
    }
    base.update(kw)
    return base


def _action(**kw) -> dict[str, Any]:
    base = {
        "local_legislation_action_id": "a1", "meeting_date": date(2026, 1, 5), "action": "first_reading",
        "yes_count": None, "no_count": None, "action_text": "First reading", "source": "openpublica",
        "meeting_id": "op-1", "event_meeting_id": None,
    }
    base.update(kw)
    return base


def test_detail_serves_status_and_actions_from_local_legislation(monkeypatch) -> None:
    conn = _Conn(
        row=_row(),
        actions=[
            _action(),
            _action(local_legislation_action_id="a2", meeting_date=date(2026, 2, 2), action="adopted", yes_count=5,
                    no_count=0, action_text=" ", source="event_bill", meeting_id=None, event_meeting_id=77),
        ],
    )
    r = _get(monkeypatch, conn)
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True
    assert body["ordinance"] == {
        "local_legislation_id": UID, "item_subtype": "ordinance", "jurisdiction_id": "example_city__0100000",
        "jurisdiction_name": "Example City", "state_code": "ZZ", "identifier": "Ordinance 4343",
        "title": "An example ordinance", "status": "passed", "status_raw": "Adopted",
        "source_url": "https://example.org/meetings/1", "introduced_date": "2026-01-05",
        "final_action_date": "2026-02-02",
    }
    assert [a["local_legislation_action_id"] for a in body["actions"]] == ["a1", "a2"]
    second = body["actions"][1]
    assert second["yes_count"] == 5 and second["no_count"] == 0 and second["event_meeting_id"] == 77
    assert second["action_text"] is None  # blank words are missing, not an empty string
    assert conn.calls[0] == (od._ORDINANCE_SQL, (UID,)) and conn.calls[1] == (od._ACTIONS_SQL, (UID,))


def test_a_status_the_actions_dont_settle_stays_null_with_the_source_words_kept(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(row=_row(status=None, status_raw="Tabled"))).json()
    assert body["ordinance"]["status"] is None and body["ordinance"]["status_raw"] == "Tabled"


def test_only_an_http_source_link_is_passed_on(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(row=_row(source_url="javascript:alert(1)"))).json()
    assert body["ordinance"]["source_url"] is None


def test_unknown_id_or_a_resolution_is_404_and_skips_the_actions(monkeypatch) -> None:
    conn = _Conn(row=None)
    assert _get(monkeypatch, conn).status_code == 404
    assert len(conn.calls) == 1
    assert "item_type = 'ordinance'" in od._ORDINANCE_SQL


def test_unpublished_relations_are_an_explicit_unavailable_state(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True))
    assert r.status_code == 200
    assert r.json() == {"available": False, "ordinance": None, "actions": [], "actions_available": True}


def test_an_unpublished_actions_table_is_reported_not_shown_as_no_actions(monkeypatch) -> None:
    body = _get(monkeypatch, _Conn(row=_row(), actions_missing=True)).json()
    assert body["available"] is True and body["ordinance"]["identifier"] == "Ordinance 4343"
    assert body["actions"] == [] and body["actions_available"] is False


def test_a_database_failure_is_503(monkeypatch) -> None:
    assert _get(monkeypatch, _Conn(broken=True)).status_code == 503


def test_reads_local_legislation_not_the_retired_ordinance_marts() -> None:
    """#237, owner 2026-12-16: local_legislation replaces ordinances and ordinance_amendments."""
    assert "FROM local_legislation\n" in od._ORDINANCE_SQL
    assert "FROM local_legislation_action" in od._ACTIONS_SQL
    assert "ORDER BY meeting_date NULLS LAST, local_legislation_action_id" in od._ACTIONS_SQL
    for sql in (od._ORDINANCE_SQL, od._ACTIONS_SQL):
        assert "ordinance_amendments" not in sql and "FROM ordinances" not in sql
