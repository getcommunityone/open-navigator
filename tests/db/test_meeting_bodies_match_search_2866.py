"""#2866: GET /api/meetings/bodies counts only the meetings /api/search?types=meetings&body_type= can list.

Runs the bodies route's real SQL and search's own meeting count (``count_events``) on Postgres, over synthetic
Tuscaloosa meetings (temp tables, made up for the test): analysed meetings, transcripts (one video twice, one also
analysed), a meeting held by the county, one with no body type, and an "other board" meeting that only the body
catalog knows. Each body's count must equal search's count for that body, and a body search can't list is left out.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

import asyncpg
import pytest

from api.routes import meeting_browse, search, search_postgres

pytestmark = pytest.mark.db

SETUP = """
CREATE TEMP TABLE event_meeting (
    event_meeting_id bigint primary key, state_code text, jurisdiction_name text, city text, video_id text
);
INSERT INTO event_meeting VALUES
    (1, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_council_a'),
    (2, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_council_b'),
    (3, 'AL', 'Tuscaloosa County', NULL, 'v_county_committee'),
    (4, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_committee');
CREATE TEMP TABLE event_documents (
    event_document_id bigint primary key, state_code text, jurisdiction_name text, city text, video_id text
);
INSERT INTO event_documents VALUES
    (10, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_council_c'),
    (11, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_council_c'),     -- one video, two transcripts: one meeting
    (12, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_council_b'),     -- already analysed: counted once
    (13, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_planning'),
    (14, 'AL', 'Tuscaloosa', 'Tuscaloosa', 'v_no_body');
CREATE TEMP TABLE meeting_body_type (
    video_id text primary key, jurisdiction_id text, jurisdiction_name text, state_code text,
    body_type text, body_type_label text
);
INSERT INTO meeting_body_type VALUES
    ('v_council_a', '0177256', 'Tuscaloosa', 'AL', 'council', 'City or town council'),
    ('v_council_b', '0177256', 'Tuscaloosa', 'AL', 'council', 'City or town council'),
    ('v_council_c', '0177256', 'Tuscaloosa', 'AL', 'council', 'City or town council'),
    ('v_committee', '0177256', 'Tuscaloosa', 'AL', 'committee', 'Committee'),
    ('v_planning', '0177256', 'Tuscaloosa', 'AL', 'planning_zoning', 'Planning and zoning'),
    ('v_no_body', '0177256', 'Tuscaloosa', 'AL', NULL, NULL),
    ('v_county_committee', NULL, 'Tuscaloosa County', 'AL', 'committee', 'Committee'),
    -- In the catalog only: no analysed meeting and no transcript, so search can't list it.
    ('v_catalog_only', '0177256', 'Tuscaloosa', 'AL', 'other_board', 'Other board or commission');
"""

BODY_TYPES = ["council", "committee", "planning_zoning", "other_board"]


def _run(dsn: str) -> tuple[dict, dict[str, int], int]:
    async def go():
        conn = await asyncpg.connect(dsn)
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

            orig_bodies, orig_search = meeting_browse.get_db_pool, search_postgres.get_db_pool
            meeting_browse.get_db_pool = pool
            search_postgres.get_db_pool = pool
            try:
                handler = meeting_browse.list_meeting_bodies
                bodies = (await handler(state="AL", city="Tuscaloosa", jurisdiction_id=None)).model_dump()
                search._count_cache.clear()
                per_body = {bt: await search.count_events(state="AL", city="Tuscaloosa", body_type=bt) for bt in BODY_TYPES}
                total = await search.count_events(state="AL", city="Tuscaloosa")
            finally:
                meeting_browse.get_db_pool, search_postgres.get_db_pool = orig_bodies, orig_search
                search._count_cache.clear()
            return bodies, per_body, total
        finally:
            await conn.close()

    return asyncio.run(go())


def test_each_body_count_equals_search_count(seeded_db):
    bodies, per_body, total = _run(seeded_db)
    listed = {b["body_type"]: b["meetings"] for b in bodies["bodies"]}
    for bt, n in per_body.items():
        assert listed.get(bt, 0) == n, bt
    assert listed == {"council": 3, "committee": 1, "planning_zoning": 1}
    assert bodies["meetings_with_body"] == 5
    assert bodies["meetings_total"] == total == 6


def test_body_search_cannot_list_is_left_out(seeded_db):
    bodies, per_body, _ = _run(seeded_db)
    assert per_body["other_board"] == 0
    assert "other_board" not in {b["body_type"] for b in bodies["bodies"]}

