"""The council lists nightly job (#6065): its steps run against fakes. No network, no database, no dbt."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from hosting import officials_nightly as on

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime(2027, 1, 2, 7, tzinfo=UTC)
TERMS = "gold.council_member_term"
READ = {"places_due": 400, "places_read": 300, "places_left": 100, "councils_read": 120, "members_found": 800,
        "refused": 4, "errors": 9}


class Night:
    def __init__(self, tmp_path: Path, **over):
        (tmp_path / "dbt_project").mkdir(exist_ok=True)
        (tmp_path / "dbt_project" / "dbt_project.yml").write_text("name: x\n")
        self.root, self.over = tmp_path, over
        self.counts = over.get("counts", [{TERMS: 900}, {TERMS: 950}])
        self.alerts: list[tuple[str, str]] = []
        self.dbt: list[list[str]] = []
        self.order: list[str] = []
        self.cleared = 0

    def step(self, root, args, _minutes):
        name = args[0].rsplit(".", 1)[1]
        self.order.append(name)
        code = self.over.get(name, 0)
        if isinstance(code, BaseException):
            raise code
        if name == "read_pages" and self.over.get("read", READ):
            (root / on.READ_SUMMARY).write_text(json.dumps(self.over.get("read", READ)))
        return code

    def build(self, args, **_kw):
        self.order.append("build")
        self.dbt.append(list(args))
        return self.over.get("build", 0)

    def changed(self, since):
        assert since == NOW
        if self.over.get("changed") is None:
            raise OSError("no database")
        return self.over["changed"]

    def clear(self):
        self.cleared += 1
        return True

    def run(self, **kw) -> int:
        return on.run_officials_nightly(
            root=self.root, run_step=self.step, run_guarded=self.build, parse=lambda _p: 0,
            protected=lambda _p, _n: self.over.get("held", []), count=lambda _p, _n: self.counts.pop(0),
            changed=self.changed, clear_cache=self.clear, alert=lambda title, text: self.alerts.append((title, text)), now=lambda: NOW, **kw)

    @property
    def record(self) -> dict:
        return on.read_runs(self.root)[-1]


def test_a_good_night_reads_looks_back_builds_and_writes_its_line(tmp_path):
    night = Night(tmp_path, changed=2)
    assert night.run() == 0 and night.order == ["read_pages", "archive_history", "build"]
    assert [a for a in night.dbt[0] if a in on.NIGHTLY_MODELS] == list(on.NIGHTLY_MODELS) and "--target" not in night.dbt[0]
    record = night.record
    assert record["status"] == "ok" and {k: record[k] for k in READ} == READ
    assert night.cleared == 1 and night.alerts == [] and record["councils_changed"] == 2


def test_a_change_count_that_fails_loses_only_the_number(tmp_path):
    night = Night(tmp_path)
    assert night.run() == 0 and night.record["councils_changed"] is None


@pytest.mark.parametrize(("over", "step"), [
    ({"read_pages": 1}, "websites"),
    ({"read_pages": OSError("secret detail")}, "websites"),
    ({"read": {**READ, "councils_read": 0}}, "websites"),  # pages answered, but no council could be read
    ({"archive_history": 1}, "archive"),  # archive.org refused us
])
def test_a_failed_step_still_builds_what_landed_then_alerts(tmp_path, over, step):
    night = Night(tmp_path, **over)
    assert night.run() == 1 and night.order == ["read_pages", "archive_history", "build"] and night.cleared == 1
    assert night.record["status"] == "failed" and night.record["failed_step"] == step
    [(title, text)] = night.alerts
    assert title == "officials-nightly failed" and text.startswith(f"Step {step} failed at ") and "secret" not in text


def test_last_nights_numbers_are_never_repeated(tmp_path):
    Night(tmp_path).run()
    night = Night(tmp_path, read_pages=1, read=None)
    assert night.run() == 1 and night.record["places_read"] is None


def test_a_step_out_of_time_is_noted_and_the_night_is_good(tmp_path):
    night = Night(tmp_path, archive_history=on.OUT_OF_TIME)
    assert night.run() == 0 and night.record["out_of_time"] == ["archive"] and night.alerts == []


def test_a_busy_build_lock_skips_the_night_and_says_so(tmp_path):
    night = Night(tmp_path, build=on.dbt_guard.EXIT_BUSY)
    assert night.run() == 0 and night.record["status"] == "skipped" and night.cleared == 0
    assert night.alerts[0][0] == "officials-nightly skipped"


@pytest.mark.parametrize(("over", "step"), [
    ({"build": 2}, "build"), ({"held": ["council_member_term"]}, "check"), ({"counts": [{TERMS: 100}, {TERMS: 40}]}, "counts"),
])
def test_a_failed_build_protected_table_or_lost_rows_is_recorded_and_alerted(tmp_path, over, step):
    night = Night(tmp_path, **over)
    assert night.run() == 1 and night.record["failed_step"] == step and len(night.alerts) == 1
    if step == "check":
        assert night.dbt == []


def test_a_stop_from_systemd_still_writes_the_line_and_alerts(tmp_path):
    night = Night(tmp_path, archive_history=on.Stopped("signal 2"))
    assert night.run() == 1 and night.record["failed_step"] == "archive" and len(night.alerts) == 1


def test_a_dry_run_runs_and_writes_nothing(tmp_path):
    night = Night(tmp_path)
    assert night.run(dry_run=True) == 0 and night.order == [] and not (tmp_path / on.RUNS_FILE).exists()


def test_the_reader_takes_the_options_the_job_gives_it():
    from scrapers.officials import crawl

    (_, _, read), (_, _, archive) = on.read_steps(35, Path("s.json"))
    args = crawl.build_parser().parse_args(list(read[1:]))
    assert args.due and args.apply and args.max_minutes == 35 and args.summary_file == Path("s.json")
    assert archive == ("scrapers.officials.archive_history", "--max-minutes", "15", "--apply")


def test_the_units_run_it_from_the_jobs_checkout_with_time_for_the_whole_night():
    systemd = ROOT / "packages" / "hosting" / "systemd"
    service = (systemd / "officials-nightly.service").read_text()
    assert "core_lib.jobs_checkout run --job %n -- -m hosting.officials_nightly" in service
    assert "KillSignal=SIGINT" in service and "TimeoutStartSec=3h" in service
    assert "OnCalendar=*-*-* 00:45:00 America/Chicago" in (systemd / "officials-nightly.timer").read_text()
    reading = on.MAX_MINUTES + on.READ_GRACE_MINUTES + on.ARCHIVE_MINUTES + on.ARCHIVE_GRACE_MINUTES
    assert reading + on.WAIT_MINUTES <= 150
    for name in on.NIGHTLY_MODELS:
        assert (ROOT / "dbt_project" / "models" / "marts" / f"{name}.sql").is_file()
