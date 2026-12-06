"""Related bills on meeting passages (#1604): SQL column check, clean-skip check, and live-warehouse tests.

Live tests are marked ``@pytest.mark.live`` (run with ``RUN_LIVE_TESTS=1``) and connect to the local warehouse
(``NEON_DATABASE_URL_DEV`` / ``DATABASE_URL``, else ``localhost:5433/open_navigator``), skipping cleanly when the
warehouse or marts are unavailable.
"""

from __future__ import annotations

import asyncio
import os
from typing import Any

import asyncpg
import httpx
import pytest
from fastapi import FastAPI

from api.routes import data_centers
from api.routes import topic_related_bills as trb

_REQUIRED_BILL_COLUMNS = {
    "topic_id",
    "state_code",
    "bill_id",
    "identifier",
    "title",
    "category",
    "status",
    "url",
    "introduced_date",
    "last_action_date",
}


def _warehouse_connect_kwargs() -> tuple[str | None, dict[str, Any]]:
    """Resolve local warehouse connection settings (env DSN first, else localhost:5433)."""
    dsn = os.getenv("NEON_DATABASE_URL_DEV") or os.getenv("DATABASE_URL")
    if dsn:
        return dsn, {"timeout": 3, "server_settings": {"search_path": "public"}}
    return None, {
        "host": os.environ.get("TOPIC_TEST_DB_HOST", "localhost"),
        "port": int(os.environ.get("TOPIC_TEST_DB_PORT", "5433")),
        "user": os.environ.get("POSTGRES_USER", "postgres"),
        "password": os.environ.get("POSTGRES_PASSWORD", ""),
        "database": "open_navigator",
        "timeout": 3,
        "server_settings": {"search_path": "public"},
    }


async def _connect_warehouse() -> asyncpg.Connection:
    dsn, kwargs = _warehouse_connect_kwargs()
    if dsn:
        return await asyncpg.connect(dsn, **kwargs)
    return await asyncpg.connect(**kwargs)


async def _create_warehouse_pool() -> asyncpg.Pool:
    dsn, kwargs = _warehouse_connect_kwargs()
    if dsn:
        return await asyncpg.create_pool(dsn, min_size=1, max_size=2, **kwargs)
    return await asyncpg.create_pool(min_size=1, max_size=2, **kwargs)


def _run_live(fn):
    """Run ``await fn(conn)`` against the local warehouse; skip cleanly when unreachable or marts are absent."""

    async def go():
        try:
            conn = await _connect_warehouse()
        except (TimeoutError, OSError, asyncpg.PostgresError) as e:
            return ("skip", f"warehouse not reachable: {e}")
        try:
            return ("ok", await fn(conn))
        except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.InvalidSchemaNameError) as e:
            return ("skip", f"warehouse table unavailable: {e}")
        finally:
            await conn.close()

    status, value = asyncio.run(go())
    if status == "skip":
        pytest.skip(value)
    return value


def test_related_bills_sql_uses_mart_date_columns() -> None:
    """#1604: RELATED_BILLS_SQL must reference topic_legislation_bill's real date columns."""
    assert "b.introduced_date" in trb.RELATED_BILLS_SQL
    assert "b.last_action_date" in trb.RELATED_BILLS_SQL
    assert "first_action_date" not in trb.RELATED_BILLS_SQL
    assert "latest_action_date" not in trb.RELATED_BILLS_SQL


def test_live_helper_skips_cleanly_when_warehouse_unreachable(monkeypatch) -> None:
    """When the warehouse cannot be reached, the live helper skips rather than failing."""
    monkeypatch.delenv("NEON_DATABASE_URL_DEV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("TOPIC_TEST_DB_HOST", "127.0.0.1")
    monkeypatch.setenv("TOPIC_TEST_DB_PORT", "1")

    async def noop(conn):
        return True

    with pytest.raises(pytest.skip.Exception, match="warehouse not reachable"):
        _run_live(noop)


@pytest.mark.live
def test_live_topic_legislation_bill_columns_match_sql() -> None:
    """The real public.topic_legislation_bill table exposes every column queried by RELATED_BILLS_SQL."""

    async def q(conn):
        rows = await conn.fetch(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'topic_legislation_bill'"
        )
        return {r["column_name"] for r in rows}

    cols = _run_live(q)
    if not cols:
        pytest.skip("public.topic_legislation_bill is not present in this warehouse")
    missing = _REQUIRED_BILL_COLUMNS - cols
    assert not missing, f"topic_legislation_bill missing columns required by RELATED_BILLS_SQL: {sorted(missing)}"


@pytest.mark.live
def test_live_fetch_related_bills_alabama_passages() -> None:
    """fetch_related_bills against localhost:5433 attaches at least one real bill to Alabama data-center passages."""

    async def q(conn):
        rows = await conn.fetch(
            "SELECT video_id, state_code, max(meeting_date) AS meeting_date "
            "FROM data_center_meeting_mention "
            "WHERE state_code = 'AL' AND meeting_date IS NOT NULL "
            "GROUP BY video_id, state_code "
            "ORDER BY max(meeting_date) DESC, video_id "
            "LIMIT 40"
        )
        if not rows:
            return None
        meetings = [(r["video_id"], r["state_code"], r["meeting_date"]) for r in rows]
        return await trb.fetch_related_bills(
            conn,
            data_centers.DATA_CENTER_TOPIC_ID,
            meetings,
            title_stance="against",
        )

    bills_by_video = _run_live(q)
    if bills_by_video is None:
        pytest.skip("data_center_meeting_mention has no Alabama rows")
    assert bills_by_video, "expected at least one Alabama data-center passage with a related bill"
    for bills in bills_by_video.values():
        assert 1 <= len(bills) <= trb.MAX_BILLS_PER_MEETING
        assert len({b.bill_id for b in bills}) == len(bills)
        for b in bills:
            assert b.bill_id
            assert b.category in ("restrict", "incentive", "protect")
            assert b.aligns_with_title is trb.aligns_with_title(b.category, "against")


@pytest.mark.live
def test_live_meeting_mentions_endpoint_attaches_alabama_related_bills(monkeypatch) -> None:
    """GET /api/data-centers/meeting-mentions?state=AL returns real related_bills from the local warehouse."""

    async def run():
        try:
            pool = await _create_warehouse_pool()
        except (TimeoutError, OSError, asyncpg.PostgresError) as e:
            return ("skip", f"warehouse not reachable: {e}")
        try:
            async with pool.acquire() as conn:
                try:
                    has_al = await conn.fetchval(
                        "SELECT EXISTS (SELECT 1 FROM data_center_meeting_mention WHERE state_code = 'AL')"
                    )
                    has_bills = await conn.fetchval(
                        "SELECT EXISTS (SELECT 1 FROM topic_legislation_bill WHERE topic_id = $1 AND state_code = 'AL')",
                        data_centers.DATA_CENTER_TOPIC_ID,
                    )
                except (asyncpg.exceptions.UndefinedTableError, asyncpg.exceptions.InvalidSchemaNameError) as e:
                    return ("skip", f"warehouse table unavailable: {e}")
            if not (has_al and has_bills):
                return ("skip", "warehouse lacks Alabama data-center passages or bills")

            async def get_pool():
                return pool

            monkeypatch.setattr(data_centers, "get_db_pool", get_pool)
            app = FastAPI()
            app.include_router(data_centers.router, prefix="/api")
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
                resp = await client.get("/api/data-centers/meeting-mentions", params={"state": "AL", "limit": 40})
            return ("ok", resp)
        finally:
            await pool.close()

    status, value = asyncio.run(run())
    if status == "skip":
        pytest.skip(value)
    assert value.status_code == 200, value.text
    items = value.json()["items"]
    assert items, "expected Alabama data-center meeting passages"
    with_bills = [item for item in items if item.get("related_bills")]
    assert with_bills, "expected at least one Alabama passage to carry a related bill"
    first_bill = with_bills[0]["related_bills"][0]
    assert first_bill["bill_id"]
    assert first_bill["category"] in ("restrict", "incentive", "protect")
    assert isinstance(first_bill["aligns_with_title"], bool)
