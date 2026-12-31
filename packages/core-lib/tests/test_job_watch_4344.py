"""Alerts for long jobs (#4344): what is reported, once, and what never leaves the machine."""

from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest
from core_lib import job_watch as w

HOUR = 3600.0
NOW = 1_800_000_000.0


def job(log="/x/a.log", *, ran=5 * HOUR, quiet=60.0, cpu=100.0, now=NOW):
    return w.Job(str(log), started=now - ran, cpu=cpu, quiet_since=now - quiet)


class Phone:
    def __init__(self, error=None, on=True):
        self.sent, self.error, self.on = [], error, on

    def __call__(self, title, text, urgent):
        if self.error:
            raise self.error
        if self.on:
            self.sent.append((title, text, urgent))
        return self.on


def run(root, phone, jobs=(), now=NOW, disks=None, old_units=(), failed_units=()):
    return w.check(
        root,
        send=phone,
        jobs={j.log: j for j in jobs},
        free_gb=disks or {},
        old_units=old_units,
        failed_units=failed_units,
        now=now,
    )


def test_a_failed_systemd_unit_is_reported_once_and_again_when_it_recovers(tmp_path):
    """youtube-new-videos.service crashed without a data/cache log; nothing alerted (#5894)."""
    phone, unit = Phone(), "youtube-new-videos.service"
    for failed in ([], [unit], [unit], None, []):
        run(tmp_path, phone, failed_units=failed)
    assert [(t, u) for _, t, u in phone.sent] == [
        (f"Failed service: {unit} is in failed state. Check: journalctl --user -u {unit} -n 40", True),
        (f"Recovered: {unit} is no longer failed", False),
    ]


def test_failed_systemd_units_filters_to_watched_units_and_handles_errors():
    output = (
        "youtube-new-videos.service loaded failed failed YouTube crawl\n"
        "unrelated-desktop.service loaded failed failed Something else\n"
        "discover-watch.service loaded failed failed Discover watcher\n"
    )
    watched = {"youtube-new-videos.service", "discover-watch.service"}
    assert w.failed_systemd_units(watched, systemctl=lambda args: (0, output)) == [
        "discover-watch.service",
        "youtube-new-videos.service",
    ]
    assert w.failed_systemd_units(watched, systemctl=lambda args: (1, "boom")) is None

    def broken(args):
        raise OSError("systemctl missing")

    assert w.failed_systemd_units(watched, systemctl=broken) is None


def test_a_job_on_an_old_version_is_reported_once_and_again_when_it_is_updated(tmp_path):
    """The 22-hour caption run merged and was never installed; nothing said so for two days."""
    phone, unit = Phone(), "youtube-new-videos.service"
    fix = f"python -m core_lib.systemd_units install {unit}"
    for units in ([], [unit], [unit], []):
        run(tmp_path, phone, old_units=units)
    assert [(t, u) for _, t, u in phone.sent] == [
        (f"Old version: {unit} doesn't match the merged one. To update it: {fix}", True),
        (f"Up to date: {unit}", False),
    ]


def test_a_state_saved_before_old_versions_were_tracked_still_loads(tmp_path):
    path = tmp_path / "state.json"
    path.write_text('{"jobs": {}, "low_disks": ["/"]}')
    assert w.load_state(path) == w.State({}, ["/"], [])


def test_only_an_installed_unit_that_differs_counts_as_old(tmp_path):
    from core_lib.systemd_units import outdated_units

    source, installed = tmp_path / "packages" / "x" / "systemd", tmp_path / "installed"
    source.mkdir(parents=True)
    installed.mkdir()
    for name, merged, here in (("a", "new", "old"), ("b", "same", "same"), ("c", "never installed", None)):
        (source / f"{name}.service").write_text(merged)
        if here:
            (installed / f"{name}.service").write_text(here)
    assert outdated_units(tmp_path, installed) == ["a.service"]


def test_a_stalled_job_is_reported_once_and_again_when_it_moves(tmp_path):
    phone = Phone()
    log = tmp_path / "batch_jobs" / "launch_discover_20261216_090350.log"
    run(tmp_path, phone, [job(log, quiet=50 * 60)])
    run(tmp_path, phone, [job(log, quiet=65 * 60, now=NOW + 900)], NOW + 900)
    run(tmp_path, phone, [job(log, quiet=80 * 60, now=NOW + 1800)], NOW + 1800)
    run(tmp_path, phone, [job(log, quiet=5, now=NOW + 2700)], NOW + 2700)
    assert [t for _, t, _ in phone.sent] == [
        "Stalled: discover has done nothing for 1 hour 5 minutes",
        "Moving again: discover",
    ]
    assert [u for *_, u in phone.sent] == [True, False]


def test_a_quiet_job_that_is_still_computing_or_is_short_is_not_stalled(tmp_path):
    phone = Phone()
    run(tmp_path, phone, [job("/x/busy.log", quiet=2 * HOUR), job("/x/short.log", ran=1800, quiet=1800)])
    run(tmp_path, phone, [job("/x/busy.log", quiet=2 * HOUR, cpu=900), job("/x/short.log", ran=1800, quiet=1800)])
    assert phone.sent == []


@pytest.mark.parametrize(
    ("code", "text", "urgent"),
    [
        ("0", "Finished: discover, after 5 hours", False),
        ("130", "Stopped by hand: discover, after 5 hours", False),
        ("143\nstopped from this page\n", "Stopped by hand: discover, after 5 hours", False),
        ("137", "Failed: discover ended with error 137, after 5 hours", True),
        ("vanished\nprocess ended", "Crashed: discover stopped without an exit code, after 5 hours", True),
        (None, "Crashed: discover stopped without an exit code, after 5 hours", True),
    ],
)
def test_how_a_launched_job_ended(tmp_path, code, text, urgent):
    phone, log = Phone(), tmp_path / "launch_discover_20261216_090350.log"
    log.write_text("2026-12-17 10:40:37.849 | ERROR | a.b:run:12 - boom for resident@example.org\n")
    if code:
        log.with_suffix(".exit").write_text(code)
    run(tmp_path, phone, [job(log)])
    run(tmp_path, phone, now=NOW + 900)
    run(tmp_path, phone, now=NOW + 1800)
    assert [(t, u) for _, t, u in phone.sent] == [(text, urgent)]


def test_a_job_that_passed_an_hour_between_two_checks_is_reported(tmp_path):
    phone, log = Phone(), tmp_path / "launch_catalog_20261216_090350.log"
    log.write_text("boom\n")
    started_50_minutes_ago = job(log, ran=50 * 60)
    os.utime(log, (NOW + 1200, NOW + 1200))  # its last line came 70 minutes in
    run(tmp_path, phone, [started_50_minutes_ago])
    run(tmp_path, phone, now=NOW + 1500)
    assert [t for _, t, _ in phone.sent] == ["Crashed: catalog stopped without an exit code, after 1 hour 10 minutes"]


def test_a_hung_job_that_wakes_now_and_then_is_reported_once(tmp_path):
    phone = Phone()
    for i, cpu in enumerate((100, 100, 190, 190, 280)):
        now = NOW + i * 900
        run(tmp_path, phone, [job("/x/a.log", quiet=2 * HOUR + i * 900, cpu=cpu, now=now)], now)
    assert [t for _, t, _ in phone.sent] == ["Stalled: a has done nothing for 2 hours 15 minutes"]


def test_a_job_that_keeps_no_exit_code_is_not_called_a_crash(tmp_path):
    phone = Phone()
    run(tmp_path, phone, [job("/x/rescore.log"), job("/x/quick.log", ran=600)])
    run(tmp_path, phone, now=NOW + 900)
    assert [(t, u) for _, t, u in phone.sent] == [
        ("Ended: rescore, after 5 hours. It didn't record whether it worked", False)
    ]


def test_low_disk_is_reported_once_until_there_is_room_again(tmp_path):
    phone = Phone()
    for free in (40, 8, 7, 11, 16, 12):
        run(tmp_path, phone, disks={"/mnt/c": free})
    assert [t for _, t, _ in phone.sent] == ["Disk low: C: has 8 GB free", "Disk fine again: C: has 16 GB free"]


def test_several_changes_make_one_alert_with_the_worst_first(tmp_path):
    phone, log = Phone(), tmp_path / "launch_catalog_20261216_090350.log"
    log.write_text("ok\n")
    log.with_suffix(".exit").write_text("0")
    run(tmp_path, phone, [job(log)])
    run(tmp_path, phone, now=NOW + 900, disks={"/mnt/c": 3})
    assert phone.sent == [
        ("Job needs a look", "Disk low: C: has 3 GB free\nFinished: catalog, after 5 hours", True)
    ]


def test_an_alert_that_could_not_be_sent_is_tried_again(tmp_path):
    run(tmp_path, Phone(), disks={"/mnt/c": 40})
    with pytest.raises(OSError):
        run(tmp_path, Phone(error=OSError("down")), disks={"/mnt/c": 5})
    phone = Phone()
    run(tmp_path, phone, disks={"/mnt/c": 5})
    assert len(phone.sent) == 1


def test_nothing_from_a_log_is_sent_and_secrets_are_masked_locally(tmp_path):
    log = tmp_path / "launch_load_20261216_090350.log"
    log.write_text("failed postgresql://me:hunter2@db/x for a.person@example.org ?key=abcdef\n\n")
    line = w.last_line(str(log))
    assert line.startswith("failed postgresql://***@db/x")
    assert not any(s in line for s in ("hunter2", "a.person", "abcdef"))
    phone = Phone()
    run(tmp_path, phone, [job(log)])
    run(tmp_path, phone, now=NOW + 900)
    assert "failed" not in phone.sent[0][1]


def test_without_a_topic_nothing_is_sent(monkeypatch):
    monkeypatch.setattr(w.urllib.request, "urlopen", lambda *a, **k: pytest.fail("sent"))
    assert w.send_ntfy("t", "x", True, env={}) is False


def test_the_topic_travels_in_the_body_not_the_address(monkeypatch):
    class Reply:
        __enter__ = lambda self: self
        __exit__ = lambda self, *a: None

    seen = []
    monkeypatch.setattr(w.urllib.request, "urlopen", lambda req, timeout: seen.append(req) or Reply())
    assert w.send_ntfy("t", "x", True, env={"JOB_WATCH_NTFY_TOPIC": "secret-topic"}) is True
    assert "secret-topic" not in seen[0].full_url
    assert b"secret-topic" in seen[0].data


def test_a_damaged_state_file_starts_over(tmp_path):
    (tmp_path / "job_watch").mkdir()
    (tmp_path / "job_watch" / "state.json").write_text("{not json")
    assert w.load_state(tmp_path / "job_watch" / "state.json") == w.State()


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="reads /proc")
def test_it_finds_a_real_process_by_the_log_it_writes(tmp_path):
    # Busy CI runners can list /proc before the child has its log fd open (#4411).
    # Wait briefly for the job to appear rather than asserting on the first scan.
    log, read = tmp_path / "sub" / "load.log", tmp_path / "read.log"
    log.parent.mkdir()
    read.write_text("x")
    deadline = time.monotonic() + 5.0
    with open(log, "w") as out, open(read) as reader:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], stdout=out, stdin=reader)
        out.close()
        try:
            found: dict = {}
            while time.monotonic() < deadline:
                found = w.running_jobs(tmp_path)
                if str(log.resolve()) in found:
                    break
                time.sleep(0.05)
        finally:
            child.kill()
            child.wait()
    assert set(found) == {str(log.resolve())}
    assert abs(found[str(log.resolve())].started - time.time()) < 30
    assert w.running_jobs(tmp_path) == {}


def _fake_proc(tmp_path, fds):
    """A /proc with one process, pid 4242, whose descriptors are ``fds`` (name -> symlink target, or None for an entry
    that can't be read as a link, as when a descriptor closes between the listing and the read)."""
    proc = tmp_path / "proc"
    (proc / "4242" / "fd").mkdir(parents=True)
    (proc / "stat").write_text("cpu 1 2 3\nbtime 1700000000\n")
    # Field 2 is the name; after the last ")" come fields 3 on, so utime..cstime and start sit at [11:15] and [19].
    fields = ["S"] + ["0"] * 10 + ["100", "0", "0", "0"] + ["0"] * 4 + ["500", "0"]  # fields 3 to 23
    (proc / "4242" / "stat").write_text("4242 (python job) " + " ".join(fields) + "\n")
    for name, target in fds.items():
        if target is None:
            (proc / "4242" / "fd" / name).write_text("")  # not a link: readlink fails with OSError
        else:
            os.symlink(target, proc / "4242" / "fd" / name)
    return proc


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="symlink modes")
def test_a_descriptor_that_closes_mid_scan_does_not_hide_the_process(tmp_path):
    # #4423: one unreadable descriptor used to skip the whole process, so a job starting up could go unseen.
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    log = jobs / "load.log"
    log.write_text("started\n")
    proc = _fake_proc(tmp_path, {"0": None, "1": str(log)})
    found = w.running_jobs(jobs, proc=proc)
    assert set(found) == {str(log)}
