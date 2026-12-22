"""Unit tests for GET /api/internet-archive-meetings (#4889)."""

from __future__ import annotations

from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from api.main import app


def _make_pool(total: int, rows: list[dict]):
    conn = AsyncMock()
    conn.fetchval = AsyncMock(return_value=total)
    conn.fetch = AsyncMock(return_value=rows)
    acq = MagicMock()
    acq.__aenter__ = AsyncMock(return_value=conn)
    acq.__aexit__ = AsyncMock(return_value=None)
    pool = MagicMock()
    pool.acquire = MagicMock(return_value=acq)
    return pool, conn


@pytest.mark.asyncio
async def test_list_internet_archive_meetings_returns_rows():
    sample = [
        {
            "identifier": "atl26ga-Finance_Executive_Committee_Meeting-T9-0iQL58xE",
            "jurisdiction_id": "atlanta_1304000",
            "source_url": "https://archive.org/details/atl26ga-Finance_Executive_Committee_Meeting-T9-0iQL58xE",
            "embed_url": "https://archive.org/embed/atl26ga-Finance_Executive_Committee_Meeting-T9-0iQL58xE",
            "title": "Finance/Executive Committee Meeting",
            "meeting_date": date(2026, 12, 17),
            "creator": "ATL26",
            "youtube_video_id": "T9-0iQL58xE",
            "youtube_url": "https://www.youtube.com/watch?v=T9-0iQL58xE",
            "match_method": "uploader_seed",
            "in_meeting_video_jurisdiction": False,
            "has_transcript": False,
            "summary_status": "none",
        }
    ]
    pool, _ = _make_pool(1, sample)
    with patch("api.routes.internet_archive_meetings.get_db_pool", new=AsyncMock(return_value=pool)):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(
                "/api/internet-archive-meetings",
                params={"jurisdiction_id": "atlanta_1304000", "since": "2026-11-20", "limit": 50},
            )
    assert resp.status_code == 200
    body = resp.json()
    assert body["jurisdiction_id"] == "atlanta_1304000"
    assert body["total"] == 1
    assert body["meetings"][0]["has_transcript"] is False
    assert body["meetings"][0]["summary_status"] == "none"
    assert body["meetings"][0]["source_url"].startswith("https://archive.org/details/")


@pytest.mark.asyncio
async def test_list_internet_archive_meetings_table_missing_returns_empty():
    import asyncpg

    conn = AsyncMock()
    conn.fetchval = AsyncMock(side_effect=asyncpg.UndefinedTableError("relation meeting_internet_archive does not exist"))
    acq = MagicMock()
    acq.__aenter__ = AsyncMock(return_value=conn)
    acq.__aexit__ = AsyncMock(return_value=None)
    pool = MagicMock()
    pool.acquire = MagicMock(return_value=acq)
    with patch("api.routes.internet_archive_meetings.get_db_pool", new=AsyncMock(return_value=pool)):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/api/internet-archive-meetings", params={"jurisdiction_id": "atlanta_1304000"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    assert resp.json()["meetings"] == []
