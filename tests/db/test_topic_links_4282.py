"""#4282: a topic result, and an old link to it, open its decision or its meeting (made-up rows in temp tables)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import asyncpg
import pytest
from fastapi import HTTPException

from api.routes import event_topics, search_postgres

pytestmark = pytest.mark.db

SETUP = """
CREATE TEMP TABLE event_topic (
    event_topic_id text, analysis_id int, decision_id text, primary_theme text, headline text, jurisdiction_name text,
    jurisdiction_type text, state_code text, state text, city text, c1_event_id text, extracted_at timestamp
);
CREATE TEMP TABLE event_decision (event_decision_id text, analysis_id int);
INSERT INTO event_topic
SELECT id, meeting, 'D001', 'Roads', 'Fiber relocation ' || id, 'Testville', 'city', 'AL', 'Alabama', 'Testville', 'c', ts
FROM (VALUES ('held', 1, timestamp '2026-03-03'), ('not_held', 2, timestamp '2026-03-02'),
             ('other_meeting', 3, timestamp '2026-03-01')) v(id, meeting, ts);
INSERT INTO event_decision VALUES ('held', 1), ('other_meeting', 99);
"""

EXPECTED = {"held": "/decisions/held", "not_held": "/meetings/2", "other_meeting": "/meetings/3"}


def test_search_and_old_links_agree(seeded_db: str, monkeypatch: pytest.MonkeyPatch) -> None:
    async def go() -> None:
        conn = await asyncpg.connect(seeded_db)
        try:
            await conn.execute(SETUP)

            @asynccontextmanager
            async def acquire():
                yield conn

            class _Pool:
                def acquire(self):
                    return acquire()

            async def pool():
                return _Pool()

            monkeypatch.setattr(search_postgres, "get_db_pool", pool)
            monkeypatch.setattr(event_topics, "get_db_pool", pool)

            for query in ("fiber", None):
                results = await search_postgres.search_topics_pg(query=query, limit=10)
                assert {r.metadata["id"]: r.url for r in results} == EXPECTED
                assert [r.metadata["id"] for r in results] == list(EXPECTED)  # newest first
            for topic_id, url in EXPECTED.items():
                assert (await event_topics.get_event_topic_link(topic_id)).url == url
            with pytest.raises(HTTPException) as missing:
                await event_topics.get_event_topic_link("unknown")
            assert missing.value.status_code == 404
        finally:
            await conn.close()

    asyncio.run(go())
