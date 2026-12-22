"""``jobs_checkout run`` (#5077): a job starts on the current main even while another holds the checkout. Real git."""

from __future__ import annotations

import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from core_lib import jobs_checkout as jc

ROOT = Path(__file__).resolve().parents[3]


def git(where: Path, *args: str) -> str:
    who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    return subprocess.run(
        ["git", "-C", str(where), *who, *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An origin, a main checkout of it and a first jobs checkout, with this interpreter as the jobs venv."""
    origin, main = tmp_path / "origin", tmp_path / "main"
    subprocess.run(["git", "init", "-q", "-b", "main", str(origin)], check=True)
    publish(origin, "one")
    subprocess.run(["git", "clone", "-q", str(origin), str(main)], check=True)

    def fake_venv(paths):
        python = paths.jobs_venv / "bin" / "python"
        python.parent.mkdir(parents=True, exist_ok=True)
        if not python.exists():
            python.symlink_to(sys.executable)

    monkeypatch.setattr(jc, "ensure_venv", fake_venv)
    monkeypatch.setattr(jc, "LOCK_PATH", tmp_path / "lock" / "jobs.lock")
    paths = jc.Paths(main=main, jobs=tmp_path / "jobs")
    assert jc.setup(paths) == 0
    return origin, paths, tmp_path / "lock" / "jobs.lock"


def publish(origin: Path, text: str) -> None:
    (origin / "code.txt").write_text(text)
    git(origin, "add", "code.txt")
    git(origin, "commit", "-qm", text)


def code(got: jc.Claim) -> str:
    return (got.paths.jobs / "code.txt").read_text()


def test_a_job_that_starts_while_another_runs_gets_the_current_main(repo):
    origin, paths, lock = repo
    first = jc.claim(paths, lock_path=lock)
    publish(origin, "two")
    second = jc.claim(paths, lock_path=lock)
    assert (first.paths.jobs, code(first)) == (paths.jobs, "one")
    assert (second.paths.jobs.name, code(second)) == ("jobs-2", "two")
    # a third on the same commit shares the second checkout rather than making another
    third = jc.claim(paths, lock_path=lock)
    assert third.paths == second.paths
    assert not (paths.jobs.parent / "jobs-3").exists()


def test_the_first_checkout_moves_again_once_its_job_ends(repo):
    origin, paths, lock = repo
    first = jc.claim(paths, lock_path=lock)
    publish(origin, "two")
    first.lock.close()
    again = jc.claim(paths, lock_path=lock)
    assert (again.paths.jobs, code(again)) == (paths.jobs, "two")


def test_all_held_on_older_code_runs_the_least_old_one_and_warns(repo):
    origin, paths, lock = repo
    said: list[str] = []
    sink = jc.logger.add(lambda m: said.append(str(m)), level="WARNING")
    held = []
    for text in ("two", "three", "four"):
        held.append(jc.claim(paths, lock_path=lock))
        publish(origin, text)
    late = jc.claim(paths, lock_path=lock)
    jc.logger.remove(sink)
    assert late.paths == held[-1].paths and code(late) == "three"
    assert any("1 commits behind origin/main" in line for line in said)


def test_an_edited_checkout_is_left_alone_and_the_next_one_used(repo):
    _, paths, lock = repo
    (paths.jobs / "code.txt").write_text("edited by hand")
    got = jc.claim(paths, lock_path=lock)
    assert got.paths.jobs.name == "jobs-2" and code(got) == "one"
    assert (paths.jobs / "code.txt").read_text() == "edited by hand"


@pytest.mark.parametrize("cut_at", ["sparse-checkout", "checkout", "venv"])
def test_a_checkout_cut_off_half_way_is_finished_by_the_next_job(
    repo, cut_at, monkeypatch
):
    origin, paths, lock = repo
    first = jc.claim(paths, lock_path=lock)
    publish(origin, "two")
    second = jc.checkout_paths(paths, 2)

    def cut(cmd):
        return (1, "") if cut_at in cmd else jc.run(cmd)

    def no_space(_):
        raise OSError("No space left on device")

    if cut_at == "venv":
        with monkeypatch.context() as m, pytest.raises(OSError, match="No space"):
            m.setattr(jc, "ensure_venv", no_space)
            jc.setup(second)
    else:
        assert jc.setup(second, cut) == 1
        (second.jobs / "code.txt").write_text("half written")
    got = jc.claim(paths, lock_path=lock)
    assert (got.paths, code(got)) == (second, "two")
    assert git(second.jobs, "sparse-checkout", "list").splitlines() == list(jc.SPARSE)
    first.lock.close()


def test_a_failed_fetch_stops_the_job_unless_told_to_run_on_old_code(repo, monkeypatch):
    origin, paths, lock = repo
    monkeypatch.chdir(paths.main)
    origin.rename(origin.with_name("gone"))
    told, ran = [], []
    kw = {
        "lock_path": lock,
        "job": "a.service",
        "notify": lambda job, problem: told.append(problem),
        "execve": lambda exe, argv, env: ran.append((exe, argv, os.getcwd())),
    }
    assert jc.run_job(paths, ["-m", "x"], **kw) == 1
    assert "fetch" in told[0] and not ran
    assert jc.run_job(paths, ["-m", "x"], even_if_stale=True, **kw) == 0
    python = str(paths.jobs / ".venv" / "bin" / "python")
    assert ran == [(python, [python, "-m", "x"], str(paths.jobs))]
    assert len(told) == 1


def test_a_full_disk_alerts_instead_of_crashing(repo, monkeypatch):
    _, paths, lock = repo

    def no_space(_):
        raise OSError("No space left on device")

    monkeypatch.setattr(jc, "ensure_venv", no_space)
    told: list[str] = []
    rc = jc.run_job(
        paths,
        ["-m", "x"],
        lock_path=lock,
        job="a.service",
        notify=lambda job, problem: told.append(problem),
    )
    assert rc == 1 and "No space left" in told[0]


def test_the_lock_lasts_as_long_as_the_job_itself(repo, tmp_path):
    """The launcher becomes the job (execve), so the job's own process holds the lock and gives the exit code."""
    _, paths, lock = repo
    script = (
        "import sys; from pathlib import Path; from core_lib import jobs_checkout as jc; "
        "jc.ensure_venv = lambda p: None; "
        f"jc.run_job(jc.Paths(Path({str(paths.main)!r}), Path({str(paths.jobs)!r})), sys.argv[1:], "
        f"lock_path=Path({str(lock)!r}))"
    )
    body = "import sys,time; print(open('code.txt').read(), flush=True); sys.stdin.read(); sys.exit(7)"
    proc = subprocess.Popen(
        [sys.executable, "-c", script, "-c", body],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "packages/core-lib/src")},
    )
    assert proc.stdout.readline().strip() == "one"
    with open(lock, "a") as fh:
        with pytest.raises(BlockingIOError):
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        proc.stdin.close()
        assert proc.wait(timeout=20) == 7
        time.sleep(0.05)
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_status_lists_the_extra_checkouts_that_exist(repo):
    origin, paths, lock = repo
    assert len(jc.status_lines(paths)) == 1
    first = jc.claim(paths, lock_path=lock)
    publish(origin, "two")
    jc.claim(paths, lock_path=lock)
    lines = jc.status_lines(paths)
    assert len(lines) == 2 and "1 behind origin/main" in lines[0]
    assert "jobs-2" in lines[1] and "behind" not in lines[1]
    first.lock.close()


def test_run_needs_the_jobs_arguments_and_nothing_else_takes_them():
    for argv in (["run"], ["update", "--", "-m", "x"]):
        with pytest.raises(SystemExit):
            jc.main(argv)


def test_every_scheduled_job_starts_through_run():
    """A unit that takes the old shared lock would keep the others on old code again."""
    seen = 0
    for unit in ROOT.glob("packages/*/systemd/*.service"):
        for line in unit.read_text().splitlines():
            if line.startswith("Exec") and "open-navigator-jobs" in line:
                seen += 1
                assert " -m core_lib.jobs_checkout run --job %n " in line, unit.name
                assert " -- -m " in line and "flock" not in line, unit.name
    assert seen >= 9
