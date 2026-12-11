"""#1246: the home map's speaker quotes (GET /api/data-centers/positions) come only from real public meetings.

A recording Jev read as not a public meeting (``meeting_video_kind.is_public_meeting = false``: a media briefing, a
podcast) is never quoted; an unscreened one (no ``meeting_video_kind`` row) is kept. Runs the route's own quote SQL
on a fresh database inside the throwaway cluster (``positions_quotes_test``). Every row is synthetic.
"""

from __future__ import annotations

import asyncio
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest

from api.routes import data_centers as dc
from api.routes.data_centers import JobClaimScope

pytestmark = pytest.mark.db

DB_NAME = "positions_quotes_test"

SCHEMA = """
CREATE TABLE data_center_public_comment (
    public_comment_id text, stance_bucket text, quote text, speaker_role text, speaker_display_name text,
    jurisdiction_name text, state_code text, meeting_date date, video_id text, video_url text, start_seconds numeric,
    decision_headline text, match_basis text, event_meeting_id text, is_counted boolean
);
CREATE TABLE meeting_video_kind (video_id text, is_public_meeting boolean);
-- #2943: caption quotes take an Open Publica meeting's recording from its mention rows.
CREATE TABLE data_center_meeting_mention (video_id text, video_url text);
CREATE TABLE data_center_comment (
    data_center_comment_id bigint, stance_shape text, shape_cue_text text, jurisdiction_name text,
    speaker_display_name text, state_code text, meeting_date date, video_id text, start_seconds numeric,
    meeting_speaker_id text
);
"""

# (id, side, video_id, is_public_meeting or None for unscreened)
COMMENTS = [
    ("c_council", "against", "v_council", True),
    ("c_unscreened", "for", "v_unscreened", None),
    ("c_briefing", "against", "v_briefing", False),
    ("c_podcast", "for", "v_podcast", False),
]


def _dsn_for(dsn: str, db: str) -> str:
    return urlunsplit(urlsplit(dsn)._replace(path=f"/{db}"))


async def _run(dsn: str, *sql: str) -> None:
    conn = await asyncpg.connect(dsn)
    try:
        for s in sql:
            await conn.execute(s)
    finally:
        await conn.close()


async def _fetch(dsn: str, sql: str, params: list) -> list[dict]:
    conn = await asyncpg.connect(dsn)
    try:
        return [dict(r) for r in await conn.fetch(sql, *params)]
    finally:
        await conn.close()


@pytest.fixture()
def quotes_db(seeded_db):
    asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME}", f"CREATE DATABASE {DB_NAME}"))
    dsn = _dsn_for(seeded_db, DB_NAME)
    rows = []
    for i, (cid, side, vid, public) in enumerate(COMMENTS):
        rows.append(
            "INSERT INTO data_center_public_comment VALUES "
            f"('{cid}', '{side}', 'A quote from {cid}', NULL, NULL, 'Testville', 'AL', date '2026-11-0{i + 1}', "
            f"'{vid}', 'https://www.youtube.com/watch?v={vid}', 60, NULL, 'speaker', 'm_{vid}', true)"
        )
        rows.append(
            f"INSERT INTO data_center_comment VALUES ({i + 1}, "
            f"'{'clear_for' if side == 'for' else 'clear_against'}', 'cue from {cid}', 'Testville', NULL, 'AL', "
            f"date '2026-11-0{i + 1}', '{vid}', 60, 's_{cid}')"
        )
        if public is not None:
            rows.append(f"INSERT INTO meeting_video_kind VALUES ('{vid}', {str(public).lower()})")
    asyncio.run(_run(dsn, SCHEMA, *rows))
    try:
        yield dsn
    finally:
        asyncio.run(_run(seeded_db, f"DROP DATABASE IF EXISTS {DB_NAME} WITH (FORCE)"))


SCOPE = JobClaimScope(level="national", state_code=None, state=None, city=None)


@pytest.mark.parametrize("per_state", [0, 3])
def test_speaker_quotes_skip_recordings_that_are_not_public_meetings(quotes_db, per_state):
    _t, _p, quotes_sql, quote_params = dc.build_position_queries(SCOPE, 5, per_state)
    ids = {r["public_comment_id"] for r in asyncio.run(_fetch(quotes_db, quotes_sql, quote_params))}
    assert ids == {"c_council", "c_unscreened"}


@pytest.mark.parametrize("per_state", [0, 3])
def test_caption_shape_quotes_skip_them_too(quotes_db, per_state):
    _t, _p, quotes_sql, quote_params = dc.build_caption_shape_queries(SCOPE, 5, per_state)
    cues = {r["quote"] for r in asyncio.run(_fetch(quotes_db, quotes_sql, quote_params))}
    assert cues == {"cue from c_council", "cue from c_unscreened"}


def test_without_the_gate_every_recording_is_quoted(quotes_db):
    """The fallback for a serving copy without meeting_video_kind: the old, ungated query."""
    _t, _p, quotes_sql, quote_params = dc.build_position_queries(SCOPE, 5, 0, gate_video_kind=False)
    assert "meeting_video_kind" not in quotes_sql
    ids = {r["public_comment_id"] for r in asyncio.run(_fetch(quotes_db, quotes_sql, quote_params))}
    assert ids == {c[0] for c in COMMENTS}
