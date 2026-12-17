"""#4140: search looks matches up by index and never re-reads every transcript or document."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

import asyncpg

from api import database
from api.routes import search_postgres

MACROS = Path(__file__).resolve().parents[1] / "dbt_project" / "macros"


def test_serving_pool_turns_jit_off(monkeypatch):
    seen: list[dict] = []

    async def fake(dsn, **kwargs):
        seen.append(kwargs)
        return "pool"

    monkeypatch.setattr(asyncpg, "create_pool", fake)
    assert asyncio.run(database.create_serving_pool("postgresql://x/y", min_size=1)) == "pool"
    assert seen == [{"server_settings": {"search_path": database.DATA_SEARCH_PATH, "jit": "off"}, "min_size": 1}]


def test_serving_pool_opens_without_jit_when_a_pooler_refuses_it(monkeypatch):
    seen: list[dict] = []

    async def fake(dsn, *, server_settings):
        seen.append(server_settings)
        if "jit" in server_settings:
            raise asyncpg.exceptions.ProtocolViolationError("unsupported startup parameter: jit")
        return "pool"

    monkeypatch.setattr(asyncpg, "create_pool", fake)
    assert asyncio.run(database.create_serving_pool("postgresql://x/y")) == "pool"
    assert seen[-1] == {"search_path": database.DATA_SEARCH_PATH}


def test_title_and_text_are_looked_up_apart():
    sql = search_postgres.transcript_rows_sql(1, 2)
    assert "UNION ALL" in sql and " OR " not in sql
    assert search_postgres.transcript_rows_sql(None, None) == "event_documents ed"


def test_copies_of_analysed_meetings_are_looked_up_once():
    """The subquery doesn't name the outer row, so Postgres runs it once instead of once per transcript."""
    subquery = search_postgres.not_copy_of_sql("ed.video_id", "event_meeting").split("NOT IN", 1)[1]
    assert "ed." not in subquery


def test_the_document_index_and_the_public_view_share_one_expression():
    """A view expression that differs from the index makes every search parse every document."""
    call = "meeting_document_served_content_sql()"
    for name in ("publish_public_serving.sql", "ensure_search_indexes.sql"):
        assert call in (MACROS / name).read_text(), name
    body = (MACROS / "meeting_document_served_content_sql.sql").read_text()
    assert "select" not in re.sub(r"\{#.*?#\}", "", body, flags=re.DOTALL).lower()  # only its own row: indexable
