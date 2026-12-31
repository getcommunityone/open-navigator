"""#5815: GET /api/coverage/totals, how much is on record, for the top of the Places page and of Home."""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import recorded_coverage as cov

KINDS = [{"kind": "city", "governments": 5}, {"kind": "county", "governments": 2}]


class _Conn:
    """Answers each of the endpoint's queries by the table it reads; an Exception as the answer is raised."""

    def __init__(self, answers: dict[str, Any]):
        self.answers, self.calls = answers, []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append(sql)
        answer = next(v for table, v in self.answers.items() if f"FROM {table}" in sql)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def acquire(self):
        return self


ALL = {
    "jurisdictions": KINDS,
    "recorded_meeting_year": [{"governments": 3, "meetings": 40, "states": 2, "includes_dc": False}],
    "person_government": [{"officials": 9}],
}


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch):
    monkeypatch.setattr(cov, "_totals_cache", None)


def _get(monkeypatch, conn: _Conn) -> httpx.Response:
    async def pool():
        return conn

    monkeypatch.setattr(cov, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(cov.router, prefix="/api")

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get("/api/coverage/totals")

    return asyncio.run(go())


def test_the_kinds_add_up_to_the_governments(monkeypatch):
    body = _get(monkeypatch, _Conn(ALL)).json()
    assert body == {"available": True, "governments": 7, "governments_by_kind": KINDS, "meetings": 40, "officials": 9}


def test_meetings_come_from_the_recorded_meetings_query(monkeypatch):
    """The same query as /recorded-meetings, so a story and the Places page can't disagree (#5103)."""
    conn = _Conn(ALL)
    _get(monkeypatch, conn)
    same, _ = cov.build_coverage_sql(cov.JobClaimScope(level="national"))
    assert same in conn.calls


def test_a_missing_table_is_unknown_not_zero(monkeypatch):
    conn = _Conn({**ALL, "person_government": asyncpg.exceptions.UndefinedTableError("x")})
    body = _get(monkeypatch, conn).json()
    assert body["officials"] is None and body["governments"] == 7 and body["available"] is True
    assert cov._totals_cache is None


def test_nothing_readable_is_unavailable(monkeypatch):
    gone = asyncpg.exceptions.UndefinedTableError("x")
    body = _get(monkeypatch, _Conn(dict.fromkeys(ALL, gone))).json()
    assert body == {"available": False, "governments": None, "governments_by_kind": [], "meetings": None, "officials": None}


def test_a_full_answer_is_kept(monkeypatch):
    _get(monkeypatch, _Conn(ALL))
    second = _Conn(ALL)
    assert _get(monkeypatch, second).json()["governments"] == 7
    assert second.calls == []


def test_a_failure_is_an_error_not_an_empty_answer(monkeypatch):
    assert _get(monkeypatch, _Conn({**ALL, "jurisdictions": RuntimeError("x")})).status_code == 500


def test_only_people_in_local_offices_now():
    assert "p.is_current" in cov.LOCAL_OFFICIALS_SQL
    assert "'committee'" not in cov.LOCAL_OFFICIALS_SQL and "<> 'state'" in cov.LOCAL_OFFICIALS_SQL
