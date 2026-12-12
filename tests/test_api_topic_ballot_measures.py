"""GET /api/topics/{topic}/ballot-measures (#2105): statewide ballot measures tied to a topic."""
from __future__ import annotations

import asyncio
from datetime import date
from decimal import Decimal
from typing import Any

import asyncpg
import httpx
from fastapi import FastAPI

from api.routes import topic_ballot_measures as tbm


class _Conn:
    def __init__(self, rows=None, topic=None, missing=False, legacy=False):
        self.legacy = legacy  # a mart copy without ballot_status / source_scraped_at (#2172)
        self.rows = rows or []
        self.topic = topic if topic is not None else {"topic_id": 100018, "query_id": "homelessness-and-shelters"}
        self.missing = missing
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetch(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        if self.missing:
            raise asyncpg.exceptions.UndefinedTableError("missing")
        if sql is tbm._MEASURES_SQL and self.legacy:
            raise asyncpg.exceptions.UndefinedColumnError("ballot_status")
        return self.rows if sql in (tbm._MEASURES_SQL, tbm._MEASURES_SQL_LEGACY) else []

    async def fetchrow(self, sql: str, *params: Any):
        self.calls.append((sql, params))
        return self.topic if sql is tbm._TOPIC_SQL else None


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


def _get(monkeypatch, conn: _Conn, path: str, params: dict | None = None) -> httpx.Response:
    async def pool():
        return _Pool(conn)

    monkeypatch.setattr(tbm, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tbm.router)

    async def go():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            return await c.get(path, params=params)

    return asyncio.run(go())


def _row(**kw) -> dict[str, Any]:
    base = {
        "ballot_measure_result_id": "m1", "state_code": "CA", "state": "California", "election_year": 2024,
        "election_date": date(2024, 11, 5), "measure_title": "The Homelessness, Drug Addiction and Theft Reduction Act",
        "measure_summary": "Increases penalties.", "measure_type": "Initiative", "ballot_label": "Prop 36",
        "passed": True, "yes_share": Decimal("0.7062"), "source_url": None, "matched_term": "homeless",
    }
    base.update(kw)
    return base


def test_status_from_result_and_date() -> None:
    today = date(2026, 12, 6)
    assert tbm.measure_status(True, None, 1990, today) == "passed"
    assert tbm.measure_status(False, None, 1990, today) == "failed"
    assert tbm.measure_status(None, date(2026, 12, 6), 2026, today) == "upcoming"
    # Past election with no result: never upcoming (the mart's is_upcoming says yes for 1911 rows).
    assert tbm.measure_status(None, date(1911, 11, 7), 1911, today) == "result_not_loaded"
    assert tbm.measure_status(None, None, 2027, today) == "upcoming"
    assert tbm.measure_status(None, None, 2012, today) == "result_not_loaded"


def test_measures_counts_order_and_evidence(monkeypatch) -> None:
    future = date.today().replace(year=date.today().year + 1)
    conn = _Conn(rows=[
        _row(),
        _row(ballot_measure_result_id="m2", state_code="AZ", state="AZ", election_year=2024, passed=True,
             yes_share=Decimal("0.584"), measure_title="Property Tax Refund for Non-Enforcement of Public Nuisance Laws",
             matched_term="illegal camping"),
        _row(ballot_measure_result_id="m3", election_year=1988, election_date=date(1988, 11, 8), passed=False,
             yes_share=Decimal("0.452"), measure_title="Hunger And Homelessness Funding."),
        _row(ballot_measure_result_id="m4", election_year=future.year, election_date=future, passed=None,
             yes_share=None, measure_title="Housing Bonds", source_url="https://example.gov/measure"),
        _row(ballot_measure_result_id="m5", election_year=1911, election_date=date(1911, 11, 7), passed=None,
             yes_share=None, measure_title="Old measure"),
        _row(ballot_measure_result_id="m6", matched_term=None),  # never listed: no evidence
    ])
    r = _get(monkeypatch, conn, "/api/topics/homelessness-and-shelters/ballot-measures")
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is True and body["topic_id"] == 100018
    assert body["total"] == 5 and body["states_with_measures"] == 2
    assert body["counts"] == {"passed": 2, "failed": 1, "upcoming": 1, "result_not_loaded": 1}
    assert [m["ballot_measure_result_id"] for m in body["measures"]] == ["m4", "m2", "m1", "m3", "m5"]
    first, az = body["measures"][0], body["measures"][1]
    assert first["status"] == "upcoming" and first["source_url"] == "https://example.gov/measure"
    assert az["election_year"] == "2024" and az["state"] == "Arizona" and az["yes_share"] == 0.584
    assert az["matched_term"] == "illegal camping"
    assert az["source_url"] == tbm.NCSL_SOURCE_URL and az["source_name"] == tbm.NCSL_SOURCE_NAME
    _, params = next(c for c in conn.calls if c[0] is tbm._MEASURES_SQL)
    assert params == (100018, None)


def test_state_scope_and_limit(monkeypatch) -> None:
    conn = _Conn(rows=[_row(ballot_measure_result_id=f"m{i}", election_year=2000 + i) for i in range(5)])
    r = _get(monkeypatch, conn, "/api/topics/100018/ballot-measures", {"state": "ca", "limit": 2})
    body = r.json()
    assert body["state_code"] == "CA" and body["state"] == "California"
    assert body["total"] == 5 and len(body["measures"]) == 2
    assert body["measures"][0]["election_year"] == "2004"
    _, params = next(c for c in conn.calls if c[0] is tbm._MEASURES_SQL)
    assert params == (100018, "CA")


def test_topic_with_no_measures_is_available_and_empty(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(rows=[], topic={"topic_id": 100500, "query_id": "data-centers"}),
             "/api/topics/data-centers/ballot-measures")
    body = r.json()
    assert r.status_code == 200 and body["available"] is True and body["total"] == 0 and body["measures"] == []


def test_unknown_topic_404_and_bad_state_400(monkeypatch) -> None:
    conn = _Conn()
    conn.topic = None
    assert _get(monkeypatch, conn, "/api/topics/nope/ballot-measures").status_code == 404
    assert _get(monkeypatch, _Conn(), "/api/topics/x/ballot-measures", {"state": "California"}).status_code == 400


def test_unpublished_relation_answers_unavailable(monkeypatch) -> None:
    r = _get(monkeypatch, _Conn(missing=True), "/api/topics/homelessness-and-shelters/ballot-measures")
    assert r.status_code == 200 and r.json()["available"] is False


def test_last_updated_and_mart_status(monkeypatch) -> None:
    from datetime import datetime, timezone

    older = datetime(2026, 5, 24, 12, 0, tzinfo=timezone.utc)
    newer = datetime(2026, 12, 2, 16, 3, tzinfo=timezone.utc)
    conn = _Conn(rows=[
        _row(ballot_status="result_not_loaded", source_scraped_at=older),
        _row(ballot_measure_result_id="m2", ballot_status="upcoming", source_scraped_at=newer),
    ])
    body = _get(monkeypatch, conn, "/api/topics/homelessness-and-shelters/ballot-measures").json()
    assert body["last_updated"] == newer.isoformat()
    assert body["counts"]["upcoming"] == 1 and body["counts"]["result_not_loaded"] == 1


def test_last_updated_is_null_when_unknown_and_legacy_fallback(monkeypatch) -> None:
    conn = _Conn(rows=[_row(election_year=1911, election_date=date(1911, 11, 7), passed=None)], legacy=True)
    body = _get(monkeypatch, conn, "/api/topics/homelessness-and-shelters/ballot-measures").json()
    assert body["available"] is True and body["last_updated"] is None
    assert body["counts"]["result_not_loaded"] == 1 and body["counts"]["upcoming"] == 0
