"""#4140: the faster search queries find the same transcripts and documents (made-up rows in temp tables)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import asyncpg
import pytest

from api.routes import search, search_postgres

from test_search_meeting_once_per_key_3271 import SETUP

pytestmark = pytest.mark.db

EXTRA = """
INSERT INTO event_documents VALUES
    (20, NULL, 'transcript', 'youtube', 'yt_both', 'Zoning hearing', '2026-03-03', 'Tuscaloosa', 'city', 'AL',
     'Alabama', 'Tuscaloosa', NULL, 4, 'A zoning hearing. Zoning, zoning and more zoning.'),
    (21, NULL, 'transcript', 'youtube', 'yt_title', 'Zoning board', '2026-03-02', 'Tuscaloosa', 'city', 'AL',
     'Alabama', 'Tuscaloosa', NULL, 4, 'The board met.'),
    (22, NULL, 'transcript', 'youtube', 'yt_text', 'Council', '2026-03-04', 'Tuscaloosa', 'city', 'AL',
     'Alabama', 'Tuscaloosa', NULL, 4, 'One mention of zoning among many other words about roads and water.');
CREATE TEMP TABLE event_meeting_document (
    event_meeting_document_id text primary key, event_meeting_id bigint, jurisdiction_id text, document_type text,
    document_url text, doc_date date, body_name text, meeting_title text, state_code text, state text,
    word_count int, content text
);
INSERT INTO event_meeting_document
SELECT 'd' || n, NULL, 'tuscaloosa_0177256', 'agenda', 'https://example.org/' || n, date '2026-01-01' + n,
       'council', 'Council ' || n, 'AL', 'Alabama', 5,
       CASE n WHEN 1 THEN repeat('filler ', 20000) || 'zoning' WHEN 2 THEN 'zoning zoning zoning' WHEN 3 THEN 'zoning'
              ELSE 'roads' END
FROM generate_series(1, 4) n;
"""


def _run(dsn: str, setup: str = "", query: str = "zoning") -> dict:
    async def go():
        conn = await asyncpg.connect(dsn)
        try:
            await conn.execute(SETUP + EXTRA + setup)

            @asynccontextmanager
            async def acquire():
                yield conn

            class _Pool:
                def acquire(self):
                    return acquire()

            async def pool():
                return _Pool()

            orig = search_postgres.get_db_pool
            search_postgres.get_db_pool = pool
            search_postgres._stored_transcript_tsv = search_postgres._stored_transcript_tsv_filled = None
            search._count_cache.clear()
            try:
                kw = {"query": query, "state": "AL"}
                docs = await search_postgres.search_meeting_documents_pg(**kw)
                return {
                    "meetings": [r.metadata["video_id"] for r in await search_postgres.search_events_pg(limit=25, **kw)],
                    "meetings_total": await search.count_events(**kw),
                    "transcripts_total": await search.count_documents(**kw),
                    "transcripts": [r.metadata["video_id"] for r in await search_postgres.search_documents_pg(**kw)],
                    "stored": search_postgres._stored_transcript_tsv,
                    "filled": search_postgres._stored_transcript_tsv_filled,
                    "documents": [(r.metadata["document_id"], "<mark>" in r.description) for r in docs],
                    "documents_total": await search.count_meeting_documents(**kw),
                }
            finally:
                search_postgres.get_db_pool = orig
                search_postgres._stored_transcript_tsv = search_postgres._stored_transcript_tsv_filled = None
                search._count_cache.clear()
        finally:
            await conn.close()

    return asyncio.run(go())


def test_a_meeting_matching_in_title_and_text_is_listed_and_counted_once(seeded_db):
    out = _run(seeded_db)
    assert sorted(out["meetings"]) == ["yt_both", "yt_text", "yt_title"]
    assert out["meetings_total"] == 3


def test_ranking_from_the_stored_column_gives_the_same_order(seeded_db):
    parsed = _run(seeded_db)
    stored = _run(
        seeded_db,
        "ALTER TABLE event_documents ADD COLUMN content_tsv tsvector; "
        "UPDATE event_documents SET content_tsv = to_tsvector('english', content) WHERE event_document_id <> 22;",
    )
    assert parsed["stored"] is False and stored["stored"] is True
    assert parsed["transcripts"] == stored["transcripts"] == ["yt_both", "yt_text"]


def test_meeting_documents_are_ranked_and_the_match_is_shown_even_late_in_a_long_one(seeded_db):
    out = _run(seeded_db)
    assert out["documents_total"] == 3
    assert out["documents"][0] == ("d2", True)
    assert sorted(out["documents"]) == [("d1", True), ("d2", True), ("d3", True)]


STORED = (
    "ALTER TABLE event_documents ADD COLUMN content_tsv tsvector; "
    "UPDATE event_documents SET content_tsv = to_tsvector('english', content){where};"
)


@pytest.mark.parametrize("query", ['"zoning hearing"', '"mention of zoning"', '"zoning roads"'])
def test_a_quoted_name_finds_the_same_with_and_without_the_stored_column(seeded_db, query):
    parsed = _run(seeded_db, query=query)
    stored = _run(seeded_db, STORED.format(where=""), query=query)
    partly = _run(seeded_db, STORED.format(where=" WHERE event_document_id <> 22"), query=query)
    assert (stored["filled"], partly["filled"]) == (True, False)
    for key in ("meetings", "meetings_total", "transcripts", "transcripts_total"):
        assert parsed[key] == stored[key] == partly[key], key


def test_a_quoted_name_is_looked_up_in_the_stored_column(seeded_db):
    """The stored column answers, not the text (#4366): the text is changed after the column is filled."""
    out = _run(seeded_db, STORED.format(where="") + "UPDATE event_documents SET content = 'x';", query='"mention of zoning"')
    assert out["transcripts"] == ["yt_text"] and out["transcripts_total"] == out["meetings_total"] == 1
