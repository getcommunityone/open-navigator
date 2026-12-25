"""#5170: two meeting dates in the last 45 days make a place found. Reads no table, so nothing is seeded or dropped."""

from __future__ import annotations

import os

import psycopg2
import pytest

from api.batch_jobs import held_places

DSN = os.getenv("TEST_PG_DSN")


@pytest.mark.skipif(not DSN, reason="needs TEST_PG_DSN")
def test_a_meeting_forty_days_old_counts_and_fifty_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    leg = (
        "SELECT * FROM (VALUES ('irvine', CURRENT_DATE - 15), ('irvine', CURRENT_DATE - 40),"
        " ('stale', CURRENT_DATE - 15), ('stale', CURRENT_DATE - 50),"
        " ('one_night', CURRENT_DATE - 15), ('one_night', CURRENT_DATE - 15)) v(jurisdiction_id, meeting_date)"
    )
    monkeypatch.setattr(held_places, "_RECENT_LEGS", ((("pg_catalog.pg_class",), leg),))
    conn = psycopg2.connect(DSN)
    try:
        conn.set_session(readonly=True)
        assert held_places.recent_meeting_jurisdiction_ids(conn) == {"irvine"}
    finally:
        conn.close()
