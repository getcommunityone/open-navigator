"""Free-key daily planner (#3973): fakes only, no network."""

from __future__ import annotations

import pytest
from llm.gemini import free_daily as fd
from llm.gemini import keys as K


@pytest.fixture(autouse=True)
def _empty_audio_cache(tmp_path, monkeypatch):
    """main() leaves out meetings with a transcript; read an empty cache, never the real data/cache."""
    monkeypatch.setenv("OPEN_NAVIGATOR_ROOT", str(tmp_path))


def test_select_free_keys_excludes_paid_untagged_and_set_aside():
    refs = [
        K.KeyRef("GEMINI_API_KEY_1", "free"),
        K.KeyRef("GEMINI_API_KEY_2", "paid"),
        K.KeyRef("GEMINI_API_KEY_3", "free"),
    ]
    assert [r.name for r in fd.select_free_keys(refs, aside=["GEMINI_API_KEY_3"])] == [
        "GEMINI_API_KEY_1"
    ]


def test_untagged_env_key_is_not_selected(monkeypatch):
    for n in list(__import__("os").environ):
        if n.startswith("GEMINI_"):
            monkeypatch.delenv(n)
    monkeypatch.setenv("GEMINI_API_KEY_1", "x")
    monkeypatch.setenv("GEMINI_API_KEY_2", "y")
    monkeypatch.setenv("GEMINI_KEY_TIER_2", "free")
    assert [r.name for r in fd.select_free_keys(aside=[])] == ["GEMINI_API_KEY_2"]


def test_402_is_credit_not_quota():
    assert fd.classify_outcome(402, "prepayment credits are depleted") == fd.CREDIT
    assert fd.classify_outcome(429, "RESOURCE_EXHAUSTED per day") == fd.QUOTA
    assert fd.classify_outcome(503, "oops") == fd.UNAVAILABLE
    assert fd.classify_outcome(400, "INVALID_ARGUMENT") == fd.FAILED


def test_worker_stop_rules():
    w = fd.WorkerState("k")
    assert w.record(fd.FAILED) and w.record(fd.FAILED)
    assert w.record(fd.OK)  # resets
    assert w.record(fd.FAILED) and w.record(fd.UNAVAILABLE)
    # the third in a row pauses the worker; it does not stop it (owner, 2026-12-15)
    assert w.record(fd.FAILED) and w.pause_due and w.pauses == 1
    assert w.record(fd.FAILED) and not w.pause_due  # the count started again
    assert not fd.WorkerState("k").record(fd.QUOTA)
    assert not fd.WorkerState("k").record(fd.CREDIT)


def test_order():
    rows = [
        {"video_id": "a", "score": 9},
        {"video_id": "b", "topics": "data_center", "score": 1},
        {"video_id": "c", "topics": "data_center", "public_comment": True, "score": 0},
        {"video_id": "d", "score": 12},
    ]
    assert [r["video_id"] for r in fd.order_meetings(rows)] == ["c", "b", "d", "a"]


def test_402_requeues_to_other_key():
    keys = [K.KeyRef("GEMINI_API_KEY_1", "free"), K.KeyRef("GEMINI_API_KEY_2", "free")]
    seen = []

    def run_one(ref, m):
        seen.append((ref.name, m["video_id"]))
        return fd.CREDIT if ref.name == "GEMINI_API_KEY_1" else fd.OK

    rep = fd.run_keys(keys, [{"video_id": "v1"}, {"video_id": "v2"}], run_one)
    assert sorted(rep["done"]) == ["v1", "v2"]
    assert rep["set_aside"] == ["GEMINI_API_KEY_1"]
    assert rep["left"] == 0


def test_refuses_paid_key():
    with pytest.raises(ValueError):
        fd.run_keys([K.KeyRef("GEMINI_API_KEY_9", "paid")], [], lambda r, m: fd.OK)


def test_dry_run_prints_names_only(monkeypatch, capsys):
    for n in list(__import__("os").environ):
        if n.startswith("GEMINI_"):
            monkeypatch.delenv(n)
    monkeypatch.setenv("LLM_SKIP_DOTENV", "1")
    monkeypatch.setenv("GEMINI_API_KEY_1", "SECRETVALUE")
    monkeypatch.setenv("GEMINI_KEY_TIER_1", "free")
    monkeypatch.setattr(K, "set_aside", lambda now=None: {})
    rc = fd.main(
        ["--dry-run"],
        meeting_source=lambda: [
            {"video_id": "v1", "state": "VA", "topics": "data center"}
        ],
    )
    out = capsys.readouterr().out
    assert (
        rc == 0
        and "GEMINI_API_KEY_1 [free]" in out
        and "v1" in out
        and "SECRETVALUE" not in out
    )


def _keys(n=1):
    return [K.KeyRef(f"GEMINI_API_KEY_{i}", "free") for i in range(1, n + 1)]


def test_three_failures_pause_then_go_on():
    """Three failures in a row pause 15 minutes; the worker then reads the rest (#3973, owner 2026-12-15)."""
    outcomes = iter([fd.FAILED, fd.FAILED, fd.FAILED, fd.OK, fd.OK])
    slept = []
    meetings = [{"video_id": f"v{i}"} for i in range(5)]
    rep = fd.run_keys(
        _keys(), meetings, lambda r, m: next(outcomes), sleep=slept.append
    )
    assert slept == [fd.PAUSE_SECONDS] and fd.PAUSE_SECONDS == 900
    assert rep["done"] == ["v3", "v4"] and rep["failed"] == ["v0", "v1", "v2"]
    assert rep["stopped"] == {} and rep["pauses"] == {"GEMINI_API_KEY_1": 1}


def test_unavailable_goes_to_back_three_tries_refused_not_retried():
    calls = []

    def run_one(ref, m):
        calls.append(m["video_id"])
        return {"bad": fd.UNAVAILABLE, "no": fd.FAILED}.get(m["video_id"], fd.OK)

    rep = fd.run_keys(
        _keys(),
        [{"video_id": "bad"}, {"video_id": "no"}, {"video_id": "ok"}],
        run_one,
        sleep=lambda s: None,
    )
    # "bad" goes to the back of the queue after each try, three tries in all; "no" is tried once
    assert calls == ["bad", "no", "ok", "bad", "bad"]
    assert (
        rep["gave_up"] == ["bad"] and rep["failed"] == ["no"] and rep["done"] == ["ok"]
    )
    assert rep["left"] == 0


def test_unavailable_then_ok_on_retry():
    seen = {}

    def run_one(ref, m):
        seen[m["video_id"]] = seen.get(m["video_id"], 0) + 1
        return fd.UNAVAILABLE if seen[m["video_id"]] == 1 else fd.OK

    rep = fd.run_keys(_keys(), [{"video_id": "a"}], run_one, sleep=lambda s: None)
    assert rep["done"] == ["a"] and rep["gave_up"] == []


def test_crash_counts_as_unavailable_and_worker_goes_on():
    def run_one(ref, m):
        if m["video_id"] == "boom":
            raise OSError("dns")
        return fd.OK

    rep = fd.run_keys(
        _keys(),
        [{"video_id": "boom"}, {"video_id": "ok"}],
        run_one,
        sleep=lambda s: None,
    )
    assert rep["done"] == ["ok"] and rep["gave_up"] == ["boom"]


def test_time_limit_is_45_minutes_or_meeting_length():
    assert fd.time_limit_seconds({"minutes": 20}) == 45 * 60
    assert fd.time_limit_seconds({"minutes": 180}) == 180 * 60
    assert fd.time_limit_seconds({}) == 45 * 60
    assert fd.time_limit_seconds({"minutes": "n/a"}) == 45 * 60


def test_run_with_time_limit_ends_a_hung_process():
    import time

    t0 = time.monotonic()
    assert fd.run_with_time_limit(time.sleep, (60,), 1.5) == ("timeout", None)
    assert time.monotonic() - t0 < 30


def test_run_with_time_limit_returns_value_and_crash():
    import operator

    assert fd.run_with_time_limit(operator.add, (2, 3), 60) == ("ok", 5)
    kind, name = fd.run_with_time_limit(operator.truediv, (1, 0), 60)
    assert (kind, name) == ("error", "ZeroDivisionError")


def test_transcribe_one_time_out_is_unavailable(monkeypatch):
    monkeypatch.setattr(
        fd, "run_with_time_limit", lambda target, args, seconds, **kw: ("timeout", None)
    )
    assert (
        fd.transcribe_one(_keys()[0], {"video_id": "v", "minutes": 10})
        == fd.UNAVAILABLE
    )
    monkeypatch.setattr(
        fd, "run_with_time_limit", lambda target, args, seconds, **kw: ("ok", fd.QUOTA)
    )
    assert fd.transcribe_one(_keys()[0], {"video_id": "v", "minutes": 10}) == fd.QUOTA


def test_child_refuses_paid_key():
    with pytest.raises(ValueError):
        fd._transcribe_in_process(
            "GEMINI_API_KEY_9", "paid", {"video_id": "v", "minutes": 1}
        )


def test_outcome_of():
    from llm.gemini import failures as fail

    assert fd.outcome_of(0, None, None) == fd.OK
    # the key ran out partway and the next key finished the meeting: done, not read again
    assert fd.outcome_of(0, K.REASON_DAILY, None) == fd.OK
    assert fd.outcome_of(0, K.REASON_CREDIT, None) == fd.OK
    assert fd.outcome_of(1, K.REASON_CREDIT, None) == fd.CREDIT
    assert fd.outcome_of(5, None, fail.FREE_DAILY_QUOTA) == fd.QUOTA
    assert fd.outcome_of(1, None, fail.UNAVAILABLE) == fd.UNAVAILABLE
    assert fd.outcome_of(1, None, fail.REFUSED) == fd.FAILED
    assert fd.outcome_of(1, None, fail.MEDIA) == fd.FAILED


def test_one_key_is_used_up_before_the_next_starts():
    """Owner, 2026-12-16: exhaust one key before going to the next, never two at once."""
    left = {"GEMINI_API_KEY_1": 2, "GEMINI_API_KEY_2": 1, "GEMINI_API_KEY_3": 9}
    calls, running = [], []

    def run_one(ref, m):
        assert not running, "two meetings at once"
        running.append(ref.name)
        calls.append((ref.name[-1], m["video_id"]))
        left[ref.name] -= 1
        running.clear()
        return fd.OK if left[ref.name] >= 0 else fd.QUOTA

    rep = fd.run_keys(_keys(3), [{"video_id": f"v{i}"} for i in range(5)], run_one)
    # the meeting a key ran out on is the next key's first
    assert calls == [
        ("1", "v0"),
        ("1", "v1"),
        ("1", "v2"),
        ("2", "v2"),
        ("2", "v3"),
        ("3", "v3"),
        ("3", "v4"),
    ]
    assert rep["done"] == ["v0", "v1", "v2", "v3", "v4"] and rep["left"] == 0
    assert list(rep["stopped"]) == ["GEMINI_API_KEY_1", "GEMINI_API_KEY_2"]


def test_every_key_used_up_leaves_the_rest_for_tomorrow():
    rep = fd.run_keys(
        _keys(2), [{"video_id": "a"}, {"video_id": "b"}], lambda r, m: fd.QUOTA
    )
    assert rep["done"] == [] and rep["left"] == 2 and len(rep["stopped"]) == 2


def test_meeting_finished_on_the_next_key_is_done_once():
    calls, aside = [], {}

    def run_one(ref, m):
        calls.append((ref.name[-1], m["video_id"]))
        if m["video_id"] == "a":
            aside[ref.name] = K.REASON_DAILY  # ran out partway; the reader finished it
        return fd.OK

    rep = fd.run_keys(
        _keys(2),
        [{"video_id": "a"}, {"video_id": "b"}],
        run_one,
        aside_reason=aside.get,
    )
    assert calls == [("1", "a"), ("2", "b")]
    assert rep["done"] == ["a", "b"] and rep["left"] == 0
    assert list(rep["stopped"]) == ["GEMINI_API_KEY_1"]


def test_drop_transcribed_keeps_unread_and_half_done(tmp_path):
    (tmp_path / "done").mkdir()
    (tmp_path / "done" / "transcribe-20261217T000000Z-abc.txt").write_text("T1")
    (tmp_path / "half").mkdir()
    (tmp_path / "half" / "transcribe-20261217T000000Z-abc-00000-raw.json").write_text(
        "{}"
    )
    rows = [{"video_id": "done"}, {"video_id": "half"}, {"video_id": "new"}]
    assert [m["video_id"] for m in fd.drop_transcribed(rows, tmp_path)] == [
        "half",
        "new",
    ]
