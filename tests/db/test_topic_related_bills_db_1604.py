"""Real-Postgres (CI) tests for api.routes.topic_related_bills (#1604).

Executes ``RELATED_BILLS_SQL`` and ``fetch_related_bills`` against a disposable database inside ``seeded_db`` with
the exact column names from ``dbt_project/models/marts/topic_legislation_bill.sql`` so schema drift or SQL bugs fail
in CI even without the local warehouse.
"""

from __future__ import annotations

import asyncio
from datetime import date

import asyncpg
import psycopg2
import pytest

from api.routes.topic_related_bills import (
    BILL_WINDOW_DAYS,
    MAX_BILLS_PER_MEETING,
    fetch_related_bills,
)

_TEST_DB = "related_bills_1604_test"

_DDL = """
CREATE TABLE public.topic_legislation_bill (
    topic_id integer NOT NULL,
    topic_query_id text,
    bill_id text NOT NULL,
    ocd_bill_id text,
    state_code text NOT NULL,
    state text,
    identifier text,
    title text,
    session text,
    session_name text,
    category text,
    status text,
    passed_a_chamber boolean,
    matched_term text,
    introduced_date date,
    last_action_date date,
    last_action_description text,
    year integer,
    url text,
    dbt_loaded_at timestamptz DEFAULT now()
);
"""


def _dsn_for_db(base_dsn: str, db_name: str) -> str:
    base, sep, query = base_dsn.partition("?")
    prefix = base.rsplit("/", 1)[0]
    return f"{prefix}/{db_name}{sep}{query}"


@pytest.mark.db
def test_fetch_related_bills_real_postgres_window_ordering_and_cap(seeded_db: str) -> None:
    """RELATED_BILLS_SQL executes on Postgres, honours the 365d window, orders closest first, and caps at 3."""
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
            cur.execute(f"CREATE DATABASE {_TEST_DB}")
    finally:
        admin.close()

    test_dsn = _dsn_for_db(seeded_db, _TEST_DB)
    try:
        async def run():
            conn = await asyncpg.connect(test_dsn, server_settings={"search_path": "public"})
            try:
                await conn.execute(_DDL)
                await conn.executemany(
                    "INSERT INTO public.topic_legislation_bill "
                    "(topic_id, bill_id, state_code, identifier, title, category, status, "
                    "introduced_date, last_action_date, url) "
                    "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)",
                    [
                        # Closest to 2026-06-01 (10 days away) - restrict
                        (100001, "b_close", "AL", "SB 270", "Moratorium on large load data centers",
                         "restriction", "passed_chamber", date(2026, 2, 1), date(2026, 5, 22),
                         "https://openstates.org/al/bills/2026rs/SB270/"),
                        # Second closest (30 days away), null introduced_date (coalesce fallback) - incentive
                        (100001, "b_mid", "AL", "HB 101", "Data center tax abatement",
                         "incentive", "pending", None, date(2026, 5, 2), None),
                        # Third closest (90 days away), null last_action_date (coalesce fallback) - protect
                        (100001, "b_third", "AL", "HB 202", "Grid ratepayer protection",
                         "protection", "pending", date(2026, 3, 3), None, None),
                        # Fourth closest (150 days away) - should be truncated by MAX_BILLS_PER_MEETING=3
                        (100001, "b_fourth", "AL", "SB 303", "Data center siting ban",
                         "ban", "failed", date(2026, 1, 2), date(2026, 1, 2), None),
                        # Unmapped category ('study') - should be skipped by bill_category()
                        (100001, "b_study", "AL", "HR 9", "Study committee",
                         "study", "pending", date(2026, 5, 30), date(2026, 5, 30), None),
                        # Outside 365-day window (over 2 years before meeting)
                        (100001, "b_old", "AL", "HB 1", "Old bill",
                         "ban", "enacted", date(2023, 1, 1), date(2023, 3, 1), None),
                        # Different state
                        (100001, "b_ga", "GA", "SB 1", "Georgia data center bill",
                         "restriction", "pending", date(2026, 5, 25), date(2026, 5, 25), None),
                        # Different topic
                        (100002, "b_other_topic", "AL", "SB 99", "Other topic",
                         "restriction", "pending", date(2026, 5, 25), date(2026, 5, 25), None),
                    ],
                )
                meetings = [
                    ("vid_al", "AL", date(2026, 6, 1)),
                    ("vid_al", "AL", date(2026, 6, 1)),  # duplicate video_id deduped
                    ("vid_no_date", "AL", None),
                    ("vid_no_state", None, date(2026, 6, 1)),
                    ("vid_ga", "GA", date(2026, 6, 1)),
                ]
                res_against = await fetch_related_bills(
                    conn, 100001, meetings, title_stance="against",
                    window_days=BILL_WINDOW_DAYS, per_meeting=MAX_BILLS_PER_MEETING,
                )
                res_for = await fetch_related_bills(
                    conn, 100001, [("vid_al", "AL", date(2026, 6, 1))], title_stance="for",
                )
                # Missing table degrades cleanly to {}
                await conn.execute("DROP TABLE public.topic_legislation_bill")
                res_missing = await fetch_related_bills(
                    conn, 100001, [("vid_al", "AL", date(2026, 6, 1))], title_stance="against",
                )
                return res_against, res_for, res_missing
            finally:
                await conn.close()

        res_against, res_for, res_missing = asyncio.run(run())
        assert set(res_against.keys()) == {"vid_al", "vid_ga"}
        assert [(b.bill_id, b.category, b.aligns_with_title) for b in res_against["vid_al"]] == [
            ("b_close", "restrict", True),
            ("b_mid", "incentive", False),
            ("b_third", "protect", False),
        ]
        assert [(b.bill_id, b.category, b.aligns_with_title) for b in res_for["vid_al"]] == [
            ("b_close", "restrict", False),
            ("b_mid", "incentive", True),
            ("b_third", "protect", True),
        ]
        assert [b.bill_id for b in res_against["vid_ga"]] == ["b_ga"]
        assert res_missing == {}
    finally:
        admin = psycopg2.connect(seeded_db)
        admin.autocommit = True
        try:
            with admin.cursor() as cur:
                cur.execute(f"DROP DATABASE IF EXISTS {_TEST_DB} WITH (FORCE)")
        finally:
            admin.close()
