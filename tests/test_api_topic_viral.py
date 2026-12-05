"""API tests for the Viral topic endpoint (GET /api/topics/100902/meetings, #1887)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import topics


class _FakeConn:
    def __init__(self, total: int, rows: list[dict]) -> None:
        self._total = total
        self._rows = rows

    async def fetchval(self, sql: str, *args: object) -> int:
        return self._total

    async def fetch(self, sql: str, *args: object) -> list[dict]:
        if "event_meeting" in sql:
            return []
        return self._rows


class _FakeAcquire:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    async def __aenter__(self) -> _FakeConn:
        return self._conn

    async def __aexit__(self, *args: object) -> None:
        pass


class _FakePool:
    def __init__(self, conn: _FakeConn) -> None:
        self._conn = conn

    def acquire(self) -> _FakeAcquire:
        return _FakeAcquire(self._conn)


def test_viral_topic_meetings_returns_stars_zscore_and_peak_timestamp() -> None:
    row = {
        "video_id": "abc123",
        "event_title": "City Council Regular Meeting",
        "event_date": date(2026, 12, 1),
        "state_code": "AL",
        "state": "Alabama",
        "city": "Tuscaloosa",
        "jurisdiction_name": "Tuscaloosa",
        "video_url": "https://www.youtube.com/watch?v=abc123",
        "evidence_summary": "40,000 views vs. 300 channel avg (132.3σ · ★★★★★) · Peak moment at 1:42:10 (18 mentions)",
        "viral_level": 5,
        "viral_stars": "★★★★★",
        "view_z_score": Decimal("132.30"),
        "view_count": 40000,
        "channel_mean_views": Decimal("300.00"),
        "view_delta": 39700,
        "peak_timestamp_seconds": 6130,
        "peak_timestamp_label": "1:42:10",
        "peak_timestamp_mentions": 18,
        "peak_timestamp_url": "https://www.youtube.com/watch?v=abc123&t=6130s",
    }
    pool = _FakePool(_FakeConn(1, [row]))

    test_app = FastAPI()
    test_app.include_router(topics.router)

    with patch("api.routes.topics.get_db_pool", new=AsyncMock(return_value=pool)):
        client = TestClient(test_app)
        resp = client.get("/api/topics/100902/meetings?state=AL")

    assert resp.status_code == 200
    body = resp.json()
    assert body["topic_id"] == 100902
    assert body["total"] == 1
    item = body["items"][0]
    assert item["viral_level"] == 5
    assert item["viral_stars"] == "★★★★★"
    assert item["view_z_score"] == 132.3
    assert item["view_count"] == 40000
    assert item["peak_timestamp_label"] == "1:42:10"
    assert item["peak_timestamp_mentions"] == 18
    assert item["peak_timestamp_url"] == "https://www.youtube.com/watch?v=abc123&t=6130s"
