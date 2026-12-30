"""The platform nightly job (#5725): its steps run against fakes. No network, no database, no dbt."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from hosting import platform_nightly as pn

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 30, 7, tzinfo=UTC)
PLACE = "gold.upcoming_meeting"
READ = {
    "portals_due": 900, "portals_asked": 800, "portals_read": 780, "refused": 5, "errors": 15, "portals_left": 100,
    "meetings_new": 120, "agenda_links_new": 80, "minutes_links_new": 40, "upcoming_meetings_read": 2000,
    "platforms_stopped": [], "network_down": False,
}


class Night:
    """The outside world of one run."""

    def __init__(self, tmp_path: Path, **over):
        (tmp_path / "dbt_project").mkdir(exist_ok=True)
        (tmp_path / "dbt_project" / "dbt_project.yml").write_text("name: x\n")
        self.root = tmp_path
        self.due = over.get("due", dict(READ))
        self.read_code = over.get("read_code", 0)
        self.read_error = over.get("read_error")
        self.build_code = over.get("build_code", 0)
        self.counts = over.get("counts", [{PLACE: 20}, {PLACE: 29}])
        self.held = over.get("held", [])
        self.alerts: list[tuple[str, str]] = []
        self.dbt: list[tuple[list[str], float]] = []
        self.cleared = 0
        self.order: list[str] = []
        self.minutes: list[float] = []

    def read(self, _root, max_minutes):
        self.order.append("read")
        self.minutes.append(max_minutes)
        if self.read_error:
            raise self.read_error
        return self.read_code, self.due

    def build(self, args, *, cwd, wait_minutes=0.0):
        self.order.append("build")
        self.dbt.append((list(args), wait_minutes))
        return self.build_code

    def clear(self):
        self.cleared += 1
        return True

    def run(self, **kw) -> int:
        return pn.run_platform_nightly(
            root=self.root, read=self.read, run_guarded=self.build, parse=lambda _p: 0,
            protected=lambda _p, _n: self.held, count=lambda _p, _n: self.counts.pop(0), clear_cache=self.clear,
            alert=lambda title, text: self.alerts.append((title, text)), now=lambda: NOW, **kw,
        )

    @property
    def record(self) -> dict:
        return pn.read_runs(self.root)[-1]


def test_a_good_night_reads_then_builds_and_records_what_came_in(tmp_path):
    night = Night(tmp_path)
    assert night.run() == 0
    assert night.order == ["read", "build"] and night.minutes == [90]
    [(args, wait)] = night.dbt
    assert args[0] == "build" and wait == 60 and "--target" not in args
    assert [a for a in args if a in pn.NIGHTLY_MODELS] == list(pn.NIGHTLY_MODELS)
    assert not any(a.startswith("+") or a.endswith("+") for a in args)
    record = night.record
    assert record["status"] == "ok" and record["finished_at"]
    assert (record["portals_read"], record["portals_refused"], record["meetings_new"], record["agenda_links_new"],
            record["minutes_links_new"], record["portals_left"]) == (780, 5, 120, 80, 40, 100)
    assert record["counts_after"][PLACE] == 29 and night.cleared == 1 and night.alerts == []


def test_a_night_with_nothing_due_is_a_good_night(tmp_path):
    night = Night(tmp_path, due={**READ, "portals_due": 0, "portals_asked": 0, "portals_read": 0})
    assert night.run() == 0 and night.record["status"] == "ok"


@pytest.mark.parametrize("over", [
    {"read_code": 1},
    {"due": None},
    {"read_error": OSError("secret detail")},
    {"due": {**READ, "portals_read": 0, "refused": 800}},  # every portal refused
    {"due": {**READ, "network_down": True}},
])
def test_a_failed_read_still_builds_what_was_landed_then_fails(tmp_path, over):
    night = Night(tmp_path, **over)
    assert night.run() == 1
    assert len(night.dbt) == 1 and night.cleared == 1
    assert night.record["status"] == "failed" and night.record["failed_step"] == "read"
    [(title, text)] = night.alerts
    assert title == "platform-nightly failed" and text.startswith("Step read failed at ") and "secret" not in text


def test_a_busy_build_lock_skips_the_night_and_says_so(tmp_path):
    night = Night(tmp_path, build_code=pn.dbt_guard.EXIT_BUSY)
    assert night.run() == 0
    assert night.record["status"] == "skipped" and night.cleared == 0 and night.record["meetings_new"] == 120
    [(title, text)] = night.alerts
    assert title == "platform-nightly skipped" and text.startswith("Step build skipped at ")


def test_a_failed_read_and_a_busy_lock_is_a_failure(tmp_path):
    night = Night(tmp_path, build_code=pn.dbt_guard.EXIT_BUSY, read_code=1)
    assert night.run() == 1 and night.record["failed_step"] == "read"


@pytest.mark.parametrize(
    ("over", "step"),
    [
        ({"build_code": 2}, "build"),
        ({"held": ["upcoming_meeting"]}, "check"),
        ({"counts": [{PLACE: 100}, {PLACE: 40}]}, "counts"),  # the table lost more than 10% of its rows
    ],
)
def test_a_failed_step_is_recorded_and_alerted(tmp_path, over, step):
    night = Night(tmp_path, **over)
    assert night.run() == 1
    assert night.record["status"] == "failed" and night.record["failed_step"] == step
    assert night.alerts[0][1].startswith(f"Step {step} failed")
    if step == "check":
        assert night.dbt == []  # a protected model is never built


@pytest.mark.parametrize("step", ["read", "build"])
def test_a_stop_from_systemd_still_writes_the_line_and_alerts(tmp_path, step):
    night = Night(tmp_path)

    def stop(*_a, **_kw):
        raise pn.Stopped("signal 2")

    if step == "read":
        night.read = stop
    else:
        night.build = stop
    assert night.run() == 1
    assert night.record["failed_step"] == step and len(night.alerts) == 1


def test_a_dry_run_runs_and_writes_nothing(tmp_path):
    night = Night(tmp_path)
    assert night.run(dry_run=True) == 0
    assert night.order == [] and not (tmp_path / pn.RUNS_FILE).exists()


def test_the_read_is_the_due_reader_of_this_interpreter_on_the_local_warehouse(tmp_path, monkeypatch):
    seen = {}

    def child(cmd, *, cwd, env):
        summary = Path(cmd[cmd.index("--summary-file") + 1])
        assert not summary.exists()  # last night's numbers are gone first
        summary.write_text(json.dumps(READ))
        seen.update(cmd=cmd, cwd=cwd, env=env)
        return 0

    old = tmp_path / pn.READ_SUMMARY
    old.parent.mkdir(parents=True)
    old.write_text("{}")
    monkeypatch.setattr(pn, "run_stoppable", child)
    monkeypatch.setenv("LOCAL_DATABASE_URL", "postgresql://local/db")

    assert pn._read_due(tmp_path, 90.0) == (0, READ)
    assert seen["cmd"][0] == pn.sys.executable
    assert seen["cmd"][1:8] == ["-m", "scrapers.platforms.run", "--due", "--apply", "--max-minutes", "90",
                                "--summary-file"]
    assert seen["env"]["SURVEY_DATABASE_URL"] == "postgresql://local/db" and seen["cwd"] == tmp_path
    assert not any("postgresql" in part for part in seen["cmd"])  # no password on the command line


def test_the_reader_takes_the_options_the_job_gives_it():
    from scrapers.platforms import run as run_mod

    args = run_mod.build_parser().parse_args(pn.read_args(90.0, Path("s.json"))[2:])
    assert args.due and args.apply and args.max_minutes == 90 and args.summary_file == Path("s.json")


def test_every_listed_model_is_in_the_project_and_none_is_protected():
    from hosting.nightly_guard import PROTECTED_TAG

    config = yaml.safe_load((ROOT / "dbt_project" / "dbt_project.yml").read_text())["models"]["open_navigator_dbt"]
    protected: set[str] = set()

    def walk(node):
        for key, value in node.items():
            if isinstance(value, dict) and not key.startswith("+"):
                if PROTECTED_TAG in (value.get("+tags") or []):
                    protected.add(key)
                walk(value)

    walk(config)
    for name in pn.NIGHTLY_MODELS:
        assert (ROOT / "dbt_project" / "models" / "marts" / f"{name}.sql").is_file()
        assert name not in protected


def test_the_units_run_the_job_from_the_jobs_checkout_after_midnight():
    systemd = ROOT / "packages" / "hosting" / "systemd"
    service = (systemd / "platform-nightly.service").read_text()
    assert "core_lib.jobs_checkout run --job %n -- -m hosting.platform_nightly" in service
    assert "KillSignal=SIGINT" in service and "TimeoutStartSec=4h" in service
    assert "OnCalendar=*-*-* 00:30:00 America/Chicago" in (systemd / "platform-nightly.timer").read_text()
