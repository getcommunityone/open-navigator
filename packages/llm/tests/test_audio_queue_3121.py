"""The Pass 1 batch queue (#3121): the plan's order, stopping at the month's Gemini limit. No network, no model."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import audio_queue as aq

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
NO_PRICES: dict = {"models": {}, "gpus": {}}


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    for name in list(os.environ):
        if name.startswith(("LLM_DAILY_BUDGET_USD", "LLM_BUDGET_USD_", "LLM_MONTHLY_BUDGET_USD")):
            monkeypatch.delenv(name, raising=False)


def _m(vid, state="GA", body="City Council", date="2026-12-01", minutes=60, **kw):
    return {"video_id": vid, "state": state, "body": body, "date": date, "minutes": minutes, "place": "X", **kw}


def test_body_kind_from_name_and_given():
    assert aq.body_kind({"body": "Board of Education"}) == "school_board"
    assert aq.body_kind({"body": "Annual Town Meeting"}) == "town_meeting"
    assert aq.body_kind({"body": "Planning and Zoning Commission"}) == "planning_zoning"
    assert aq.body_kind({"body": "County Commission"}) == "council_commission"
    assert aq.body_kind({"body": "Library Trustees"}) == "other"
    assert aq.body_kind({"body": "City Council", "body_kind": "town_meeting"}) == "town_meeting"
    assert aq.body_kind({"body_kind": "nonsense", "body": "Board of Education"}) == "school_board"


def test_order_follows_the_plan():
    items = [
        _m("school", body="Board of Education"),
        _m("other", body="Library Board"),
        _m("pz", body="Planning Commission"),
        _m("council", body="City Council"),
        _m("town", body="Town Meeting"),
        _m("al_school", state="AL", body="Board of Education"),
    ]
    assert [m["video_id"] for m in aq.order(items)] == ["al_school", "town", "council", "pz", "other", "school"]


def test_newest_first_within_a_step():
    items = [_m("old", date="2026-09-01"), _m("new", date="2026-12-10"), _m("mid", date="2026-11-01")]
    assert [m["video_id"] for m in aq.order(items)] == ["new", "mid", "old"]


def test_meeting_worst_case_sums_its_slices_at_the_batch_rate():
    one_slice = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800), "batch")
    assert aq.meeting_worst_usd(60, 1800) == pytest.approx(2 * one_slice)
    assert aq.meeting_worst_usd(60, 1800, "batch") < aq.meeting_worst_usd(60, 1800, "interactive")


def test_queue_stops_at_the_limit_and_never_skips_ahead():
    per = aq.meeting_worst_usd(60, 1800)
    items = [
        _m("a", state="AL"),
        _m("b", body="Town Meeting"),
        _m("big", body="City Council", minutes=600),  # doesn't fit
        _m("small", body="Planning Board", minutes=10),  # would fit, but comes after the stop
    ]
    queue, left = aq.build_queue(items, remaining_usd=per * 2.5)
    assert [q["video_id"] for q in queue] == ["a", "b"]
    assert [q["priority"] for q in queue] == [1, 2]
    assert sum(q["worst_usd"] for q in queue) <= per * 2.5
    assert [x["video_id"] for x in left] == ["big", "small"]
    assert "would pass" in left[0]["reason"] and "after the month's limit" in left[1]["reason"]


def test_zero_left_queues_nothing_and_unpriceable_is_named():
    queue, left = aq.build_queue([_m("a"), _m("nolen", minutes=None)], remaining_usd=0)
    assert queue == []
    assert {x["video_id"]: x["reason"] for x in left}["nolen"].startswith("no length")


def test_duplicates_are_dropped():
    queue, _left = aq.build_queue([_m("a"), _m("a")], remaining_usd=100)
    assert [q["video_id"] for q in queue] == ["a"]


def test_remaining_is_the_smaller_of_model_and_total(monkeypatch: pytest.MonkeyPatch):
    rows = [
        {"called_at": "2026-12-02T00:00:00+00:00", "model": "gemini-3.1-flash-lite", "is_ok": True, "billed_usd": 30.0},
        {"called_at": "2026-12-02T00:00:00+00:00", "model": "claude-haiku-5-5", "is_ok": True, "billed_usd": 40.0},
    ]
    assert aq.remaining_gemini_usd("gemini-3.1-flash-lite", rows=rows, prices=NO_PRICES, now=NOW) == 70.0
    monkeypatch.setenv("LLM_MONTHLY_BUDGET_USD", "80")
    assert aq.remaining_gemini_usd("gemini-3.1-flash-lite", rows=rows, prices=NO_PRICES, now=NOW) == 10.0
    monkeypatch.setenv("LLM_MONTHLY_BUDGET_USD", "50")
    assert aq.remaining_gemini_usd("gemini-3.1-flash-lite", rows=rows, prices=NO_PRICES, now=NOW) == 0.0


def test_cli_writes_queue_and_submit_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "logs"))
    (tmp_path / "logs").mkdir()
    cands = tmp_path / "c.json"
    cands.write_text(
        json.dumps([_m("a", state="AL"), _m("b", diarization_route="archive_audio", source="archive_org")])
    )
    out, sub = tmp_path / "q.jsonl", tmp_path / "s.json"
    assert aq.main(["--candidates", str(cands), "--out", str(out), "--submit-file", str(sub), "--remaining-usd", "50"]) == 0
    lines = [json.loads(x) for x in out.read_text().splitlines()]
    assert [q["video_id"] for q in lines] == ["a", "b"]
    assert set(lines[0]) >= {"source", "video_id", "meeting_id", "diarization_route", "priority"}
    # submit only takes the YouTube-URL route; the archive.org meeting waits for its own route (#3119).
    assert json.loads(sub.read_text()) == [
        {"video_id": "a", "place": "X", "state": "AL", "date": "2026-12-01", "minutes": 60.0}
    ]


def test_cli_never_exceeds_what_the_logs_leave(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys):
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_MONTHLY_BUDGET_USD", "0")
    cands = tmp_path / "c.json"
    cands.write_text(json.dumps([_m("a")]))
    assert aq.main(["--candidates", str(cands), "--out", str(tmp_path / "q.jsonl"), "--remaining-usd", "50"]) == 0
    assert json.loads(capsys.readouterr().out)["queued"] == 0
