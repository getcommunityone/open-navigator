"""#3243: obituary emails are cleared 90 days after they were written; the rest of each row stays."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from hosting.retention import obituary as ob

NOW = datetime(2026, 12, 16, 12, 0, 0, tzinfo=timezone.utc)


def _t(days_old: float) -> str:
    return (NOW - timedelta(days=days_old)).replace(microsecond=0).isoformat(sep=" ")


@pytest.fixture()
def conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE obituary (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, submitter_email TEXT, slug TEXT)")
    c.execute(
        "CREATE TABLE obituary_removal_request (request_id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, "
        "requester_email TEXT, reason TEXT NOT NULL)"
    )
    # Test-only rows.
    c.executemany(
        "INSERT INTO obituary VALUES (?,?,?,?)",
        [(1, _t(91), "old@example.test", "a"), (2, _t(89), "recent@example.test", "b"), (3, _t(200), None, "c")],
    )
    c.executemany(
        "INSERT INTO obituary_removal_request VALUES (?,?,?,?)",
        [(1, _t(90.5), "req-old@example.test", "r1"), (2, _t(1), "req-new@example.test", "r2")],
    )
    c.commit()
    yield c
    c.close()


def test_dry_run_counts_and_changes_nothing(conn) -> None:
    assert ob.clear_expired_emails(conn, now=NOW, dry_run=True, param="?") == {
        "obituary": 1,
        "obituary_removal_request": 1,
    }
    assert conn.execute("SELECT submitter_email FROM obituary WHERE id = 1").fetchone()[0] == "old@example.test"


def test_clears_only_rows_older_than_90_days_and_keeps_the_rest(conn) -> None:
    assert ob.clear_expired_emails(conn, now=NOW, param="?") == {"obituary": 1, "obituary_removal_request": 1}
    assert dict(conn.execute("SELECT id, submitter_email FROM obituary")) == {
        1: None,
        2: "recent@example.test",
        3: None,
    }
    assert dict(conn.execute("SELECT request_id, requester_email FROM obituary_removal_request")) == {
        1: None,
        2: "req-new@example.test",
    }
    # The rest of the row stays.
    assert conn.execute("SELECT slug FROM obituary WHERE id = 1").fetchone()[0] == "a"
    # A request's free-text reason goes with its email; a recent one keeps both.
    assert dict(conn.execute("SELECT request_id, reason FROM obituary_removal_request")) == {1: "", 2: "r2"}


def test_default_is_90_days() -> None:
    assert ob.DEFAULT_DAYS == 90
    assert ob.build_parser().parse_args([]).days == 90
