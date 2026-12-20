"""Tests for date windows on GET /api/topics/{topic}/question-readings (#3036)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import asyncpg
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import topic_question_readings as mod


class _FakeConn:
    def __init__(self, *, missing_meeting_table: bool = False) -> None:
        self.missing_meeting_table = missing_meeting_table
        self.calls: list[tuple[str, tuple[Any, ...]]] = []

    async def fetchrow(self, sql: str, *args: Any) -> dict[str, Any]:
        self.calls.append((sql, args))
        return {"topic_id": 7, "query_id": "short-term-rentals"}

    async def fetchval(self, sql: str, *args: Any) -> int:
        self.calls.append((sql, args))
        return 3

    async def fetch(self, sql: str, *args: Any) -> list[dict[str, Any]]:
        self.calls.append((sql, args))
        if "FROM topic_question" in sql and "proposition_slug" in sql:
            return [
                {
                    "proposition_slug": "str-allow",
                    "label": "Allow short-term rentals?",
                    "for_label": "Allow",
                    "against_label": "Restrict",
                }
            ]
        if "FROM topic_meeting_reading" in sql and self.missing_meeting_table:
            raise asyncpg.exceptions.UndefinedTableError(
                'relation "topic_meeting_reading" does not exist'
            )
        if "GROUP BY proposition_slug" in sql:
            return [{"proposition_slug": "str-allow", "sided": 2, "divided": 1}]
        if "AS meetings_found" in sql:
            return [
                {
                    "area_id": "01001",
                    "meetings_read": 2,
                    "public_for": 1,
                    "public_against": 1,
                    "public_both": 0,
                    "public_speakers_for": 1,
                    "public_speakers_against": 1,
                    "official_speakers_for": 0,
                    "official_speakers_against": 0,
                    "includes_openpublica": False,
                    "votes_passed": 0,
                    "votes_failed": 0,
                    "governments": ["Autauga County"],
                    "loaded_at": None,
                    "meetings_found": 3,
                }
            ]
        return []


class _FakeAcquire:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    async def __aenter__(self) -> _FakeConn:
        return self._conn

    async def __aexit__(self, *_exc: object) -> bool:
        return False


class _FakePool:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    def acquire(self) -> _FakeAcquire:
        return _FakeAcquire(self._conn)


def _client(monkeypatch: Any, conn: _FakeConn) -> TestClient:
    async def _pool() -> _FakePool:
        return _FakePool(conn)

    monkeypatch.setattr(mod, "get_db_pool", _pool)
    monkeypatch.setattr(mod, "READINGS_CACHE_TTL_S", 0)
    app = FastAPI()
    app.include_router(mod.router)
    return TestClient(app)


def test_default_window_is_quarter(monkeypatch: Any) -> None:
    conn = _FakeConn()
    res = _client(monkeypatch, conn).get(
        "/topics/short-term-rentals/question-readings?state=AL"
    )
    assert res.status_code == 200
    body = res.json()
    expected_since = (date.today() - timedelta(days=92)).isoformat()
    assert body["window"] == "quarter"
    assert body["since"] == expected_since
    assert any("FROM topic_meeting_reading" in sql for sql, _ in conn.calls)
    # Must never mix all-time topic_place_reason into a narrowed window.
    assert not any("FROM topic_place_reason" in sql for sql, _ in conn.calls)


def test_year_window_uses_366_days(monkeypatch: Any) -> None:
    conn = _FakeConn()
    res = _client(monkeypatch, conn).get(
        "/topics/short-term-rentals/question-readings?state=AL&window=year"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["window"] == "year"
    assert body["since"] == (date.today() - timedelta(days=366)).isoformat()


def test_all_window_uses_topic_place_reading_and_reasons(monkeypatch: Any) -> None:
    conn = _FakeConn()
    res = _client(monkeypatch, conn).get(
        "/topics/short-term-rentals/question-readings?state=AL&window=all"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["window"] == "all"
    assert body["since"] is None
    assert any("FROM topic_place_reading" in sql for sql, _ in conn.calls)
    assert not any("FROM topic_meeting_reading" in sql for sql, _ in conn.calls)
    assert any("FROM topic_place_reason" in sql for sql, _ in conn.calls)


def test_missing_meeting_table_falls_back_honestly_to_all(monkeypatch: Any) -> None:
    conn = _FakeConn(missing_meeting_table=True)
    res = _client(monkeypatch, conn).get(
        "/topics/short-term-rentals/question-readings?state=AL&window=quarter"
    )
    assert res.status_code == 200
    body = res.json()
    assert body["window"] == "all"
    assert body["since"] is None
    assert any("FROM topic_place_reading" in sql for sql, _ in conn.calls)


def test_invalid_window_returns_422(monkeypatch: Any) -> None:
    conn = _FakeConn()
    res = _client(monkeypatch, conn).get(
        "/topics/short-term-rentals/question-readings?window=decade"
    )
    assert res.status_code == 422


def test_window_since_helper() -> None:
    today = date(2026, 12, 19)
    assert mod.window_since("quarter", today) == date(2026, 9, 18)
    assert mod.window_since("year", today) == date(2025, 12, 18)
    assert mod.window_since("all", today) is None
