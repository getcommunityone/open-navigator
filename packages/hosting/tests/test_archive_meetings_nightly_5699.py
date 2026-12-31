"""The nightly archive.org step: what runs, in which order, and what a failure does (#5699). No network, no database."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from hosting import archive_meetings_nightly as nightly
from hosting import dbt_guard
from ingestion.internet_archive import catalog
from ingestion.internet_archive.captions import FetchSummary

NOW = datetime(2026, 12, 31, 6, 30, tzinfo=UTC)


def _run(tmp_path: Path, **steps):
    calls: list = []
    alerts: list = []

    def step(name, result):
        def call(*args):
            # The two builds share one function: the towns first, the site's list last (#5700).
            which = "list" if args[-1] is nightly.LIST_MODELS else name
            calls.append((which, args[1:]))
            got = steps.get(which, result)
            if isinstance(got, BaseException):
                raise got
            return got

        return call

    code = nightly.run_archive_meetings_nightly(
        root=tmp_path,
        max_captions=50,
        items=step("items", 0),
        build=step("places", 0),
        fetch=step("captions", FetchSummary(asked=3, with_text=2)),
        load=step("load", 2),
        alert=lambda *a: alerts.append(a),
        now=lambda: NOW,
        clock=lambda: 0.0,
    )
    return code, calls, alerts, nightly.read_runs(tmp_path)


def test_a_good_night_runs_the_five_steps_in_order(tmp_path):
    code, calls, alerts, (record,) = _run(tmp_path)
    assert (
        code == 0
        and alerts == []
        and [c[0] for c in calls] == ["items", "places", "captions", "load", "list"]
    )
    assert calls[0][1] == (date(2026, 12, 17),) and calls[2][1] == (50,)
    assert (
        record["status"],
        record["captions_asked"],
        record["loaded"],
        record["places_built"],
        record["list_built"],
    ) == ("ok", 3, 2, True, True)


def test_the_next_night_starts_two_days_before_the_last_one(tmp_path):
    _run(tmp_path)
    _code, calls, _alerts, _runs = _run(tmp_path)
    assert calls[0][1] == (date(2026, 12, 29),)


@pytest.mark.parametrize(
    ("step", "failure"),
    [
        ("items", 3),
        ("places", 1),
        ("captions", FetchSummary(asked=1, stopped="archive.org refused")),
        ("load", OSError("x")),
        ("list", 1),
    ],
)
def test_a_failed_step_is_reported_and_what_was_fetched_is_still_loaded(
    tmp_path, step, failure
):
    code, calls, alerts, (record,) = _run(tmp_path, **{step: failure})
    assert code == 1 and record["failed_step"] == step
    assert [c[0] for c in calls][-2:] == ["load", "list"]
    ((title, text),) = alerts
    assert title == "archive-meetings-nightly failed" and text.startswith(
        f"Step {step} failed at "
    )


def test_a_failed_list_does_not_move_the_date(tmp_path):
    _run(tmp_path, items=3)
    _code, calls, _alerts, _runs = _run(tmp_path)
    assert calls[0][1] == (date(2026, 12, 17),)


def test_a_busy_build_does_not_fail_the_night(tmp_path):
    code, _calls, alerts, (record,) = _run(tmp_path, places=dbt_guard.EXIT_BUSY)
    assert code == 0 and alerts == [] and record["places_built"] is False


def test_a_busy_list_build_does_not_fail_the_night(tmp_path):
    code, _calls, alerts, (record,) = _run(tmp_path, list=dbt_guard.EXIT_BUSY)
    assert code == 0 and alerts == []
    assert (record["places_built"], record["list_built"]) == (True, False)


def test_a_stop_is_recorded(tmp_path):
    code, calls, alerts, (record,) = _run(
        tmp_path, captions=nightly.Stopped("signal 15")
    )
    assert (
        code == 1
        and calls[-1][0] == "captions"
        and record["failed_step"] == "captions"
        and len(alerts) == 1
    )


def test_a_dry_run_does_nothing(tmp_path):
    assert nightly.run_archive_meetings_nightly(root=tmp_path, dry_run=True) == 0
    assert nightly.read_runs(tmp_path) == []


def test_new_items_are_asked_for_by_the_day_they_were_added():
    query = catalog.build_query(
        "community_media", date(2025, 1, 1), "movies", date(2026, 12, 29)
    )
    assert query.endswith(
        "date:[2025-01-01 TO 9999-12-31] AND publicdate:[2026-12-29 TO 9999-12-31]"
    )
    assert "publicdate" not in catalog.build_query("community_media", date(2025, 1, 1))


def test_the_units_start_the_module_between_the_backup_and_the_builds():
    systemd = Path(nightly.__file__).parents[2] / "systemd"
    service = (systemd / "archive-meetings-nightly.service").read_text()
    assert (
        "-m hosting.archive_meetings_nightly" in service
        and "KillSignal=SIGINT" in service
    )
    assert (
        "OnCalendar=*-*-* 02:00:00 America/Chicago"
        in (systemd / "archive-meetings-nightly.timer").read_text()
    )


def test_a_damaged_line_is_skipped(tmp_path):
    path = tmp_path / nightly.RUNS_FILE
    path.parent.mkdir(parents=True)
    path.write_text("{oops\n" + json.dumps({"status": "ok"}) + "\n")
    assert nightly.read_runs(tmp_path) == [{"status": "ok"}]


def test_another_download_in_progress_does_not_fail_the_night(tmp_path):
    code, calls, alerts, (record,) = _run(tmp_path, captions=FetchSummary(busy=True))
    assert code == 0 and alerts == [] and calls[-1][0] == "list"
    assert record["captions_stopped"] == "another run is fetching"
