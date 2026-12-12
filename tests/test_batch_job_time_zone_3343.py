"""Batch-jobs stamps carry their zone (#3343).

The warehouse session zone is America/Chicago and the stage stamps are
``timestamp without time zone``, so they hold Chicago wall time. The browser and
this machine run on Eastern time. Served without a zone, a 5-minute-old stamp
read as Eastern looked 65 minutes old, and the page called Transcripts stalled.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from zoneinfo import ZoneInfo

import pytest

from api.batch_jobs import batch_job_db
from api.batch_jobs.batch_job_db import _iso_ts, _session_tz

CHICAGO = ZoneInfo("America/Chicago")
EASTERN = ZoneInfo("America/New_York")


@pytest.fixture(autouse=True)
def _clear_tz_cache():
    batch_job_db._SESSION_TZ.clear()
    yield
    batch_job_db._SESSION_TZ.clear()


def test_chicago_stamp_read_in_eastern_is_five_minutes_old_not_sixty_five():
    now = datetime.now(UTC)
    stamp = (now - timedelta(minutes=5)).astimezone(CHICAGO).replace(tzinfo=None)  # as the DB stores it

    served = _iso_ts(stamp, CHICAGO)

    assert served.endswith("+00:00")
    age = now.astimezone(EASTERN) - datetime.fromisoformat(served)  # an Eastern reader's clock
    assert timedelta(minutes=4, seconds=50) < age < timedelta(minutes=5, seconds=10)


def test_aware_stamps_are_served_in_utc():
    stamp = datetime(2026, 12, 12, 8, 49, 53, tzinfo=EASTERN)
    assert _iso_ts(stamp, CHICAGO) == "2026-12-12T13:49:53+00:00"


def test_utc_text_sorts_in_time_order_across_zones():
    earlier = _iso_ts(datetime(2026, 12, 12, 7, 0), CHICAGO)  # 13:00 UTC
    later = _iso_ts(datetime(2026, 12, 12, 8, 30, tzinfo=EASTERN), CHICAGO)  # 13:30 UTC
    assert max(earlier, later) == later


def test_empty_values_stay_empty():
    assert _iso_ts(None, CHICAGO) == ""
    assert _iso_ts("", CHICAGO) == ""


def test_session_tz_reads_show_timezone_and_caches_it():
    cur = MagicMock()
    cur.__enter__.return_value = cur
    cur.fetchone.return_value = ("America/Chicago",)
    conn = MagicMock()
    conn.cursor.return_value = cur

    assert _session_tz(conn) == CHICAGO
    assert _session_tz(conn) == CHICAGO
    cur.execute.assert_called_once_with("SHOW TimeZone")


def test_session_tz_failure_is_not_cached_and_falls_back_to_local():
    conn = MagicMock()
    conn.cursor.side_effect = RuntimeError("no database")
    assert _session_tz(conn) is None
    assert "tz" not in batch_job_db._SESSION_TZ
    naive = datetime(2026, 12, 12, 8, 0)
    assert _iso_ts(naive, None) == naive.astimezone().astimezone(UTC).isoformat()


def test_freshest_text_max_matches_time_order_once_all_are_utc():
    """The launcher takes ``max()`` of these strings (``_dashboard_runtime``)."""
    batch_row = _iso_ts(datetime(2026, 12, 12, 7, 40, tzinfo=CHICAGO))  # aware batch-run stamp, 13:40 UTC
    transcript = _iso_ts(datetime(2026, 12, 12, 7, 49), CHICAGO)  # naive Chicago stamp, 13:49 UTC
    assert max(batch_row, transcript) == transcript
    assert batch_row.endswith("+00:00") and transcript.endswith("+00:00")
