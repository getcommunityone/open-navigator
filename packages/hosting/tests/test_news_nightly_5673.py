"""The news nightly job (#5673): its steps run against fakes. No network, no database, no dbt, no gh."""

from __future__ import annotations

import csv
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from hosting import news_nightly as nn
from ingestion.news.outlet_feeds import RunSummary

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime(2026, 12, 30, 10, tzinfo=UTC)
PLACE = "gold.place_local_news"


class Night:
    """The outside world of one run."""

    def __init__(self, tmp_path: Path, **over):
        (tmp_path / "dbt_project").mkdir(exist_ok=True)
        (tmp_path / "dbt_project" / "dbt_project.yml").write_text("name: x\n")
        self.root = tmp_path
        self.summary = over.get("summary", RunSummary(feeds=3, feeds_read=3, stories=40, new=7))
        self.read = over.get("read", nn.ArchiveRead(loaded=99, new=2))
        self.build_code = over.get("build_code", 0)
        self.counts = over.get("counts", [{PLACE: 20}, {PLACE: 29}])
        self.held = over.get("held", [])
        self.feeds_error = over.get("feeds_error")
        self.alerts: list[tuple[str, str]] = []
        self.dbt: list[tuple[list[str], float]] = []
        self.cleared = 0
        self.loaded_before: list[int | None] = []

    def feeds(self, _root):
        if self.feeds_error:
            raise self.feeds_error
        return self.summary

    def archive(self, _root, loaded_before):
        self.loaded_before.append(loaded_before)
        return self.read

    def build(self, args, *, cwd, wait_minutes=0.0):
        self.dbt.append((list(args), wait_minutes))
        return self.build_code

    def clear(self):
        self.cleared += 1
        return True

    def run(self, **kw) -> int:
        return nn.run_news_nightly(
            root=self.root, read_feeds=self.feeds, archive=self.archive, run_guarded=self.build,
            parse=lambda _p: 0, protected=lambda _p, _n: self.held, count=lambda _p, _n: self.counts.pop(0),
            clear_cache=self.clear, alert=lambda title, text: self.alerts.append((title, text)),
            now=lambda: NOW, **kw,
        )

    @property
    def record(self) -> dict:
        return nn.read_runs(self.root)[-1]


def test_a_good_night_reads_both_sources_builds_the_pages_and_records_what_it_added(tmp_path):
    night = Night(tmp_path)
    assert night.run() == 0
    [(args, wait)] = night.dbt
    assert args[0] == "build" and wait == nn.WAIT_MINUTES and "--target" not in args
    assert [a for a in args if a in nn.NIGHTLY_MODELS] == list(nn.NIGHTLY_MODELS)
    assert not any(a.startswith("+") or a.endswith("+") for a in args)
    record = night.record
    assert record["status"] == "ok" and record["finished_at"]
    assert (record["new_from_feeds"], record["new_from_archive"], record["archive_run_id"]) == (7, 2, 99)
    assert record["counts_after"][PLACE] == 29 and night.cleared == 1 and night.alerts == []


def test_the_next_night_is_told_which_archive_run_is_already_in(tmp_path):
    Night(tmp_path).run()
    night = Night(tmp_path, read=nn.ArchiveRead(problem="gh is not installed"))
    assert night.run() == 0  # a missing gh never fails the night
    assert night.loaded_before == [99]
    assert night.record["archive_problem"] == "gh is not installed" and night.record["status"] == "ok"
    third = Night(tmp_path)
    third.run()
    assert third.loaded_before == [99]  # a night that read nothing doesn't forget the last one


@pytest.mark.parametrize(
    "over",
    [{"feeds_error": OSError("secret detail")}, {"summary": RunSummary(feeds=3, feeds_read=0, stories=0, new=0)}],
)
def test_no_feed_read_still_builds_then_fails_and_alerts_with_the_step_only(tmp_path, over):
    night = Night(tmp_path, **over)
    assert night.run() == 1
    assert len(night.dbt) == 1 and night.record["failed_step"] == "feeds"
    [(title, text)] = night.alerts
    assert title == "news-nightly failed" and text.startswith("Step feeds failed at ") and "secret" not in text


def test_a_busy_build_lock_skips_the_night_without_an_alert(tmp_path):
    night = Night(tmp_path, build_code=nn.dbt_guard.EXIT_BUSY)
    assert night.run() == 0
    assert night.record["status"] == "skipped" and night.alerts == [] and night.cleared == 0


@pytest.mark.parametrize(
    ("over", "step"),
    [
        ({"build_code": 2}, "build"),
        ({"held": ["news_item"]}, "check"),
        ({"counts": [{PLACE: 100}, {PLACE: 40}]}, "counts"),  # the table lost more than 10% of its rows
    ],
)
def test_a_failed_step_is_recorded_and_alerted(tmp_path, over, step):
    night = Night(tmp_path, **over)
    assert night.run() == 1
    assert night.record["status"] == "failed" and night.record["failed_step"] == step
    assert night.alerts[0][1].startswith(f"Step {step} failed")


def test_a_stop_from_systemd_still_writes_the_line_and_alerts(tmp_path):
    night = Night(tmp_path)

    def stop(args, **_kw):
        raise nn.Stopped("signal 15")

    night.build = stop
    assert night.run() == 1
    assert night.record["failed_step"] == "build" and len(night.alerts) == 1


def test_a_dry_run_runs_and_writes_nothing(tmp_path):
    night = Night(tmp_path)
    assert night.run(dry_run=True) == 0
    assert night.dbt == [] and night.loaded_before == [] and not (tmp_path / nn.RUNS_FILE).exists()


# --- the Internet Archive step --------------------------------------------------------------------------------------


class Gh:
    def __init__(self, runs=None, list_code=0, download_code=0):
        self.runs = [{"databaseId": 123, "conclusion": "success", "createdAt": "2026-12-30T05:20:00Z"}] \
            if runs is None else runs
        self.list_code, self.download_code = list_code, download_code
        self.calls: list[list[str]] = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args[2] == "list":
            return subprocess.CompletedProcess(args, self.list_code, json.dumps(self.runs), "")
        folder = Path(args[args.index("--dir") + 1])
        if self.download_code == 0:
            (folder / "ia-local-news-shard-0").mkdir()
            (folder / "ia-local-news-shard-0" / "sites.jsonl").write_text("")
        return subprocess.CompletedProcess(args, self.download_code, "", "")


def _read(tmp_path, gh: Gh, loaded_before=None, load=lambda _f: 4, now=NOW):
    return nn.read_archive(tmp_path, loaded_before, gh="/bin/gh", run_gh=gh, load=load, now=now)


def test_the_newest_finished_scheduled_run_is_downloaded_and_loaded(tmp_path):
    gh, loaded = Gh(), []
    read = _read(tmp_path, gh, load=lambda folder: loaded.append(folder) or 4)
    assert read == nn.ArchiveRead(loaded=123, new=4, problem=None)
    listing = gh.calls[0]
    assert listing[listing.index("--event") + 1] == "schedule" and nn.ARCHIVE_WORKFLOW in listing
    assert loaded == [tmp_path / nn.ARCHIVE_DIR / "123"]
    assert (loaded[0] / "ia-local-news-shard-0" / "sites.jsonl").exists()


def test_a_run_cancelled_while_it_waited_is_passed_over(tmp_path):
    gh = Gh(runs=[{"databaseId": 125, "conclusion": "cancelled", "createdAt": "2026-12-30T05:20:00Z"},
                  {"databaseId": 123, "conclusion": "success", "createdAt": "2026-12-29T05:20:00Z"}])
    assert _read(tmp_path, gh) == nn.ArchiveRead(loaded=123, new=4, problem=None)


def test_a_run_already_loaded_is_not_downloaded_again(tmp_path):
    gh = Gh()
    assert _read(tmp_path, gh, loaded_before=123) == nn.ArchiveRead(loaded=123, new=0, problem=None)
    assert len(gh.calls) == 1


@pytest.mark.parametrize(
    ("gh", "words"),
    [
        (Gh(runs=[]), "no finished scheduled run yet"),
        (Gh(list_code=1), "could not list the runs"),
        (Gh(download_code=1), "no result to download"),
    ],
)
def test_no_run_or_no_artifact_is_noted_and_nothing_is_loaded(tmp_path, gh, words):
    read = _read(tmp_path, gh, load=lambda _f: pytest.fail("loaded"))
    assert words in read.problem and read.loaded is None
    assert not (tmp_path / nn.ARCHIVE_DIR / "123").exists()  # tried again tomorrow


def test_without_gh_the_step_says_so():
    read = nn.read_archive(Path("."), None, gh=None, run_gh=lambda _a: pytest.fail("ran gh"), now=NOW)
    assert read.problem == "gh is not installed"


def test_a_failed_or_old_run_is_loaded_and_noted(tmp_path):
    gh = Gh(runs=[{"databaseId": 123, "conclusion": "failure", "createdAt": "2026-12-25T05:20:00Z"}])
    read = _read(tmp_path, gh)
    assert read.loaded == 123 and read.new == 4
    assert "ended as failure" in read.problem and "from 2026-12-25" in read.problem


def test_a_load_that_fails_is_noted_by_type_only_and_tried_again(tmp_path):
    def broken(_folder):
        raise ValueError("a headline that must not be logged")

    read = _read(tmp_path, Gh(), load=broken)
    assert read.loaded is None and read.problem == "could not load the run (ValueError)"


def test_gh_is_found_outside_a_services_path_and_uses_its_own_login(tmp_path, monkeypatch):
    monkeypatch.setattr(nn.shutil, "which", lambda _n: None)
    monkeypatch.setattr(nn.Path, "home", classmethod(lambda cls: tmp_path))
    assert nn.gh_bin() is None
    local = tmp_path / ".local" / "bin" / "gh"
    local.parent.mkdir(parents=True)
    local.write_text("")
    assert nn.gh_bin() == str(local)

    seen = {}
    monkeypatch.setenv("GITHUB_TOKEN", "from-dotenv")
    monkeypatch.setattr(nn.subprocess, "run", lambda args, **kw: seen.update(kw["env"]))
    nn._gh(["gh", "run", "list"])
    assert "GITHUB_TOKEN" not in seen and "GH_TOKEN" not in seen


# --- the units and the workflow -------------------------------------------------------------------------------------


def test_the_units_run_the_job_from_the_jobs_checkout_before_the_brief():
    systemd = ROOT / "packages" / "hosting" / "systemd"
    service = (systemd / "news-nightly.service").read_text()
    assert "core_lib.jobs_checkout run --job %n -- -m hosting.news_nightly" in service
    assert "KillSignal=SIGINT" in service
    assert "OnCalendar=*-*-* 04:00:00 America/Chicago" in (systemd / "news-nightly.timer").read_text()


def test_the_archive_is_read_nightly_for_the_sites_that_have_a_place():
    workflow = yaml.safe_load((ROOT / ".github" / "workflows" / "ia-local-news-wayback.yml").read_text())
    on = workflow.get("on", workflow.get(True))  # YAML 1.1 reads a bare `on` as true
    assert on["schedule"] and on["workflow_dispatch"]["inputs"]["sites"]
    sites = workflow["env"]["NIGHTLY_SITES"].split(",")
    assert len(sites) == len(set(sites)) == 13
    seeds = ROOT / "dbt_project" / "seeds"
    with (seeds / "news_outlet.csv").open(encoding="utf-8") as fh:
        curated = {
            row["website_url"].split("//", 1)[-1].split("/")[0].removeprefix("www.")
            for row in csv.DictReader(fh)
            if row["home_jurisdiction_id"] and row["website_url"]
        }
    assert curated <= set(sites), "a curated outlet with a home place is missing from NIGHTLY_SITES"
    job = workflow["jobs"]["read"]
    run = next(s["run"] for s in job["steps"] if "local_news wayback" in s.get("run", ""))
    assert 'SITES="$NIGHTLY_SITES"' in run and "SINCE_DAYS=5" in run
    assert job["strategy"]["matrix"]["shard"].startswith("${{ (github.event_name != 'workflow_dispatch'")
