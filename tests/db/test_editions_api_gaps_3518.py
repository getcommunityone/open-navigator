"""#3518: the editions API's own SQL skips weeks that have no edition.

Before the launch week only weeks with a recorded meeting get an edition, so a place's editions have gaps. Runs the
route's ``EDITION_SQL`` and ``LIST_SQL`` (api/routes/editions.py) on ``seeded_db`` against a TEMP ``weekly_edition``
with gaps, and checks that previous, next and "the last week with meetings" name the editions that exist.
"""

from __future__ import annotations

import asyncio
from datetime import date

import asyncpg
import pytest

import api.routes.editions as ed

PLACE = "sherborn_2501761380"


async def _run(dsn: str) -> tuple[list, dict]:
    conn = await asyncpg.connect(dsn)
    try:
        await conn.execute(
            """
            CREATE TEMP TABLE weekly_edition (
                jurisdiction_id text, week_start date, edition_kind text, display_name text, meeting_count integer,
                decision_count integer, pending_analysis_count integer, upcoming_count integer, topic_count integer,
                is_quiet boolean, published_at timestamptz);
            CREATE TEMP TABLE weekly_edition_item (
                jurisdiction_id text, week_start date, section text, source_kind text, source_id text,
                occurred_on date, decision_count integer);
            """
        )
        # Meeting weeks before the launch week (7 December 2026), then every week from it.
        weeks = [(date(2026, 9, 14), 1), (date(2026, 11, 2), 2), (date(2026, 12, 7), 0), (date(2026, 12, 14), 1)]
        await conn.executemany(
            "INSERT INTO weekly_edition VALUES ($1, $2, 'place', 'Sherborn, Massachusetts', $3, 0, 0, 0, 0, $3 = 0,"
            " '2026-12-15T12:00:00+00')",
            [(PLACE, w, m) for w, m in weeks],
        )
        listed = await conn.fetch(ed.LIST_SQL, PLACE)
        out = {}
        for w, _ in weeks:
            row = await conn.fetchrow(ed.EDITION_SQL, PLACE, w)
            out[w] = (row["previous_week_start"], row["next_week_start"], row["last_meeting_week_start"])
        return listed, out
    finally:
        await conn.close()


@pytest.mark.db
def test_previous_and_next_skip_missing_weeks(seeded_db: str) -> None:
    listed, nav = asyncio.run(_run(seeded_db))
    assert [r["week_start"] for r in listed] == [date(2026, 12, 14), date(2026, 12, 7), date(2026, 11, 2), date(2026, 9, 14)]
    assert nav[date(2026, 9, 14)] == (None, date(2026, 11, 2), None)
    assert nav[date(2026, 11, 2)] == (date(2026, 9, 14), date(2026, 12, 7), date(2026, 9, 14))
    # The quiet launch week: previous is the last meeting week, five weeks back, and it is also "the last week with
    # meetings".
    assert nav[date(2026, 12, 7)] == (date(2026, 11, 2), date(2026, 12, 14), date(2026, 11, 2))
    assert nav[date(2026, 12, 14)] == (date(2026, 12, 7), None, date(2026, 11, 2))
