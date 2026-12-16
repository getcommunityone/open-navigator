"""Free-key daily planner (#3973): fakes only, no network."""

from __future__ import annotations

import pytest
from llm.gemini import free_daily as fd
from llm.gemini import keys as K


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
    assert fd.classify_outcome(500, "oops") == fd.FAILED


def test_worker_stop_rules():
    w = fd.WorkerState("k")
    assert w.record(fd.FAILED) and w.record(fd.FAILED)
    assert w.record(fd.OK)  # resets
    assert w.record(fd.FAILED) and w.record(fd.FAILED)
    assert not w.record(fd.FAILED)
    assert not fd.WorkerState("k").record(fd.QUOTA)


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

    rep = fd.run_workers(keys, [{"video_id": "v1"}, {"video_id": "v2"}], run_one)
    assert sorted(rep["done"]) == ["v1", "v2"]
    assert rep["set_aside"] == ["GEMINI_API_KEY_1"]
    assert rep["left"] == 0


def test_refuses_paid_key():
    with pytest.raises(ValueError):
        fd.run_workers([K.KeyRef("GEMINI_API_KEY_9", "paid")], [], lambda r, m: fd.OK)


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
