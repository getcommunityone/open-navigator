"""GET /api/topics/question-counts (#5385): questions per topic slug, for the Data Maps Explorer tile's count.

The DB layer is mocked; rows are test stand-ins, not warehouse figures.
"""

from __future__ import annotations

import asyncio

import httpx
from fastapi import FastAPI

from api.routes import topic_question_readings as tqr


class _Pool:
    def acquire(self):
        return self

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def fetch(self, sql):
        assert "FROM topic_question" in sql
        return [{"topic_slug": "data-centers", "questions": 3}]


def test_counts_are_keyed_by_topic_slug(monkeypatch):
    async def pool():
        return _Pool()

    monkeypatch.setattr(tqr, "get_db_pool", pool)
    app = FastAPI()
    app.include_router(tqr.router, prefix="/api")

    async def get():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/api/topics/question-counts")

    response = asyncio.run(get())
    assert response.status_code == 200
    assert response.json() == {"data-centers": 3}
