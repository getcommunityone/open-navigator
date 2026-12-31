"""A jobs checkout whose update a restart cut off is put right; an edited one is left alone and the owner told (#5668).

Real git, in temporary folders.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pytest
from core_lib import jobs_checkout as jc

HOUR = 3600


def git(where: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run(
        ["git", "-C", str(where), *who, *args], check=True, capture_output=True, text=True
    ).stdout.strip()  # fmt: skip


def publish(origin: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (origin / name).parent.mkdir(parents=True, exist_ok=True)
        (origin / name).write_text(text)
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "more")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    origin, main = tmp_path / "origin", tmp_path / "main"
    subprocess.run(["git", "init", "-q", "-b", "main", str(origin)], check=True)
    publish(origin, {"code.txt": "one", "other.txt": "one", "data/cache/kept.json": "{}", ".gitignore": ".venv/\n.env\n"})
    subprocess.run(["git", "clone", "-q", str(origin), str(main)], check=True)
    (main / ".env").write_text("A=1")

    def fake_venv(paths):
        python = paths.jobs_venv / "bin" / "python"
        python.parent.mkdir(parents=True, exist_ok=True)
        if not python.exists():
            python.symlink_to(sys.executable)

    monkeypatch.setattr(jc, "ensure_venv", fake_venv)
    monkeypatch.setattr(jc, "LOCK_PATH", tmp_path / "lock" / "jobs.lock")
    paths = jc.Paths(main=main, jobs=tmp_path / "jobs")
    assert jc.setup(paths) == 0
    # The machine started an hour ago.
    monkeypatch.setattr(jc, "started_at", lambda: time.time() - HOUR)
    return origin, paths, tmp_path / "lock" / "jobs.lock"


def cut_off(origin: Path, paths: jc.Paths, hours_ago: float = 2) -> Path:
    """Main moved on, and the update wrote some of the files, one of them cut short, before it was stopped."""
    publish(origin, {"code.txt": "two", "other.txt": "two", "new.txt": "a whole file"})
    (paths.jobs / "code.txt").write_text("two")
    (paths.jobs / "new.txt").write_text("a who")
    lock = jc.index_lock(paths, jc.run)
    lock.write_text("half an index")
    then = time.time() - hours_ago * HOUR
    os.utime(lock, (then, then))
    return lock


def test_a_cut_off_update_is_kept_in_a_stash_and_the_checkout_moves_on(repo):
    origin, paths, lock_path = repo
    lock = cut_off(origin, paths)
    got = jc.claim(paths, lock_path=lock_path)
    assert got.paths.jobs == paths.jobs  # the first checkout, not a spare one
    assert [(paths.jobs / f).read_text() for f in ("code.txt", "other.txt", "new.txt")] == ["two", "two", "a whole file"]
    assert jc.is_clean(paths, jc.run) and jc.behind(paths) == 0
    # Nothing is deleted: the files are in a stash that says what it is, and git's half-written index is beside the lock.
    assert "cut off" in git(paths.jobs, "stash", "list")
    assert git(paths.jobs, "show", "stash@{0}^3:new.txt") == "a who"
    assert not lock.exists()
    assert [p.read_text() for p in lock.parent.glob("index.lock.cut-off-*")] == ["half an index"]
    # The links to the main checkout are not part of it: .env never goes into a stash.
    assert ".env" not in git(paths.jobs, "show", "--name-only", "--format=", "stash@{0}^3")
    assert (paths.jobs / ".env").read_text() == "A=1" and (paths.jobs / "data/cache/kept.json").exists()


def test_a_lock_left_before_any_file_changed_is_cleared_too(repo):
    origin, paths, lock_path = repo
    lock = jc.index_lock(paths, jc.run)
    lock.write_text("")
    os.utime(lock, (0, 0))
    publish(origin, {"code.txt": "two"})
    assert jc.claim(paths, lock_path=lock_path).paths.jobs == paths.jobs
    assert (paths.jobs / "code.txt").read_text() == "two" and git(paths.jobs, "stash", "list") == ""


@pytest.mark.parametrize("why", ["newer than the start", "held by a process"])
def test_a_lock_that_may_be_in_use_is_left_alone(repo, why):
    origin, paths, lock_path = repo
    lock = cut_off(origin, paths, hours_ago=0.5 if why == "newer than the start" else 2)
    holder = open(lock) if why == "held by a process" else None  # noqa: SIM115
    try:
        got = jc.claim(paths, lock_path=lock_path, tell=lambda _: None)
    finally:
        if holder:
            holder.close()
    assert got.paths.jobs.name == "jobs-2"
    assert lock.exists() and (paths.jobs / "new.txt").read_text() == "a who"
    assert git(paths.jobs, "stash", "list") == ""


def test_edits_with_no_lock_are_left_alone_and_the_owner_is_told(repo):
    _, paths, lock_path = repo
    (paths.jobs / "code.txt").write_text("edited by hand")
    told: list[str] = []
    ran: list[str] = []
    code = jc.run_job(
        paths, ["-m", "x"], lock_path=lock_path, job="topic-nightly", tell=told.append,
        execve=lambda python, *_: ran.append(python),
    )  # fmt: skip
    assert code == 0 and "jobs-2" in ran[0]  # the job still runs, from the next checkout
    assert told == [f"the jobs checkout {paths.jobs} has changes"]
    assert (paths.jobs / "code.txt").read_text() == "edited by hand" and git(paths.jobs, "stash", "list") == ""


def test_the_owner_is_told_once_a_day_whichever_job_finds_it(tmp_path, monkeypatch):
    from core_lib.notify import ntfy

    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(ntfy, "ntfy_topic", lambda env: "t")
    monkeypatch.setattr(ntfy, "needs_you", lambda title, body, **_: sent.append((title, body)) or True)
    book, problem = tmp_path / "sent.json", "the jobs checkout /x/jobs has changes"
    assert jc.alert_edited(problem, book, date(2026, 12, 30))
    assert not jc.alert_edited(problem, book, date(2026, 12, 30))
    assert jc.alert_edited(problem, book, date(2026, 12, 31))
    title, body = sent[0]
    assert len(sent) == 2 and "didn't run" not in title + body and problem in body and "You need to:" in body


def test_the_machines_start_is_in_the_past():
    assert 0 < jc.started_at() < time.time()
