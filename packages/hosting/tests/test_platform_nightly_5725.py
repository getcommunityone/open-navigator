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


LANDED = {"files_read": 3000, "files_with_text": 2700, "agendas_picked": 1500, "agendas_with_items": 900}
ALL_STEPS = ["read", "--upcoming", "--days", "items", "stills", "build"]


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
        self.codes = over.get("codes", {})  # step module or first option -> exit code or exception
        self.steps: list[tuple[list[str], float]] = []

    def read(self, _root, max_minutes):
        self.order.append("read")
        self.minutes.append(max_minutes)
        if self.read_error:
            raise self.read_error
        return self.read_code, self.due

    def step(self, _root, args, minutes):
        name = {"agenda_items": "items", "reel_stills": "stills"}.get(args[0].rsplit(".", 1)[-1], args[1])
        self.order.append(name)
        self.steps.append((list(args), minutes))
        code = self.codes.get(name, 0)
        if isinstance(code, Exception):
            raise code
        return code

    def build(self, args, *, cwd, wait_minutes=0.0):
        self.order.append("build")
        self.dbt.append((list(args), wait_minutes))
        return self.build_code

    def clear(self):
        self.cleared += 1
        return True

    def run(self, **kw) -> int:
        return pn.run_platform_nightly(
            root=self.root, read=self.read, run_step=self.step, landed=lambda _since: dict(LANDED), run_guarded=self.build, parse=lambda _p: 0,
            protected=lambda _p, _n: self.held, count=lambda _p, _n: self.counts.pop(0), clear_cache=self.clear,
            alert=lambda title, text: self.alerts.append((title, text)), now=lambda: NOW, **kw,
        )

    @property
    def record(self) -> dict:
        return pn.read_runs(self.root)[-1]


def test_a_good_night_reads_then_builds_and_records_what_came_in(tmp_path):
    night = Night(tmp_path)
    assert night.run() == 0
    assert night.order == ALL_STEPS and night.minutes == [pn.MAX_MINUTES]
    [(args, wait)] = night.dbt
    assert args[0] == "build" and wait == pn.WAIT_MINUTES and "--target" not in args
    assert [a for a in args if a in pn.NIGHTLY_MODELS] == list(pn.NIGHTLY_MODELS)
    assert not any(a.startswith("+") or a.endswith("+") for a in args)
    record = night.record
    assert record["status"] == "ok" and record["finished_at"]
    assert (record["portals_read"], record["portals_refused"], record["meetings_new"], record["agenda_links_new"],
            record["minutes_links_new"], record["portals_left"]) == (780, 5, 120, 80, 40, 100)
    assert {k: record[k] for k in LANDED} == LANDED and record["out_of_time"] == []
    assert set(record["steps"]) == {"read", "text_upcoming", "text_recent", "items", "stills", "build"}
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


@pytest.mark.parametrize(("name", "code", "step"), [
    ("--upcoming", 1, "text_upcoming"), ("--days", OSError("secret detail"), "text_recent"), ("items", 2, "items"),
])
def test_a_failed_text_or_items_step_stops_nothing_after_it_and_is_reported(tmp_path, name, code, step):
    night = Night(tmp_path, codes={name: code})
    assert night.run() == 1
    assert night.order == ALL_STEPS and night.cleared == 1  # what landed is built
    assert night.record["failed_step"] == step and night.record["files_read"] == 3000
    [(_title, text)] = night.alerts
    assert text.startswith(f"Step {step} failed at ") and "secret" not in text


def test_two_failed_steps_are_both_named(tmp_path):
    night = Night(tmp_path, read_code=1, codes={"items": 1})
    assert night.run() == 1 and night.record["failed_step"] == "read and items"


def test_a_step_that_runs_out_of_time_is_noted_and_the_night_is_good(tmp_path):
    night = Night(tmp_path, codes={"--days": pn.OUT_OF_TIME})
    assert night.run() == 0 and night.order == ALL_STEPS
    assert night.record["status"] == "ok" and night.record["out_of_time"] == ["text_recent"] and night.alerts == []


def test_with_the_network_down_no_file_is_asked_for(tmp_path):
    night = Night(tmp_path, due={**READ, "network_down": True})
    assert night.run() == 1 and night.order == ["read", "items", "build"]


def test_a_count_that_fails_loses_only_the_numbers(tmp_path):
    night = Night(tmp_path)

    def no_count(_since):
        raise OSError("no database")

    code = pn.run_platform_nightly(
        root=night.root, read=night.read, run_step=night.step, landed=no_count, run_guarded=night.build,
        parse=lambda _p: 0, protected=lambda _p, _n: [], count=lambda _p, _n: night.counts.pop(0),
        clear_cache=night.clear, alert=lambda *_a: None, now=lambda: NOW)
    assert code == 0 and night.record["files_read"] is None


def test_a_step_past_its_limit_is_stopped_and_what_it_saved_stays(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCAL_DATABASE_URL", "postgresql://local/db")
    monkeypatch.setattr(pn.sys, "executable", "/bin/sh")
    seen = {}

    def child(cmd, *, cwd, env, timeout):
        seen.update(cmd=cmd, env=env, timeout=timeout)
        raise pn.subprocess.TimeoutExpired(cmd, timeout)

    monkeypatch.setattr(pn, "run_stoppable", child)
    assert pn._run_step(tmp_path, ["x.y", "--z"], 15.0) == pn.OUT_OF_TIME
    assert seen["cmd"][1:] == ["-m", "x.y", "--z"] and seen["timeout"] == 900
    assert seen["env"]["NEON_DATABASE_URL_DEV"] == "postgresql://local/db"  # the text commands take this one first
    assert not any("postgresql" in part for part in seen["cmd"])


def test_a_real_child_past_its_time_is_asked_to_end(tmp_path):
    from hosting.topic_nightly import run_stoppable

    code = "import signal,sys,time,pathlib\ntry:\n time.sleep(30)\nexcept KeyboardInterrupt:\n pathlib.Path('saved').touch()"
    with pytest.raises(pn.subprocess.TimeoutExpired):
        run_stoppable([pn.sys.executable, "-c", code], cwd=tmp_path, env={}, timeout=2)
    assert (tmp_path / "saved").exists()


def test_the_text_and_items_commands_take_the_options_the_job_gives_them(monkeypatch):
    from scrapers.platforms import agenda_items, doctext

    from ingestion.meetings import reel_stills

    seen = []
    monkeypatch.setattr(doctext, "run", lambda **kw: seen.append(kw) or (0, 0))
    monkeypatch.setattr(doctext, "_resolve_dsn", lambda: "x")
    monkeypatch.setattr(agenda_items, "run", lambda *a: seen.append(a) or (0, 0))
    monkeypatch.setattr(agenda_items, "_resolve_dsn", lambda: "x")
    mains = {"scrapers.platforms.doctext": doctext.main, "scrapers.platforms.agenda_items": agenda_items.main}
    steps = {name: args for name, _minutes, args in pn.TEXT_STEPS}
    assert steps.pop("stills") == ("ingestion.meetings.reel_stills", "--limit", "15") and callable(reel_stills.main)
    for args in steps.values():
        assert mains[args[0]](list(args[1:])) == 0
    upcoming, recent, items = seen
    assert upcoming["upcoming_only"] and upcoming["days"] is None and recent["days"] == 60
    assert upcoming["concurrency"] == recent["concurrency"] == 12 and items == ("x", None, False, 4)


def test_the_night_fits_between_the_backup_and_the_topic_job():
    longest = pn.MAX_MINUTES + pn.READ_GRACE_MINUTES + sum(m for _n, m, _a in pn.TEXT_STEPS)
    latest = pn.LATEST_BUILD_AT[0] * 60 + pn.LATEST_BUILD_AT[1]
    assert 1 * 60 + 55 + longest + 15 <= latest  # some time to wait even after the longest read
    assert latest + 25 <= pn.TOPIC_NIGHTLY_AT[0] * 60 + pn.TOPIC_NIGHTLY_AT[1]
    timer = (ROOT / "packages" / "hosting" / "systemd" / "topic-nightly.timer").read_text()
    assert "OnCalendar=*-*-* {:02}:{:02}:00 America/Chicago".format(*pn.TOPIC_NIGHTLY_AT) in timer


@pytest.mark.parametrize(("central", "wait"), [
    ("01:00", 45), ("04:10", 45), ("04:40", 20), ("04:59", 1),
    ("05:00", None), ("05:29", None),  # topic-nightly gives up its night when a build is running at 5:30
    ("05:30", 45), ("09:00", 45), ("23:50", 45),
])
def test_the_build_never_starts_just_before_the_topic_job(central, wait):
    at = datetime.fromisoformat(f"2026-12-31T{central}:00-06:00").astimezone(UTC)
    assert pn.build_wait(at) == wait


def test_a_night_too_late_to_build_is_skipped_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(pn, "build_wait", lambda _at: None)
    night = Night(tmp_path)
    assert night.run() == 0 and night.dbt == []
    assert night.record["status"] == "skipped" and night.alerts[0][0] == "platform-nightly skipped"


def test_a_platform_that_stopped_answering_is_in_the_nights_line(tmp_path):
    night = Night(tmp_path, due={**READ, "platforms_stopped": ["legistar"], "platforms_waiting": ["vimeo"],
                                 "portals_waiting": 1136})
    assert night.run() == 0
    record = night.record
    assert (record["platforms_stopped"], record["platforms_waiting"], record["portals_waiting"]) == (
        ["legistar"], ["vimeo"], 1136)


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

    def child(cmd, *, cwd, env, timeout):
        assert timeout == (90 + pn.READ_GRACE_MINUTES) * 60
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


def test_the_units_run_the_job_from_the_jobs_checkout_after_the_backup():
    systemd = ROOT / "packages" / "hosting" / "systemd"
    service = (systemd / "platform-nightly.service").read_text()
    assert "core_lib.jobs_checkout run --job %n -- -m hosting.platform_nightly" in service
    assert "KillSignal=SIGINT" in service and "TimeoutStartSec=4h" in service
    assert "OnCalendar=*-*-* 01:55:00 America/Chicago" in (systemd / "platform-nightly.timer").read_text()
