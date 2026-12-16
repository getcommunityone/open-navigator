"""Tests for /api/stats warehouse counts and breakdown maps (#3404).

- Unit tests verify `legislation_by_type`, `organizations_by_type`, and `events_by_kind`
  serialization (including omitting zero-count kinds and handling pre-column tables).
- Known-answer integration tests verify local `GET /api/stats` (national and AL)
  matches direct warehouse counts in `gold.bills`, `gold.event_documents`,
  `gold.legislative_item`, `gold.mdm_organization`, `gold.meeting_reading`,
  `gold.meeting_reading_vote`, `gold.organization_event`, and `gold.venue_event`.
"""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any

import pytest

from api.routes import stats_neon


@pytest.fixture(autouse=True)
def _clear_cache():
    stats_neon.STATS_CACHE.clear()
    yield
    stats_neon.STATS_CACHE.clear()


def _stats(monkeypatch, row: dict[str, Any] | None, state: str | None = None) -> dict[str, Any]:
    async def fake_fetch(level, state=None, county=None, city=None):
        return row

    monkeypatch.setattr(stats_neon, "fetch_stats_from_neon", fake_fetch)
    return asyncio.run(stats_neon.get_stats(state=state, county=None, city=None))


def test_breakdown_maps_omit_zeros_and_parse_json_strings(monkeypatch):
    out = _stats(
        monkeypatch,
        {
            "events_count": 356679,
            "bills_count": 1554660,
            "legislation_by_type": json.dumps(
                {"state_bill": 1205027, "local_ordinance": 0, "ballot_measure": 6124}
            ),
            "organizations_by_type": {"nonprofit": 2041580, "company": 0},
            "events_by_kind": {
                "meetings_with_transcript": 356679,
                "meetings_read_in_full": 610,
                "public_venue_events": 0,
            },
        },
    )
    assert out["events"] == 356679
    assert out["bills"] == 1554660
    assert out["legislation_by_type"] == {"state_bill": 1205027, "ballot_measure": 6124}
    assert out["organizations_by_type"] == {"nonprofit": 2041580}
    assert out["events_by_kind"] == {
        "meetings_with_transcript": 356679,
        "meetings_read_in_full": 610,
    }


def test_breakdown_maps_are_none_when_table_predates_columns(monkeypatch):
    out = _stats(monkeypatch, {"events_count": 10, "bills_count": 20})
    assert out["legislation_by_type"] is None
    assert out["organizations_by_type"] is None
    assert out["events_by_kind"] is None


def test_breakdown_maps_are_empty_objects_when_no_row(monkeypatch):
    out = _stats(monkeypatch, None)
    assert out["legislation_by_type"] == {}
    assert out["organizations_by_type"] == {}
    assert out["events_by_kind"] == {}


def _connect_local_warehouse():
    """Connect to the local open_navigator warehouse, or skip when unavailable (CI)."""
    psycopg2 = pytest.importorskip("psycopg2")
    url = (
        os.getenv("OPEN_NAVIGATOR_DATABASE_URL")
        or os.getenv("NEON_DATABASE_URL_DEV")
        or os.getenv("DATABASE_URL")
    )
    if not url:
        pytest.skip("No warehouse DATABASE_URL configured")
    try:
        conn = psycopg2.connect(url, connect_timeout=3)
    except psycopg2.Error as exc:
        pytest.skip(f"Warehouse unreachable: {exc}")
    return conn


@pytest.mark.parametrize("state", [None, "AL"])
def test_api_stats_matches_warehouse_counts_known_answer(state: str | None):
    """Known-answer check (#3404): /api/stats matches warehouse counts for national and AL."""
    conn = _connect_local_warehouse()
    try:
        cur = conn.cursor()
        # Verify the rebuilt columns exist before asserting live warehouse parity.
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'gold' AND table_name = 'jurisdiction_state_aggregate'
            """
        )
        cols = {r[0] for r in cur.fetchall()}
        if "legislation_by_type" not in cols:
            pytest.skip("gold.jurisdiction_state_aggregate has not been rebuilt with #3404 columns")

        state_filter = "WHERE state_code = %s" if state else ""
        params = (state,) if state else ()

        cur.execute(f"SELECT COUNT(*) FROM gold.bills {state_filter}", params)
        expected_bills = cur.fetchone()[0]

        if state:
            cur.execute(
                "SELECT COUNT(*) FROM gold.event_documents "
                "WHERE document_type = 'transcript' AND state_code = %s",
                params,
            )
        else:
            cur.execute("SELECT COUNT(*) FROM gold.event_documents WHERE document_type = 'transcript'")
        expected_events = cur.fetchone()[0]

        cur.execute(
            f"""
            SELECT
                CASE
                    WHEN level = 'state' AND item_type = 'bill' THEN 'state_bill'
                    WHEN level = 'state' AND item_type = 'resolution' THEN 'state_resolution'
                    WHEN item_type = 'ballot_measure' THEN 'ballot_measure'
                    WHEN level = 'local' AND item_type = 'ordinance' THEN 'local_ordinance'
                    WHEN level = 'local' AND item_type = 'resolution' THEN 'local_resolution'
                    ELSE level || '_' || item_type
                END AS kind,
                COUNT(*)
            FROM gold.legislative_item
            {state_filter}
            GROUP BY 1
            """,
            params,
        )
        expected_leg = {k: int(v) for k, v in cur.fetchall() if v > 0}

        if state:
            cur.execute(
                "SELECT org_type, COUNT(*) FROM gold.mdm_organization "
                "WHERE last_seen_year >= 2024 AND org_type IS NOT NULL AND state_code = %s "
                "GROUP BY 1",
                params,
            )
        else:
            cur.execute(
                "SELECT org_type, COUNT(*) FROM gold.mdm_organization "
                "WHERE last_seen_year >= 2024 AND org_type IS NOT NULL "
                "GROUP BY 1"
            )
        expected_orgs = {k: int(v) for k, v in cur.fetchall() if v > 0}

        expected_events_by_kind: dict[str, int] = {}
        if expected_events > 0:
            expected_events_by_kind["meetings_with_transcript"] = expected_events
        for kind, tbl in (
            ("meetings_read_in_full", "gold.meeting_reading"),
            ("votes_recorded", "gold.meeting_reading_vote"),
            ("organization_events", "gold.organization_event"),
            ("public_venue_events", "gold.venue_event"),
        ):
            cur.execute(f"SELECT COUNT(*) FROM {tbl} {state_filter}", params)
            cnt = int(cur.fetchone()[0])
            if cnt > 0:
                expected_events_by_kind[kind] = cnt
    finally:
        conn.close()

    # Reset pool so asyncpg connects cleanly inside this event loop.
    stats_neon._db_pool = None
    stats_neon._reset_schema_cache()

    async def _run():
        try:
            return await stats_neon.get_stats(state=state, county=None, city=None)
        finally:
            await stats_neon.shutdown_db_pool()

    actual = asyncio.run(_run())
    assert actual["bills"] == expected_bills
    assert actual["events"] == expected_events
    assert actual["legislation_by_type"] == expected_leg
    assert actual["organizations_by_type"] == expected_orgs
    assert actual["events_by_kind"] == expected_events_by_kind
    # No kind with 0 rows may appear in any breakdown map.
    for field in ("legislation_by_type", "organizations_by_type", "events_by_kind"):
        assert all(v > 0 for v in actual[field].values())
