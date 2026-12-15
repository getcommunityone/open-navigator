"""#3271: /api/search lists a meeting once, not once per copy (meeting_source_map.meeting_key).

Runs search's own SQL (search_events_pg, count_events, search_documents_pg, count_documents) on Postgres over
synthetic Tuscaloosa meetings in temp tables (every id, title and transcript is made up for the test):

- yt_council (a YouTube transcript) and openpublica:501 (Open Publica's copy of it): one meeting, listed once, as
  the YouTube copy;
- openpublica:502: an Open Publica meeting nothing proves is a copy (its own key): listed;
- openpublica:503: Open Publica's copy of a catalog video we hold no transcript for: it stands in for the meeting;
- openpublica:504: Open Publica's copy of an analysed meeting (yt_analyzed): the meetings tab lists the analysed
  meeting only.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import asyncpg
import pytest

from api.routes import search, search_postgres

pytestmark = pytest.mark.db

SETUP = """
CREATE TEMP TABLE event_meeting (
    event_meeting_id bigint primary key, body_name text, jurisdiction_name text, jurisdiction_type text,
    state_code text, state text, city text, meeting_date text, meeting_summary text, agenda_summary text,
    video_id text, c1_event_id varchar
);
INSERT INTO event_meeting VALUES
    (1, 'City Council', 'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', '2026-05-04',
     'The council heard public comment on fluoride in the water supply.', NULL, 'yt_analyzed', 'c1');
CREATE TEMP TABLE event_decision (
    c1_event_id varchar, headline text, decision_statement text, search_tsv tsvector
);
CREATE TEMP TABLE event_documents (
    event_document_id bigint primary key, event_id bigint, document_type text, document_source text,
    video_id text, event_title text, event_date date, jurisdiction_name text, jurisdiction_type text,
    state_code text, state text, city text, video_url text, word_count int, content text
);
INSERT INTO event_documents VALUES
    (10, NULL, 'transcript', 'youtube', 'yt_council', 'City Council regular meeting', '2026-04-29',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 9, 'Council members debated fluoride in the water.'),
    (11, NULL, 'transcript', 'openpublica', 'openpublica:501', 'Tuscaloosa City Council', '2026-04-30',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 9, 'Council members debated fluoride in the water.'),
    (12, NULL, 'transcript', 'openpublica', 'openpublica:502', 'Tuscaloosa Planning Commission', '2026-04-21',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 6, 'A resident asked about fluoride.'),
    (13, NULL, 'transcript', 'openpublica', 'openpublica:503', 'Tuscaloosa Utilities Board', '2026-04-14',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 6, 'The board discussed fluoride dosing.'),
    (14, NULL, 'transcript', 'openpublica', 'openpublica:504', 'Tuscaloosa City Council', '2026-05-05',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 6, 'Public comment on fluoride in water.'),
    (15, NULL, 'transcript', 'youtube', 'yt_parks', 'Parks Board', '2026-04-07',
     'Tuscaloosa', 'city', 'AL', 'Alabama', 'Tuscaloosa', NULL, 4, 'The parks board met.');
CREATE TEMP TABLE data_center_meeting_mention (
    video_id text, passage_index int, evidence text, meeting_title text, jurisdiction_name text,
    state_code text, state text, meeting_date date, video_url text
);
CREATE TEMP TABLE meeting_body_type (
    video_id text primary key, body_type text, body_type_label text
);
CREATE TEMP TABLE meeting_source_map (source_id text primary key, meeting_key text not null);
INSERT INTO meeting_source_map VALUES
    ('yt_council', 'yt_council'),
    ('openpublica:501', 'yt_council'),
    ('openpublica:502', 'openpublica:502'),
    ('yt_catalog_only', 'yt_catalog_only'),
    ('openpublica:503', 'yt_catalog_only'),
    ('yt_analyzed', 'yt_analyzed'),
    ('openpublica:504', 'yt_analyzed'),
    ('yt_parks', 'yt_parks');
"""


def _run(dsn: str, *, drop_map: bool = False) -> dict:
    async def go():
        conn = await asyncpg.connect(dsn)
        try:
            await conn.execute(SETUP)
            if drop_map:
                await conn.execute("DROP TABLE meeting_source_map")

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
            search._count_cache.clear()
            try:
                kw = {"query": "fluoride", "state": "AL", "city": "Tuscaloosa"}
                meetings = await search_postgres.search_events_pg(limit=25, **kw)
                documents = await search_postgres.search_documents_pg(limit=25, **kw)
                browse = await search_postgres.search_documents_pg(state="AL", city="Tuscaloosa", limit=25)
                return {
                    "meetings": [r.metadata["video_id"] for r in meetings],
                    "meetings_total": await search.count_events(**kw),
                    "documents": [r.metadata["video_id"] for r in documents],
                    "documents_total": await search.count_documents(**kw),
                    "browse": [r.metadata["video_id"] for r in browse],
                    "browse_total": await search.count_documents(state="AL", city="Tuscaloosa"),
                }
            finally:
                search_postgres.get_db_pool = orig
                search._count_cache.clear()
        finally:
            await conn.close()

    return asyncio.run(go())


def test_meetings_list_each_meeting_once_and_count_meetings(seeded_db):
    out = _run(seeded_db)
    assert sorted(out["meetings"]) == ["openpublica:502", "openpublica:503", "yt_analyzed", "yt_council"]
    assert out["meetings_total"] == len(out["meetings"]) == 4


def test_documents_list_the_main_copy_not_its_open_publica_copy(seeded_db):
    out = _run(seeded_db)
    assert sorted(out["documents"]) == ["openpublica:502", "openpublica:503", "openpublica:504", "yt_council"]
    assert out["documents_total"] == 4
    assert "openpublica:501" not in out["browse"] and "yt_council" in out["browse"]
    assert out["browse_total"] == len(out["browse"]) == 5


def test_without_the_map_search_still_answers(seeded_db):
    """meeting_source_map not published: search falls back to one result per copy instead of failing."""
    out = _run(seeded_db, drop_map=True)
    assert "openpublica:501" in out["meetings"] and "yt_council" in out["meetings"]
    assert out["meetings_total"] == 6
    assert out["documents_total"] == 5
