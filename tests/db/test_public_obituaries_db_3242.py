"""#3242: the public obituary search on Postgres (websearch_to_tsquery, ts_headline), on a throwaway database.

The obituary tables are built from the ORM models in a fresh database (``obituary_public_test``) inside the test
cluster; synthetic notices only.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, date, datetime
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.database import get_db
from api.models import Obituary, ObituaryPartner
from api.routes import public_obituaries

pytestmark = pytest.mark.db
DB_NAME = "obituary_public_test"


async def _run(dsn: str, *scripts: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for script in scripts:
            await conn.execute(script)
    finally:
        await conn.close()


@pytest.fixture()
def session(seeded_db):
    asyncio.run(
        _run(
            seeded_db,
            f"DROP DATABASE IF EXISTS {DB_NAME}",
            f"CREATE DATABASE {DB_NAME}",
        )
    )
    dsn = urlunsplit(urlsplit(seeded_db)._replace(path=f"/{DB_NAME}"))
    query = dict(p.split("=", 1) for p in urlsplit(dsn).query.split("&"))
    engine = create_engine(
        f"postgresql+psycopg2://postgres@/{DB_NAME}",
        connect_args={"host": query["host"], "port": query["port"]},
    )
    ObituaryPartner.__table__.create(engine)
    Obituary.__table__.create(engine)
    db = sessionmaker(bind=engine)()
    now = datetime(2026, 12, 10, tzinfo=UTC)
    for slug, name, text in (
        (
            "alpha",
            "Alice Alpha",
            "She loved gardening by the river and taught school for forty years.",
        ),
        ("beta", "Bob Beta", "He built boats and coached the youth league."),
    ):
        db.add(
            Obituary(
                id=uuid.uuid4(),
                slug=slug,
                full_name=name,
                death_date=date(2026, 12, 1),
                submitted_text="private",
                obituary_text=text,
                rights_confirmed=True,
                status="published",
                published_at=now,
                updated_at=now,
            )
        )
    db.commit()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


def _get(db, params: dict) -> httpx.Response:
    app = FastAPI()
    app.include_router(public_obituaries.router, prefix="/api")

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db

    async def go():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://t"
        ) as c:
            return await c.get("/api/v1/public/obituaries", params=params)

    return asyncio.run(go())


def test_full_text_search_stems_and_highlights(session) -> None:
    res = _get(session, {"q": "garden"})  # stems to match "gardening"
    assert res.status_code == 200
    [item] = res.json()["items"]
    assert item["slug"] == "alpha"
    assert "<mark>gardening</mark>" in item["match_snippet"]


def test_search_on_the_name(session) -> None:
    assert [i["slug"] for i in _get(session, {"q": "Bob"}).json()["items"]] == ["beta"]
    assert _get(session, {"q": "zebra"}).json()["total"] == 0
