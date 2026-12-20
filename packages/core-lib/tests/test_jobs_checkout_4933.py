"""The jobs checkout (#4933): source-path mapping, links and the update rules, with git faked."""

from __future__ import annotations

import fcntl
from pathlib import Path

from core_lib import jobs_checkout as jc


def _paths(tmp_path: Path) -> jc.Paths:
    main, jobs = tmp_path / "main", tmp_path / "jobs"
    for root in (main, jobs):
        (root / "packages" / "llm" / "src").mkdir(parents=True)
    (jobs / ".git").write_text("gitdir: elsewhere")
    return jc.Paths(main=main, jobs=jobs)


def test_editable_paths_keep_only_the_main_checkouts_sources(tmp_path):
    paths = _paths(tmp_path)
    site = tmp_path / "site"
    site.mkdir()
    (site / "__editable__.llm.pth").write_text(f"{paths.main}/packages/llm/src\n")
    (site / "distutils-precedence.pth").write_text("import os; x = 1\n")
    (site / "other.pth").write_text("/usr/lib/somewhere\n")
    assert jc.editable_paths(site, paths.main) == [
        paths.main / "packages" / "llm" / "src"
    ]


def test_pth_puts_jobs_sources_first_then_main_site_packages(tmp_path):
    paths = _paths(tmp_path)
    src = [
        paths.main / "packages" / "llm" / "src",
        paths.main / "packages" / "gone" / "src",
    ]
    text = jc.pth_text(
        src, paths, Path("/main/.venv/lib/python3.12/site-packages")
    ).splitlines()
    # a package the jobs checkout doesn't have is left out rather than pointing nowhere
    assert text == [
        str(paths.jobs / "packages" / "llm" / "src"),
        "import site; site.addsitedir('/main/.venv/lib/python3.12/site-packages')",
    ]


def test_links_point_back_at_the_main_checkout_and_skip_missing(tmp_path):
    paths = _paths(tmp_path)
    (paths.main / ".env").write_text("A=1")
    (paths.main / "data" / "cache").mkdir(parents=True)
    made = jc.ensure_links(paths)
    assert made == [".env", "data/cache"]
    assert (paths.jobs / ".env").resolve() == (paths.main / ".env").resolve()
    assert jc.ensure_links(paths) == []  # already right: nothing to do


class FakeGit:
    def __init__(self, dirty: bool = False, fetch_rc: int = 0, checkout_rc: int = 0):
        self.calls: list[list[str]] = []
        self.dirty, self.fetch_rc, self.checkout_rc = dirty, fetch_rc, checkout_rc

    def __call__(self, cmd):
        cmd = list(cmd)
        self.calls.append(cmd)
        if "status" in cmd:
            return 0, " M packages/x.py" if self.dirty else ""
        if "fetch" in cmd:
            return self.fetch_rc, ""
        if "checkout" in cmd:
            return self.checkout_rc, ""
        if "log" in cmd:
            return 0, "abc1234 2026-12-20 subject"
        return 0, ""


def _quiet_venv(monkeypatch):
    monkeypatch.setattr(jc, "ensure_venv", lambda paths: None)


def test_update_checks_out_origin_main(tmp_path, monkeypatch):
    _quiet_venv(monkeypatch)
    paths, git = _paths(tmp_path), FakeGit()
    assert jc.update(paths, git, lock_path=tmp_path / "lock") == 0
    assert any("checkout" in c and "origin/main" in c for c in git.calls)


def test_update_refuses_a_dirty_checkout(tmp_path, monkeypatch):
    _quiet_venv(monkeypatch)
    paths, git = _paths(tmp_path), FakeGit(dirty=True)
    assert jc.update(paths, git, lock_path=tmp_path / "lock") == 1
    assert not any("checkout" in c for c in git.calls)


def test_failed_fetch_stops_the_run_and_alerts(tmp_path, monkeypatch):
    _quiet_venv(monkeypatch)
    paths, git = _paths(tmp_path), FakeGit(fetch_rc=128)
    told: list[tuple[str, str]] = []
    rc = jc.update(
        paths,
        git,
        lock_path=tmp_path / "lock",
        job="gemini-free-daily.service",
        notify=lambda job, problem: told.append((job, problem)),
    )
    assert rc == 1
    assert told and told[0][0] == "gemini-free-daily.service" and "fetch" in told[0][1]
    assert not any("checkout" in c for c in git.calls)


def test_alert_goes_out_once_a_day_per_job_and_problem(tmp_path, monkeypatch):
    from datetime import date

    from core_lib.notify import ntfy

    sent: list[str] = []
    monkeypatch.setattr(jc, "JOB_WATCH_ENV", tmp_path / "none.env")
    monkeypatch.setenv("NTFY_TOPIC", "test-topic")
    monkeypatch.setattr(
        ntfy, "needs_you", lambda title, body, **kw: sent.append(body) or True
    )
    stamp = tmp_path / "sent.json"
    day = date(2026, 12, 20)
    assert jc.alert("a.service", "fetch failed", stamp, day) is True
    assert jc.alert("a.service", "fetch failed", stamp, day) is False
    assert jc.alert("b.service", "fetch failed", stamp, day) is True
    assert jc.alert("a.service", "fetch failed", stamp, date(2026, 12, 21)) is True
    assert len(sent) == 3 and "You need to:" in sent[0]


def test_env_file_reads_the_job_watch_topic(tmp_path):
    f = tmp_path / "job-watch.env"
    f.write_text('# alerts\nexport JOB_WATCH_NTFY_TOPIC="abc"\nOTHER=1\n')
    assert jc.env_file(f) == {"JOB_WATCH_NTFY_TOPIC": "abc", "OTHER": "1"}
    assert jc.env_file(tmp_path / "missing.env") == {}


def test_failed_checkout_stops_the_run(tmp_path, monkeypatch):
    _quiet_venv(monkeypatch)
    paths, git = _paths(tmp_path), FakeGit(checkout_rc=1)
    assert jc.update(paths, git, lock_path=tmp_path / "lock") == 1


def test_update_waits_for_no_one_while_a_job_runs(tmp_path, monkeypatch):
    _quiet_venv(monkeypatch)
    paths, git = _paths(tmp_path), FakeGit()
    lock = tmp_path / "lock"
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_SH)  # a running job
        assert jc.update(paths, git, lock_path=lock) == 0
    assert not any("checkout" in c or "fetch" in c for c in git.calls)


def test_status_line_says_where_and_how_far_behind(tmp_path):
    paths = _paths(tmp_path)

    def git(cmd):
        if "rev-list" in cmd:
            return 0, "3"
        return FakeGit()(cmd)

    line = jc.status_line(paths, git)
    assert (
        str(paths.jobs) in line and "abc1234" in line and "3 behind origin/main" in line
    )


def test_tracked_cache_files_that_lost_their_skip_mark_get_it_back(tmp_path):
    """Seen live: git saw data/cache files through the link, dropped the mark and called them deleted."""
    paths = _paths(tmp_path)
    calls: list[list[str]] = []

    def git(cmd):
        calls.append(list(cmd))
        if "ls-files" in cmd:
            return 0, "S data/cache/a.csv\nH data/cache/b.json"
        return 0, ""

    jc.keep_cache_out(paths, git)
    assert any("sparse.expectFilesOutsideOfPatterns" in c for c in calls)
    assert calls[-1][-3:] == ["--skip-worktree", "--", "data/cache/b.json"]
