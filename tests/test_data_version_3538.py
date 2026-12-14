"""#3538: the data version leaves out the tables the API writes at runtime.

No database: the write-count test runs the version over a simulated `pg_stat_user_tables`, applying the same two
filters the SQL does with the arguments `served_data_version` actually passes.
"""

from __future__ import annotations

import asyncio
import hashlib
import re
from pathlib import Path

from api import data_version as dv

API_DIR = Path(__file__).resolve().parents[1] / "api"


def test_sql_leaves_out_the_runtime_written_tables():
    sql = " ".join(dv.DATA_VERSION_SQL.split())
    assert "schemaname = ANY($1::text[])" in sql
    assert "relname <> ALL($2::text[])" in sql
    for t in (
        "user",
        "stance_response",
        "stance_choice_response",
        "donation_action",
        "meeting_document_gap_cache",
        "contact_submission",
        "social_follows",
        "person_claim",
        "person_profile_edit",
        "proximity_alerts",
        "user_locations",
        "user_lens_prefs",
        "user_signal_prefs",
        "job_application_link",
        "contact_oauth_state",
    ):
        assert t in dv.RUNTIME_WRITTEN_TABLES, t


def test_every_orm_table_is_left_out():
    from api.models import Base

    missing = set(Base.metadata.tables) - set(dv.RUNTIME_WRITTEN_TABLES)
    assert not missing, f"ORM tables written at runtime but hashed: {sorted(missing)}"


def test_every_raw_public_write_in_the_api_is_left_out():
    """An `INSERT INTO public.<t>` (or a `TABLE = "public.<t>"` constant) anywhere under api/ must be listed."""
    pattern = re.compile(
        r"(?:INSERT\s+INTO|CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS)\s+public\.\"?(\w+)|_?TABLE\s*=\s*[\"']public\.(\w+)[\"']",
        re.IGNORECASE,
    )
    found: set[str] = set()
    for f in API_DIR.rglob("*.py"):
        for m in pattern.finditer(f.read_text(encoding="utf-8", errors="ignore")):
            found.add(m.group(1) or m.group(2))
    assert {
        "stance_response",
        "donation_action",
        "meeting_document_gap_cache",
    } <= found  # the scan sees them
    missing = found - set(dv.RUNTIME_WRITTEN_TABLES)
    assert not missing, f"runtime-written public tables still hashed: {sorted(missing)}"


class _StatsConn:
    """Answers DATA_VERSION_SQL over rows of (relid, schemaname, relname, writes), filtered as the SQL filters."""

    def __init__(self, rows):
        self.rows = rows

    async def fetchval(self, sql, schemas, excluded, timeout=None):
        assert sql == dv.DATA_VERSION_SQL
        kept = sorted(
            (r for r in self.rows if r[1] in schemas and r[2] not in excluded),
            key=lambda r: r[0],
        )
        return hashlib.md5(
            ",".join(f"{relid}:{writes}" for relid, _, _, writes in kept).encode()
        ).hexdigest()


def _version(monkeypatch, rows):
    conn = _StatsConn(rows)

    class _Pool:
        def acquire(self, timeout=None):
            class _Ctx:
                async def __aenter__(self):
                    return conn

                async def __aexit__(self, *exc):
                    return False

            return _Ctx()

    async def get_pool():
        return _Pool()

    import api.routes.search_postgres as sp

    monkeypatch.setattr(sp, "get_db_pool", get_pool)
    monkeypatch.setattr(dv, "DB_SCHEMA", "public")
    return asyncio.run(dv.served_data_version())


def test_a_runtime_write_does_not_change_the_version_but_a_served_write_does(
    monkeypatch,
):
    rows = [
        [101, "public", "event_meeting", 5000],
        [102, "public", "user", 40],
        [103, "public", "stance_response", 7],
        [104, "public", "donation_action", 2],
        [105, "bronze", "bronze_read_label_review", 9],
    ]
    before = _version(monkeypatch, rows)
    rows[1][3] += 1  # a sign-in updates user.last_login
    rows[2][3] += 3  # a visitor answers the stance game
    rows[3][3] += 1  # a donation click
    rows[4][3] += 1  # an admin review label (bronze, outside the hashed schemas)
    assert _version(monkeypatch, rows) == before
    rows[0][3] += 1  # a rebuild or load writes a served table
    assert _version(monkeypatch, rows) != before
