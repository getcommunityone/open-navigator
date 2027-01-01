"""A database restart during the nightly topic job gets one second try; any other failure stops it (#5883). No database."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from hosting import dbt_guard
from hosting import topic_nightly as tn

DOWN = None


class Night:
    """One run with the dbt exit codes given, and what the database says about its start each time it is asked."""

    def __init__(self, tmp_path: Path, codes: list[int], starts: list[str | None]):
        (tmp_path / "dbt_project").mkdir()
        (tmp_path / "dbt_project" / "dbt_project.yml").write_text("name: test\n")
        self.codes, self.starts = codes, starts
        self.steps: list[tuple[str, float]] = []
        self.alerts: list[str] = []
        self.records: list[tn.RunRecord] = []
        self.time = 0.0
        self.code = tn.run_topic_nightly(
            root=tmp_path, run_guarded=self._dbt, parse=lambda _: 0, protected=lambda *_: [], count=lambda *_: {},
            clear_cache=lambda: True, alert=lambda _, text: self.alerts.append(text),
            write_record=lambda _, record: self.records.append(record),
            now=lambda: datetime(2026, 12, 31, 11, 30, tzinfo=UTC),
            clock=lambda: self.time, sleep=self._sleep, database_started=self._started,
        )  # fmt: skip

    def _dbt(self, args, *, cwd, wait_minutes):
        self.steps.append(("meetings" if "--selector" in args else "topics", wait_minutes))
        return self.codes.pop(0)

    def _started(self) -> str | None:
        return self.starts.pop(0) if len(self.starts) > 1 else self.starts[0]

    def _sleep(self, seconds: float) -> None:
        self.time += seconds


@pytest.mark.parametrize(
    ("starts", "waited"),
    [
        (["05:00", "06:23"], False),  # already back when dbt gives up
        (["05:00", DOWN, DOWN, "06:23"], True),  # still down, then back
    ],
)
def test_a_step_that_loses_the_database_runs_once_more(tmp_path, starts, waited):
    night = Night(tmp_path, codes=[2, 0, 0], starts=starts)
    assert night.code == tn.EXIT_OK and night.alerts == []
    # The second try waits for a build that took the lock in between, rather than skip the night.
    assert night.steps == [("meetings", 0.0), ("meetings", tn.TOPICS_WAIT_MINUTES), ("topics", tn.TOPICS_WAIT_MINUTES)]
    assert (night.time > 0) == waited
    assert night.records[0].status == "ok" and night.records[0].retried == ["meetings"]


def test_the_topics_step_gets_its_own_second_try(tmp_path):
    night = Night(tmp_path, codes=[2, 0, 2, 0], starts=["05:00", "06:23", "06:23", "07:10"])
    assert night.code == tn.EXIT_OK and [s for s, _ in night.steps] == ["meetings"] * 2 + ["topics"] * 2
    assert night.records[0].retried == ["meetings", "topics"]


@pytest.mark.parametrize("second", [2, dbt_guard.EXIT_BUSY])
def test_a_second_failure_stops_the_night(tmp_path, second):
    night = Night(tmp_path, codes=[2, second], starts=["05:00", "06:23", "06:40"])
    assert night.code == tn.EXIT_FAIL and len(night.steps) == 2
    assert night.records[0].failed_step == "meetings" and night.records[0].exit_code == second
    assert len(night.alerts) == 1


def test_a_database_that_stays_down_stops_the_night_after_ten_minutes(tmp_path):
    night = Night(tmp_path, codes=[2], starts=["05:00", DOWN])
    assert night.code == tn.EXIT_FAIL and len(night.steps) == 1 and len(night.alerts) == 1
    assert night.time == pytest.approx(600, abs=tn.DATABASE_POLL_SECONDS)


@pytest.mark.parametrize("starts", [["05:00"], [DOWN, "05:00"]])
def test_any_other_failure_stops_at_once(tmp_path, starts):
    """The database never restarted, or we couldn't ask before the step, so we can't say it did."""
    night = Night(tmp_path, codes=[2], starts=starts)
    assert night.code == tn.EXIT_FAIL and len(night.steps) == 1 and len(night.alerts) == 1
    assert night.time == 0 and night.records[0].retried == []


def test_no_database_address_is_an_unknown_start(monkeypatch):
    for var in ("LOCAL_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL"):
        monkeypatch.delenv(var, raising=False)
    assert tn._database_started() is None
