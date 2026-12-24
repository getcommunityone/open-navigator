"""Frozen calls, refusals, outages and reboots no longer cost a day of free quota (#5214). Fakes only."""

from __future__ import annotations

import json
import time
from datetime import datetime

import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import free_daily as fd
from llm.gemini import free_daily_watch as fw
from llm.gemini import keys as K

KEY = [K.KeyRef("GEMINI_API_KEY_1", "free")]
NOON = datetime(2026, 12, 23, 12, tzinfo=K.PACIFIC).timestamp()


def _ended(code):
    return {"status": "failed", "errors": [{"code": code}]}


def test_a_frozen_process_is_ended_long_before_its_time_limit():
    t0 = time.monotonic()
    got = fd.run_with_time_limit(time.sleep, (60,), 50, progress=lambda: 1, idle_seconds=1.5)
    assert got == ("idle", None) and time.monotonic() - t0 < 30


def test_a_process_that_keeps_saving_is_not_ended():
    got = fd.run_with_time_limit(time.sleep, (3,), 50, progress=time.monotonic, idle_seconds=0.5)
    assert got == ("ok", None)


def test_an_idle_meeting_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("OPEN_NAVIGATOR_ROOT", str(tmp_path))
    monkeypatch.setattr(fd, "run_with_time_limit", lambda *a, **kw: ("idle", None))
    assert fd.transcribe_one(KEY[0], {"video_id": "v", "minutes": 565}) == fd.UNAVAILABLE


@pytest.mark.parametrize(
    ("code", "outcome"),
    [
        ("recitation", fd.BLOCKED),
        ("PERMISSION_DENIED", fd.BLOCKED),
        ("UNAVAILABLE", fd.UNAVAILABLE),
        ("RESOURCE_EXHAUSTED", fd.UNAVAILABLE),
    ],
)
def test_only_a_refusal_of_the_video_is_blocked(monkeypatch, code, outcome):
    def refuse(ns):
        raise ae.InteractionEnded(_ended(code), 10)

    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")
    monkeypatch.setattr(ae, "run_transcribe", refuse)
    assert fd._transcribe_in_process("GEMINI_API_KEY_1", "free", {"video_id": "v", "minutes": 9}) == outcome


def test_refusals_do_not_pause_until_ten_in_a_row():
    slept = []
    meetings = [{"video_id": f"v{i}"} for i in range(3)]
    rep = fd.run_keys(KEY, meetings, lambda r, m: fd.BLOCKED, sleep=slept.append)
    assert slept == [] and rep["gave_up"] == ["v0", "v1", "v2"]
    fd.run_keys(KEY, [{"video_id": f"v{i}"} for i in range(5)], lambda r, m: fd.BLOCKED, sleep=slept.append)
    assert slept == [fd.PAUSE_SECONDS]  # 15 tries, one pause after the tenth


def test_three_refusals_of_one_part_leave_the_meeting_out(tmp_path):
    def save(vid, stamp, part, body, kind="ended"):
        (tmp_path / vid).mkdir(exist_ok=True)
        (tmp_path / vid / f"transcribe-{stamp}-ab12-{part}-{kind}.json").write_text(json.dumps(body))

    for i in range(3):
        save("out", f"2026122{i}T000000Z", "00000", _ended("PERMISSION_DENIED"))
        save("server", f"2026122{i}T000000Z", "00000", _ended("UNAVAILABLE"))
        save("parts", f"2026122{i}T000000Z", f"0{i}800", _ended("recitation"))
        save("read", f"2026122{i}T000000Z", "00000", _ended("recitation"))
        save("cut", f"2026122{i}T000000Z", "00000", {"status": "incomplete"})
    save("read", "20261224T000000Z", "00000", {"status": "completed"}, "raw")
    rows = [{"video_id": v} for v in ("out", "server", "parts", "read", "cut", "new")]
    assert [m["video_id"] for m in fd.drop_refused(rows, tmp_path)] == ["server", "parts", "read", "cut", "new"]


def test_two_runs_never_share_the_keys(monkeypatch, tmp_path):
    monkeypatch.setenv("OPEN_NAVIGATOR_ROOT", str(tmp_path))
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")
    monkeypatch.setattr(fd, "select_free_keys", lambda: KEY)
    monkeypatch.setattr(K, "set_aside", lambda now=None: {})
    read = []

    def run():
        return fd.main([], meeting_source=lambda: [{"video_id": "v"}], run_one=lambda r, m: read.append(1) or fd.OK)

    with fd.take_run_lock(tmp_path / "data/cache/gemini_free_daily/run.lock"):
        assert run() == 0 and read == []
    assert run() == 0 and read == [1]


def test_the_run_waits_for_the_connection():
    answers, slept = iter([False, False, True]), []
    fd.wait_online(lambda: next(answers), sleep=slept.append)
    assert slept == [fd.OFFLINE_WAIT_SECONDS] * 2
    seen = []
    fd.run_keys(KEY, [{"video_id": "a"}, {"video_id": "b"}], lambda r, m: fd.OK, before_each=lambda: seen.append(1))
    assert len(seen) == 2


def _seen(**kw):
    return fw.Seen(**{"timer_on": True, "running": False, "free_keys": 1, "waiting": 5, "last_transcript": 0.0, **kw})


@pytest.mark.parametrize(
    ("change", "start"),
    [({}, True), ({"running": True}, False), ({"free_keys": 0}, False), ({"waiting": 0}, False), ({"timer_on": False}, False)],
)
def test_starts_only_when_there_is_quota_and_work_and_the_timer_is_on(change, start):
    assert fw.decide(fw.Watch(), _seen(**change), NOON)[1] is start


def test_one_alert_after_three_quiet_hours_and_one_when_it_works_again():
    w, alerts, now = fw.Watch(), [], NOON
    for _ in range(12):  # six hours of checks, running but finishing nothing
        w, _start, a = fw.decide(w, _seen(running=True), now)
        alerts.append(a)
        now += 1800
    assert [a for a in alerts if a] == ["quiet"] and alerts.index("quiet") == 6
    w, _start, a = fw.decide(w, _seen(running=True, last_transcript=now - 60), now)
    assert a == "again" and w.alerted == 0


def test_no_alert_for_time_the_machine_was_off_or_quota_was_gone():
    before = fw.Watch(checked=NOON - 9 * 3600, waiting_since=NOON - 20 * 3600)
    assert fw.decide(before, _seen(), NOON)[2] is None
    before = fw.Watch(checked=NOON - 1800)  # the last check found no quota
    assert fw.decide(before, _seen(last_transcript=NOON - 9 * 3600), NOON)[2] is None


def test_check_starts_sends_and_retries_a_failed_alert(tmp_path):
    path, started, sent = tmp_path / "watch.json", [], []
    fw.save_watch(path, fw.Watch(checked=NOON - 1800, waiting_since=NOON - 4 * 3600))

    def down(*a):
        raise OSError("no network")

    fw.check(path, _seen(), NOON, dry_run=True, start=lambda: started.append(1), send=down)
    assert not started
    fw.check(path, _seen(), NOON, start=lambda: started.append(1), send=down)
    assert started == [1] and fw.load_watch(path).alerted == 0
    fw.check(path, _seen(running=True), NOON + 1800, send=lambda *a: sent.append(a) or True)
    assert len(sent) == 1 and fw.load_watch(path).alerted == NOON + 1800


def test_leaves_the_half_hour_before_the_daily_start_alone(tmp_path):
    started = []
    at = datetime(2026, 12, 24, 0, 10, tzinfo=K.PACIFIC).timestamp()
    fw.check(tmp_path / "w.json", _seen(), at, start=lambda: started.append(1))
    assert not started
    fw.check(tmp_path / "w.json", _seen(), at + 1800, start=lambda: started.append(1))
    assert started == [1]
