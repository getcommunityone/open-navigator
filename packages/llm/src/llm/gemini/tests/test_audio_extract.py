"""Offline tests for the Gemini audio pass helpers (#3042): offsets are added in code, turns snap to captions."""

import json
from pathlib import Path

from llm.gemini import audio_extract as ae
from llm.gemini.audio_extract import (
    Turn,
    absolute_lines,
    check_reply,
    estimate_cost,
    parse_clock,
    parse_turns,
    snap_to_captions,
)


def test_parse_clock_forms():
    assert parse_clock("04:39") == 279
    assert parse_clock("1:02:03") == 3723
    assert parse_clock("[12:05]") == 725
    assert parse_clock("04:39:691") == 279
    assert parse_clock("speaker") is None


def test_absolute_lines_adds_the_slice_offset_and_scopes_labels():
    text = "00:10 | S1 | official | Mayor Marks | Call to order.\nnot a turn\n29:59 | S2 | public | - | Thank you."
    out = absolute_lines(text, 1800, slice_no=2)
    assert out == [
        "1810 | s2:S1 | official | Mayor Marks | Call to order.",
        "3599 | s2:S2 | public | - | Thank you.",
    ]
    turns = parse_turns("\n".join(out))
    assert [t.t0_sec for t in turns] == [1810, 3599]
    assert turns[0].speaker == "s2:S1"


def test_snap_moves_matched_turns_to_the_caption_cue_and_scores():
    cues = [
        (279.6, "Everybody can take their seats. We're going to get started."),
        (288.2, "And then if you don't mind calling roll."),
        (
            4377.9,
            "Hi. My name is Tracy Etter, former software engineer starting nineteen seventy six",
        ),
    ]
    turns = [
        Turn(
            220,
            "s1:S1",
            "official",
            "-",
            "Everybody can take their seats, we're going to get started tonight",
        ),
        Turn(
            4318,
            "s3:S6",
            "public",
            "Etter",
            "Hi, my name is Tracy Etter, former software engineer starting nineteen",
        ),
        Turn(
            5000,
            "s3:S9",
            "public",
            "-",
            "Completely invented sentence about orbital rockets and moon gardens today",
        ),
    ]
    snapped, m = snap_to_captions(turns, cues)
    assert snapped[0].t0_sec == 279
    assert snapped[1].t0_sec == 4377
    assert snapped[2].t0_sec == 5000  # no match: keeps its time
    assert m["lines_checked"] == 3 and m["lines_matched"] == 2
    assert m["match_rate"] == round(2 / 3, 3)
    assert m["passed"] is False  # 67% matched is under the 70% invented-text bar


def test_reply_without_summary_fails():
    problems = check_reply({"turns": [{"t0_sec": 0, "t1_sec": 100}]}, 100)
    assert "summary is required (title and text)" in problems


def test_estimate_scales_with_length():
    assert estimate_cost(3600) > estimate_cost(1800) > 0


def test_find_text_skips_the_prompt_echo():
    from llm.gemini.audio_extract import _find_text

    raw = {
        "steps": [
            {"type": "user_input", "content": [{"type": "text", "text": "PROMPT"}]},
            {"type": "thought", "content": [{"type": "text", "text": "thinking"}]},
            {
                "type": "model_output",
                "content": [
                    {"type": "text", "text": "00:01 | S1 | official | - | Hi."}
                ],
            },
        ]
    }
    assert _find_text(raw) == "00:01 | S1 | official | - | Hi."


def test_video_times_after_the_first_slice_are_not_offset_twice():
    clip = "00:10 | S1 | official | - | Call to order.\n29:59 | S2 | public | - | Thank you."
    video = "34:41 | S1 | official | - | Let's go ahead.\n59:59 | S2 | staff | - | Yes."
    assert [ln.split(" | ")[0] for ln in absolute_lines(clip, 1800, slice_no=2)] == [
        "1810",
        "3599",
    ]
    assert [ln.split(" | ")[0] for ln in absolute_lines(video, 1800, slice_no=2)] == [
        "2081",
        "3599",
    ]
    # the first slice is the same either way
    assert absolute_lines(clip, 0, slice_no=1)[0].startswith("10 | s1:S1")


def test_a_refused_last_slice_past_the_end_counts_as_the_end():
    # Pilot 12-10: estimate 122 min, speech ran to 7142 s, the slice at 7200 s was refused.
    lines = ["5400 | s4:S1 | official | | Call to order.", "7142 | s4:S1 | official | | We're adjourned."]
    assert ae.last_turn_second(lines) == 7142
    assert ae.video_ended_before(7200, 7320, 7320, lines)
    # Not the last slice, or speech stopped long before it: a real failure, so it still raises.
    assert not ae.video_ended_before(5400, 7200, 7320, lines)
    assert not ae.video_ended_before(7200, 7320, 7320, ["3000 | s2:S1 | official | | Recess."])
    assert not ae.video_ended_before(0, 1800, 1800, [])


def test_spent_on_disk_counts_each_interaction_once_and_skips_rechecks(tmp_path, monkeypatch):
    import json as _json

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path / vid)
    d = tmp_path / "v1"
    d.mkdir()
    usage = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    # The same paid slice saved twice (a rerun reused it), and a failed run's slice that a $0 row never counted.
    (d / "transcribe-A-00000-raw.json").write_text(_json.dumps({"id": "i1", "usage": usage}))
    (d / "transcribe-B-00000-raw.json").write_text(_json.dumps({"id": "i1", "usage": usage}))
    (d / "transcribe-A-01800-raw.json").write_text(_json.dumps({"id": "i2", "usage": usage}))
    (d / "pass2-v1-X-report.json").write_text(_json.dumps({"cost_usd": 0.5}))
    (d / "pass2-v1-Y-report.json").write_text(_json.dumps({"cost_usd": 0.5, "rechecked_from": "X"}))
    # No modality breakdown: all input at the audio rate, the upper bound
    per_m = ae.gemini_rates()["audio_input_usd_per_1m"]
    assert ae.spent_on_disk(["v1"]) == round(2 * per_m + 0.5, 4)


# --- pricing (review finding 2): one source of truth, each modality at its own rate --------------------------------


def test_gemini_rates_come_from_prices_yaml():
    from llm.usage.prices import load_prices

    entry = load_prices()["models"][ae.MODEL]["interactive"]
    rates = ae.gemini_rates()
    assert rates == {
        "input_usd_per_1m": entry["input_usd_per_1m"],
        "audio_input_usd_per_1m": entry["audio_input_usd_per_1m"],
        "output_usd_per_1m": entry["output_usd_per_1m"],
    }
    assert rates["audio_input_usd_per_1m"] > rates["input_usd_per_1m"]
    assert not hasattr(ae, "PRICES")


def test_usage_cost_prices_each_modality():
    r = ae.gemini_rates()
    usage = {
        "total_input_tokens": 1_050_000,
        "input_tokens_by_modality": [
            {"modality": "video", "tokens": 1_000_000},
            {"modality": "text", "tokens": 50_000},
        ],
        "total_output_tokens": 90_000,
        "total_thought_tokens": 10_000,
    }
    expected = (
        1_000_000 * r["audio_input_usd_per_1m"]  # a YouTube URL's "video" count is mostly soundtrack
        + 50_000 * r["input_usd_per_1m"]
        + 100_000 * r["output_usd_per_1m"]
    ) / 1e6
    assert abs(ae.gemini_usage_cost(usage) - expected) < 1e-12
    # input the breakdown doesn't cover, or no breakdown at all, is priced at the audio rate
    bare = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    assert abs(ae.gemini_usage_cost(bare) - r["audio_input_usd_per_1m"]) < 1e-12


def test_missing_audio_rate_refuses(monkeypatch):
    from llm.usage import prices

    monkeypatch.setattr(
        prices,
        "load_prices",
        lambda path=None: {"models": {ae.MODEL: {"source": "x", "read_date": "2026-12-10",
                                                 "interactive": {"input_usd_per_1m": 0.25, "output_usd_per_1m": 1.5}}}},
    )
    import pytest

    with pytest.raises(RuntimeError, match="audio_input_usd_per_1m"):
        ae.gemini_rates()


# --- the cap holds in the worst case (review finding 1) ------------------------------------------------------------


def test_slice_output_cap_is_far_above_what_slices_write_and_bounds_the_worst_case():
    # 199 saved 30-minute slices (12-10) wrote at most 12,619 output tokens
    assert ae.slice_max_output_tokens(1800) == 32_768 >= 2 * 12_619
    assert ae.slice_max_output_tokens(60) == ae.SLICE_OUTPUT_TOKENS_MIN
    assert ae.slice_max_output_tokens(4 * 3600) == ae.SLICE_OUTPUT_TOKENS_MAX
    r = ae.gemini_rates()
    worst = ae.slice_worst_usd(1800, 32_768)
    # a real full slice: 50,941 video + 228 text tokens in, 12,619 out
    real = ae.gemini_usage_cost(
        {"total_input_tokens": 51_169, "input_tokens_by_modality": [
            {"modality": "video", "tokens": 50_941}, {"modality": "text", "tokens": 228}],
         "total_output_tokens": 12_619}
    )
    assert real < worst
    assert worst == (1800 * ae.VIDEO_TOKENS_PER_SECOND + ae.SLICE_PROMPT_TOKENS_MAX) * r[
        "audio_input_usd_per_1m"
    ] / 1e6 + 32_768 * r["output_usd_per_1m"] / 1e6


class FakeGemini:
    """Stands in for the Interactions API: every slice writes ``out`` output tokens (the worst case when it is the cap)."""

    def __init__(self, out_tokens, *, drop_first_posts=0):
        self.out = out_tokens
        self.posts = []
        self.drop = drop_first_posts

    def http(self, method, url, *, tries=4, before_retry=None, **kw):
        import httpx

        assert method == "POST"
        attempt = 0
        while True:
            attempt += 1
            if self.drop:
                self.drop -= 1
                self.posts.append(None)  # sent, possibly billed, no answer
                if attempt == tries or (before_retry is not None and not before_retry()):
                    raise httpx.ConnectError("dropped")
                continue
            body = kw["json"]
            self.posts.append(body)
            return httpx.Response(200, json={"id": f"i{len(self.posts)}", "status": "in_progress", "body": body})

    def poll(self, first, key, trace, **kw):
        body = first["body"]
        proc = body["input"][0]["processing"]
        secs = int(proc["end_offset"][:-1]) - int(proc["start_offset"][:-1])
        out = self.out if self.out is not None else body["generation_config"]["max_output_tokens"]
        return {
            "id": first["id"],
            "status": "completed",
            "usage": {
                "total_input_tokens": int(secs * 28.3) + 228,
                "input_tokens_by_modality": [
                    {"modality": "video", "tokens": int(secs * 28.3)},
                    {"modality": "text", "tokens": 228},
                ],
                "total_output_tokens": out,
                "total_thought_tokens": 0,
            },
            "steps": [{"type": "model_output", "content": [{"type": "text", "text": "00:05 | S1 | official | - | Hello there."}]}],
        }


def _transcribe_ns(minutes, cap, spent_before=0.0):
    import argparse

    return argparse.Namespace(
        video_id="v1", minutes=minutes, slice_minutes=30, place="Athens", state="AL", date="2026-04-27",
        roster=[], key="GEMINI_API_KEY_1", cap_usd=cap, spent_before_usd=spent_before,
    )


def _fake_env(monkeypatch, tmp_path, fake):
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_1", "k")])
    monkeypatch.setattr(ae, "_http", fake.http)
    monkeypatch.setattr(ae, "_poll", fake.poll)
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: None)


def test_transcribe_stops_before_a_slice_whose_worst_case_would_pass_the_cap(tmp_path, monkeypatch):
    fake = FakeGemini(out_tokens=None)  # every slice writes to the output cap: the worst case really happens
    _fake_env(monkeypatch, tmp_path, fake)
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    cap = 2.5 * worst  # room for two slices of a four-slice meeting
    ns = _transcribe_ns(120, cap)
    assert ae.run_transcribe(ns) == 4
    assert len(fake.posts) == 2
    assert ns.result["complete"] is False and ns.result["stopped_at_cap_before_second"] == 3600
    assert ns.result["cost_usd"] <= cap
    assert ns.unconfirmed_usd == 0
    # the paid slices are saved, so a rerun with more room reuses them and pays only for the rest
    assert len(list(tmp_path.glob("transcribe-*-raw.json"))) == 2
    fake2 = FakeGemini(out_tokens=None)
    _fake_env(monkeypatch, tmp_path, fake2)
    ns2 = _transcribe_ns(120, 10)
    assert ae.run_transcribe(ns2) == 0 and len(fake2.posts) == 2 and ns2.result["complete"]


def test_transcribe_counts_spend_already_on_disk(tmp_path, monkeypatch):
    fake = FakeGemini(out_tokens=9_000)
    _fake_env(monkeypatch, tmp_path, fake)
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    ns = _transcribe_ns(60, cap=1.0, spent_before=1.0 - worst / 2)
    assert ae.run_transcribe(ns) == 4
    assert fake.posts == []  # not even one slice fits


def test_a_dropped_request_stays_counted_and_the_retry_must_fit(tmp_path, monkeypatch):
    import httpx
    import pytest

    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    fake = FakeGemini(out_tokens=9_000, drop_first_posts=1)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(30, cap=1.5 * worst)  # one slice fits, a second (the retry) would not
    with pytest.raises(httpx.ConnectError):
        ae.run_transcribe(ns)
    assert len(fake.posts) == 1
    assert ns.unconfirmed_usd == pytest.approx(worst)  # the dropped one may have been billed

    fake = FakeGemini(out_tokens=9_000, drop_first_posts=1)
    _fake_env(monkeypatch, tmp_path / "b", fake)
    (tmp_path / "b").mkdir()
    ns = _transcribe_ns(30, cap=2.5 * worst)
    assert ae.run_transcribe(ns) == 0
    assert len(fake.posts) == 2
    assert ns.unconfirmed_usd == pytest.approx(worst)  # the dropped request is still counted
    assert ns.result["cost_usd"] + ns.unconfirmed_usd <= ns.cap_usd
    # and on disk, for the next meeting of a batch or a rerun: the retry's reply plus the dropped one's worst case
    assert ae.spent_on_disk(["v1"]) == pytest.approx(ns.result["cost_usd"] + worst, abs=1e-4)


def test_batch_holds_the_cap_on_real_spend(tmp_path, monkeypatch):
    import json as _json

    import pytest
    from llm.claude import meeting_pass2 as p2

    fake = FakeGemini(out_tokens=None)  # worst case output on every slice
    _fake_env(monkeypatch, tmp_path, fake)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    analyzed = []

    def fake_analyze(ns):
        analyzed.append((ns.cap_usd, ns.spent_before_usd))
        ns.result = {"cost_usd": 0.0, "model_used": p2.DEFAULT_MODEL}
        return 0

    monkeypatch.setattr(ae, "run_analyze", fake_analyze)
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    meetings = [
        {"video_id": f"m{i}", "place": "Athens", "state": "AL", "date": "2026-04-27", "minutes": 120}
        for i in range(3)
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(_json.dumps(meetings))
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    # After the first meeting (four worst-case slices), the second meeting's estimate still fits, so it starts, but
    # its worst-case slices run out of room before its last one.
    cap = 7.3 * worst
    out = tmp_path / "progress.json"
    import argparse

    ns = argparse.Namespace(meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_1", cap_usd=cap)
    assert ae.run_batch(ns) == 0
    rows = _json.loads(out.read_text())
    assert [r["status"] for r in rows] == ["passed", "stopped_at_cap"]
    assert len(fake.posts) == 7  # four for the first meeting, three for the second
    assert ae.spent_on_disk([m["video_id"] for m in meetings]) <= cap
    # Claude is held to the batch cap with the real spend counted (the first meeting's four slices)
    assert analyzed == [(cap, pytest.approx(ae.spent_on_disk(["m0"]), abs=1e-4))]


# --- reservations on disk (review refutation, 12-10): a request that may be billed is counted across runs ----------


class TimeoutOnFirstPoll(FakeGemini):
    """The first slice's poll gives up while the interaction still runs (Google may still finish and bill it)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.polls = 0

    def poll(self, first, key, trace, **kw):
        self.polls += 1
        if self.polls == 1:
            raise RuntimeError("interaction i1 still 'in_progress' after 1800s")
        return super().poll(first, key, trace, **kw)


def test_a_timed_out_slice_stays_counted_on_disk_for_the_next_run(tmp_path, monkeypatch):
    import json as _json

    import pytest

    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    fake = TimeoutOnFirstPoll(out_tokens=None)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(60, cap=10)
    with pytest.raises(RuntimeError):
        ae.run_transcribe(ns)
    pending = list(tmp_path.glob("transcribe-*-00000-pending.json"))
    assert len(pending) == 1
    rec = _json.loads(pending[0].read_text())
    assert rec["requests"] == 1 and rec["interaction_ids"] == ["i1"]
    # a fresh process knows nothing in memory, but the disk still holds the possibly billed slice
    assert ae.spent_on_disk(["v1"]) == pytest.approx(worst, abs=1e-4)
    assert ae.pending_on_disk(["v1"]) == pytest.approx(worst)


def test_the_cap_holds_across_a_timed_out_run_and_a_fresh_batch(tmp_path, monkeypatch):
    import argparse
    import json as _json

    from llm.claude import meeting_pass2 as p2

    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    monkeypatch.setattr(ae, "run_analyze", lambda ns: setattr(ns, "result", {"cost_usd": 0.0}) or 0)
    meetings = [{"video_id": "m0", "place": "Athens", "state": "AL", "date": "2026-04-27", "minutes": 60}]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(_json.dumps(meetings))
    cap = 2.5 * worst  # room for two worst-case slices in all
    fake = TimeoutOnFirstPoll(out_tokens=None)
    _fake_env(monkeypatch, tmp_path, fake)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid)

    def run(out):
        return ae.run_batch(argparse.Namespace(meetings=str(mpath), out=str(tmp_path / out), key="GEMINI_API_KEY_1", cap_usd=cap))

    assert run("p1.json") == 0
    assert _json.loads((tmp_path / "p1.json").read_text())[0]["status"] == "transcribe_failed_9"
    assert len(fake.posts) == 1  # the slice that timed out
    # A new process: the second run may send only one more slice (the timed-out one still counts), not two.
    fake2 = FakeGemini(out_tokens=None)
    monkeypatch.setattr(ae, "_http", fake2.http)
    monkeypatch.setattr(ae, "_poll", fake2.poll)
    assert run("p2.json") == 0
    assert len(fake2.posts) == 1
    assert _json.loads((tmp_path / "p2.json").read_text())[0]["status"] == "stopped_at_cap"
    assert ae.spent_on_disk(["m0"]) <= cap


def test_an_interaction_that_ends_incomplete_is_saved_and_priced(tmp_path, monkeypatch):
    import pytest

    usage = {
        "total_input_tokens": 51_156,
        "input_tokens_by_modality": [{"modality": "text", "tokens": 215}, {"modality": "video", "tokens": 50_941}],
        "total_output_tokens": 65_532,
        "total_thought_tokens": 0,
    }

    class EndsIncomplete(FakeGemini):
        def poll(self, first, key, trace, **kw):
            raise ae.InteractionEnded({"id": first["id"], "status": "incomplete", "usage": usage}, 60)

    fake = EndsIncomplete(out_tokens=None)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(30, cap=10)
    # its bill is over the slice's worst case, so it is the over-worst-case stop (#3084), not a plain failure
    assert ae.run_transcribe(ns) == 4
    assert ns.result["over_worst_case_slice_second"] == 0
    assert ns.unconfirmed_usd == pytest.approx(0)
    assert not list(tmp_path.glob("*-pending.json"))  # settled at its real cost
    assert len(list(tmp_path.glob("transcribe-*-00000-ended.json"))) == 1
    assert ae.spent_on_disk(["v1"]) == pytest.approx(ae.gemini_usage_cost(usage), abs=1e-4)


def test_a_legacy_poll_trace_with_usage_is_counted_once(tmp_path, monkeypatch):
    import json as _json

    import pytest

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    usage = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    # the last poll state of a completed slice repeats its reply's id: not counted twice
    (tmp_path / "transcribe-A-00000-raw.json").write_text(_json.dumps({"id": "i1", "status": "completed", "usage": usage}))
    (tmp_path / "transcribe-A-poll.json").write_text(_json.dumps({"id": "i1", "status": "completed", "usage": usage}))
    # an interaction that ended incomplete before 12-11 left only its poll trace
    (tmp_path / "transcribe-B-poll.json").write_text(_json.dumps({"id": "i9", "status": "incomplete", "usage": usage}))
    # a failed one reports no usage and costs nothing
    (tmp_path / "transcribe-C-poll.json").write_text(_json.dumps({"id": "i8", "status": "failed"}))
    per_m = ae.gemini_rates()["audio_input_usd_per_1m"]
    assert ae.spent_on_disk(["v1"]) == pytest.approx(2 * per_m, abs=1e-4)


def test_a_pending_request_whose_reply_was_saved_is_not_counted_twice(tmp_path, monkeypatch):
    import json as _json

    import pytest

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    usage = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    (tmp_path / "transcribe-A-00000-raw.json").write_text(_json.dumps({"id": "i1", "status": "completed", "usage": usage}))
    # a crash between saving the reply and settling the file, plus a dropped POST that may have been billed
    (tmp_path / "transcribe-A-00000-pending.json").write_text(
        _json.dumps({"worst_usd_per_request": 0.07, "requests": 2, "interaction_ids": ["i1"]})
    )
    per_m = ae.gemini_rates()["audio_input_usd_per_1m"]
    assert ae.spent_on_disk(["v1"]) == pytest.approx(per_m + 0.07, abs=1e-4)


def test_standalone_transcribe_counts_what_the_video_already_cost(tmp_path, monkeypatch):
    import argparse
    import json as _json

    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    fake = FakeGemini(out_tokens=9_000)
    _fake_env(monkeypatch, tmp_path, fake)
    (tmp_path / "transcribe-OLD-00000-pending.json").write_text(
        _json.dumps({"worst_usd_per_request": 1.0 - worst / 2, "requests": 1, "interaction_ids": []})
    )
    ns = argparse.Namespace(
        video_id="v1", minutes=60, slice_minutes=30, place="Athens", state="AL", date="2026-04-27",
        roster=[], key="GEMINI_API_KEY_1", cap_usd=1.0,
    )  # no spent_before_usd: the CLI path
    assert ae.run_transcribe(ns) == 4
    assert fake.posts == []


def test_a_long_roster_raises_the_slice_worst_case(tmp_path, monkeypatch):
    fake = FakeGemini(out_tokens=9_000)
    _fake_env(monkeypatch, tmp_path, fake)
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    ns = _transcribe_ns(30, cap=worst * 1.0001)
    ns.roster = ["Commissioner Firstname Lastname of District Number"] * 200  # ~10k bytes of prompt
    assert ae.run_transcribe(ns) == 4 and fake.posts == []
    ns = _transcribe_ns(30, cap=worst * 1.0001)
    assert ae.run_transcribe(ns) == 0 and len(fake.posts) == 1


def test_smoke_cuts_the_video_at_the_minutes_its_worst_case_assumes(tmp_path, monkeypatch):
    import argparse
    import json as _json

    import httpx

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    for i in range(1, 8):
        monkeypatch.delenv(f"GEMINI_API_KEY_{i}", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_1", "k")
    monkeypatch.setenv("GEMINI_KEY_STATE_FILE", str(tmp_path / "key_state.json"))
    sent = []

    def refuse(url, **kw):
        sent.append(kw["json"])
        return httpx.Response(400, text="refused")

    monkeypatch.setattr(ae.httpx, "post", refuse)
    ns = argparse.Namespace(
        video_id="v1", minutes=60, place="Athens", state="AL", date="2026-04-27", roster=[], jev_hint=[], cap_usd=5.0
    )
    assert ae.run_smoke(ns) == 1
    proc = sent[0]["input"][0]["processing"]
    assert proc["start_offset"] == "0s" and proc["end_offset"] == "3600s"
    req = _json.loads(next(tmp_path.glob("*-request.json")).read_text())
    assert req["input"][0]["processing"]["end_offset"] == "3600s"
    assert not list(tmp_path.glob("*-pending.json"))  # refused, so nothing is reserved


def test_a_claude_call_that_fails_with_no_usage_is_counted_at_its_worst_case(tmp_path, monkeypatch):
    import argparse

    import anthropic
    import httpx
    from llm.claude import meeting_pass2 as p2

    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: None)
    ns = argparse.Namespace(effort="medium", video_id="v1")
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")

    def dropped(**kw):
        raise anthropic.APIConnectionError(request=req)

    monkeypatch.setattr("llm.claude.text_client.call_claude_analysis", dropped)
    a = ae._claude_attempt(None, p2.DEFAULT_MODEL, "s", "u", [], set(), ns, tmp_path / "r.txt", 40_000)
    assert a["cost_estimated"] is True
    assert a["cost_usd"] == p2.estimate_usd(p2.DEFAULT_MODEL, 40_000)

    def refused(**kw):
        raise anthropic.RateLimitError("slow down", response=httpx.Response(429, request=req), body=None)

    monkeypatch.setattr("llm.claude.text_client.call_claude_analysis", refused)
    a = ae._claude_attempt(None, p2.DEFAULT_MODEL, "s", "u", [], set(), ns, tmp_path / "r.txt", 40_000)
    assert a["cost_estimated"] is False and a["cost_usd"] is None  # refused with a status: not run, not billed


# --- review round 4 (12-10): a dropped-and-retried request stays counted; over-worst slices stop; analyze counts disk


def test_a_dropped_post_stays_counted_after_the_retry_is_settled(tmp_path, monkeypatch):
    import json as _json

    import pytest

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    worst = 0.07
    usage = {"total_input_tokens": 1_000_000, "total_output_tokens": 0}
    slice_cost = ae.gemini_usage_cost(usage)
    pending = ae.PendingRequests(tmp_path / "transcribe-A-00000-pending.json", worst)
    pending.sent()  # the first POST drops after it may have been billed
    pending.sent()  # the retry
    pending.started("X")
    (tmp_path / "transcribe-A-00000-raw.json").write_text(_json.dumps({"id": "X", "status": "completed", "usage": usage}))
    # before settling (a crash here): the saved reply is not counted twice, and the dropped one still counts
    assert ae.spent_on_disk(["v1"]) == pytest.approx(slice_cost + worst, abs=1e-4)
    pending.settled(interaction_id="X")
    rec = _json.loads(pending.path.read_text())
    assert rec["requests"] == 1 and rec["interaction_ids"] == []
    assert ae.spent_on_disk(["v1"]) == pytest.approx(slice_cost + worst, abs=1e-4)


def test_a_slice_over_its_worst_case_stops_the_run(tmp_path, monkeypatch):
    class OverWorst(FakeGemini):
        def poll(self, first, key, trace, **kw):
            raw = super().poll(first, key, trace, **kw)
            raw["usage"]["total_input_tokens"] *= 10  # 283 tokens a second: far over VIDEO_TOKENS_PER_SECOND
            for m in raw["usage"]["input_tokens_by_modality"]:
                m["tokens"] *= 10
            return raw

    fake = OverWorst(out_tokens=9_000)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(90, cap=100)
    assert ae.run_transcribe(ns) == 4
    assert len(fake.posts) == 1  # stopped after the first slice, which is saved
    assert ns.result["over_worst_case_slice_second"] == 0
    assert ns.result["stopped_at_cap_before_second"] == 1800 and ns.result["complete"] is False
    assert len(list(tmp_path.glob("transcribe-*-00000-raw.json"))) == 1
    assert ns.result["turns"] == 1  # the paid slice's text is in the partial transcript


def test_standalone_analyze_counts_what_the_video_already_cost(tmp_path, monkeypatch):
    import argparse
    import json as _json

    import anthropic
    from llm.claude import meeting_pass2 as p2

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: object())
    monkeypatch.setattr("llm.claude.text_client.guard_prompt_length", lambda *a, **k: 40_000)
    calls = []
    monkeypatch.setattr(ae, "_claude_attempt", lambda *a, **k: calls.append(a) or {})
    worst = p2.estimate_usd(p2.DEFAULT_MODEL, 40_000) + p2.estimate_usd(p2.ESCALATION_MODEL, 40_000)
    transcript = tmp_path / "t.txt"
    transcript.write_text("5 | S1 | official | - | Hello there.")
    # Gemini slices already possibly billed for this video leave less than the Claude worst case
    (tmp_path / "transcribe-OLD-00000-pending.json").write_text(
        _json.dumps({"worst_usd_per_request": 1.0 - worst / 2, "requests": 1, "interaction_ids": []})
    )
    ns = argparse.Namespace(
        video_id="v1", transcript=str(transcript), place="Athens", state="AL", date="2026-04-27",
        model=p2.DEFAULT_MODEL, effort="medium", no_escalate=False, cap_usd=1.0,
    )  # no spent_before_usd: the CLI path
    assert ae.run_analyze(ns) == 2
    assert calls == []


# --- cost-cap edges (#3084) -------------------------------------------------------------------------------------


class _FrozenDatetime:
    """``datetime`` stand-in whose ``now`` is always the same second."""

    @staticmethod
    def now(tz=None):
        from datetime import datetime as real

        return real(2026, 12, 10, 12, 0, 0, tzinfo=tz)


def test_two_runs_in_the_same_second_keep_both_pending_files(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(ae, "datetime", _FrozenDatetime)
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    for _ in range(2):  # two crashed runs: each leaves its first slice pending
        fake = TimeoutOnFirstPoll(out_tokens=None)
        _fake_env(monkeypatch, tmp_path, fake)
        with pytest.raises(RuntimeError):
            ae.run_transcribe(_transcribe_ns(60, cap=10))
    assert len(list(tmp_path.glob("transcribe-*-00000-pending.json"))) == 2
    assert ae.spent_on_disk(["v1"]) == pytest.approx(2 * worst, abs=1e-4)


class EndedOverWorst(FakeGemini):
    """Every slice ends incomplete, with a bill far over its reserved worst case."""

    def poll(self, first, key, trace, **kw):
        raise ae.InteractionEnded(
            {
                "id": first["id"],
                "status": "failed",
                "usage": {
                    "total_input_tokens": 50_000_000,
                    "input_tokens_by_modality": [{"modality": "video", "tokens": 50_000_000}],
                    "total_output_tokens": 10,
                    "total_thought_tokens": 0,
                },
            },
            5,
        )


def test_an_incomplete_slice_over_its_worst_case_stops_with_exit_4(tmp_path, monkeypatch):
    fake = EndedOverWorst(out_tokens=None)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(120, cap=1000)
    assert ae.run_transcribe(ns) == 4
    assert ns.result["over_worst_case_slice_second"] == 0
    assert len(fake.posts) == 1  # nothing was sent after it
    assert list(tmp_path.glob("transcribe-*-00000-ended.json"))
    assert ae.spent_on_disk(["v1"]) > 1.0  # the real cost is counted


def test_smoke_counts_spend_already_on_disk_against_the_cap(tmp_path, monkeypatch):
    import argparse

    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_1", "k")])
    sent = []
    monkeypatch.setattr(ae.httpx, "post", lambda url, **kw: sent.append(1))
    ae.PendingRequests(tmp_path / "transcribe-OLD-00000-pending.json", 4.95).sent()
    ns = argparse.Namespace(
        video_id="v1", minutes=10, place="Athens", state="AL", date="2026-04-27", roster=[], jev_hint=[], cap_usd=5.0
    )
    assert ae.run_smoke(ns) == 2
    assert sent == []


def test_batch_reads_the_side_vote_ranked_list_highest_first(tmp_path, monkeypatch):
    """#3203: `batch --ranked` reads the scorer's highest scores first and drops the meetings it skips."""
    monkeypatch.setattr(ae, "_api_keys", lambda: [("GEMINI_API_KEY_1", "k")])
    import argparse
    import json as _json

    from llm.claude import meeting_pass2 as p2

    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    monkeypatch.setattr(ae, "spent_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "pending_on_disk", lambda ids: 0.0)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid)
    order = []

    def fake_transcribe(ns):
        order.append(ns.video_id)
        ns.result = {"cost_usd": 0.0, "file": str(tmp_path / f"{ns.video_id}.txt")}
        return 0

    monkeypatch.setattr(ae, "run_transcribe", fake_transcribe)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    monkeypatch.setattr(ae, "run_analyze", lambda ns: setattr(ns, "result", {"cost_usd": 0.0}) or 0)
    meetings = [
        {"video_id": v, "place": "Athens", "state": "AL", "date": "2025-04-27", "minutes": 1} for v in ("a", "b", "c", "d")
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(_json.dumps(meetings))
    ranked = tmp_path / "scores.jsonl"
    rows = [
        {"video_id": "a", "score": 0.1, "predicted": "read"},
        {"video_id": "b", "score": 2.0, "predicted": "read"},
        {"video_id": "c", "score": -3.0, "predicted": "skip"},
    ]
    ranked.write_text("".join(_json.dumps(r) + "\n" for r in rows))
    ns = argparse.Namespace(
        meetings=str(mpath), out=str(tmp_path / "p.json"), key="GEMINI_API_KEY_1", cap_usd=100.0, ranked=str(ranked)
    )
    assert ae.run_batch(ns) == 0
    assert order == ["b", "a", "d"]  # highest first, the scorer's skip dropped, the unscored meeting last


def test_batch_cli_accepts_ranked(monkeypatch):
    seen = {}
    monkeypatch.setattr(ae, "run_batch", lambda ns: seen.update(vars(ns)) or 0)
    assert ae.main(["batch", "--meetings", "m.json", "--out", "o.json", "--cap-usd", "1", "--ranked", "s.jsonl"]) == 0
    assert seen["ranked"] == "s.jsonl"


# --- Pass 1 dropouts (#3257) ----------------------------------------------------------------------------------------


def _speech(a, b, step=4.0):
    """Reference cues every ``step`` seconds from ``a`` to ``b``."""
    out, t = [], float(a)
    while t < b:
        out.append((t, min(t + step, b)))
        t += step
    return out


def test_find_dropouts_finds_a_mid_slice_stretch_and_not_a_recess():
    # turns every 10 s from 0 to 600, none from 600 to 900, then again to 1200
    turns = list(range(0, 600, 10)) + list(range(900, 1200, 10))
    ends = [t + 9 for t in turns]
    # the reference has speech the whole time: 600-900 is a dropout
    assert ae.find_dropouts(turns, _speech(0, 1200), turn_ends=ends) == [(599, 900)]
    # a recess: the reference is silent from 600 to 900 too, so nothing is missing
    recess = _speech(0, 600) + _speech(900, 1200)
    assert ae.find_dropouts(turns, recess, turn_ends=ends) == []


def test_find_dropouts_ignores_short_gaps_and_joins_pauses():
    turns = [0, 100]
    ends = [70, 160]  # a 30 s hole is under the 60 s floor
    assert ae.find_dropouts(turns, _speech(0, 160), turn_ends=ends) == []
    # reference speech with 10 s pauses inside a 120 s hole still counts as one stretch
    turns, ends = [0, 200], [40, 260]
    ref = _speech(0, 60) + _speech(70, 120) + _speech(130, 260)
    assert ae.find_dropouts(turns, ref, turn_ends=ends) == [(40, 200)]


def test_find_dropouts_without_ends_and_at_the_edges():
    # no ends given: each turn covers TURN_MIN_S; the reference runs past the last turn
    assert ae.find_dropouts([0, 5], _speech(0, 200)) == [(10, 200)]
    # no turns at all: the whole reference is missing
    assert ae.find_dropouts([], _speech(30, 120)) == [(30, 120)]


def test_reference_intervals_segments_sharing_a_start_dont_raise():
    """#4926: two cues with the same start made sorted() compare the dicts (TypeError) and ended the meeting."""
    segs = [
        {"start": 5.0, "duration": 2.0, "text": "second"},
        {"start": 5.0, "duration": 4.0, "text": "first"},
        {"start": 1.0, "duration": 1.0, "text": "before"},
    ]
    assert ae.reference_intervals(segs) == [(1.0, 2.0), (5.0, 7.0), (5.0, 9.0)]


def test_reference_intervals_end_at_the_next_cue_or_the_cap():
    segs = [{"start": 0, "text": "a"}, {"start": 3, "text": "b"}, {"start": 40, "text": "c"},
            {"start": 50, "end": 55, "text": "d"}, {"start": 60, "text": "  "}]
    assert ae.reference_intervals(segs) == [(0.0, 3.0), (3.0, 13.0), (40.0, 50.0), (50.0, 55.0)]


class DropoutGemini(FakeGemini):
    """The main slice writes turns every 10 s but leaves 600-900 empty; a retry slice may fill it."""

    def __init__(self, *, fill=True):
        super().__init__(out_tokens=1000)
        self.fill = fill

    def poll(self, first, key, trace, **kw):
        raw = super().poll(first, key, trace, **kw)
        proc = first["body"]["input"][0]["processing"]
        start = int(proc["start_offset"][:-1])
        end = int(proc["end_offset"][:-1])
        if start == 0:
            times = [t for t in range(0, end, 10) if not 600 <= t < 900]
        elif self.fill:
            times = list(range(start, end, 10))  # video times, as gemini-3.1-flash-lite writes after slice 1
        else:
            times = []
        text = "\n".join(f"{t // 60:02d}:{t % 60:02d} | S1 | public | - | word word word word" for t in times)
        raw["steps"] = [{"type": "model_output", "content": [{"type": "text", "text": text or "NO_AUDIO"}]}]
        return raw


def test_transcribe_retries_a_dropout_and_merges_it_by_time(tmp_path, monkeypatch):
    fake = DropoutGemini(fill=True)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(20, 10)
    ns.dropout_reference = _speech(0, 1200)
    assert ae.run_transcribe(ns) == 0
    assert len(fake.posts) == 2  # the slice, then one retry for the stretch
    retry = fake.posts[1]["input"][0]["processing"]
    assert (retry["start_offset"], retry["end_offset"]) == ("580s", "915s")  # (595, 900) padded by 15 s
    r = ns.result
    assert r["dropout_check"] == "ran"
    assert r["dropouts_found"] and r["dropouts_found"] == r["dropouts_filled"]
    assert r["dropouts_left"] == [] and r["complete"] is True
    secs = [int(ln.split("|")[0]) for ln in Path(r["file"]).read_text().splitlines()]
    assert secs == sorted(secs) and any(600 <= s < 900 for s in secs)
    assert len(secs) == len(set(secs))  # the padding's turns are not written twice
    saved = json.loads((tmp_path / Path(r["file"]).name.replace(".txt", ".json")).read_text())
    assert saved["dropouts_filled"] == r["dropouts_filled"]
    # a rerun reuses the saved retry reply and pays nothing more
    fake2 = DropoutGemini(fill=True)
    _fake_env(monkeypatch, tmp_path, fake2)
    ns2 = _transcribe_ns(20, 10)
    ns2.dropout_reference = _speech(0, 1200)
    assert ae.run_transcribe(ns2) == 0 and fake2.posts == [] and ns2.result["complete"]


def test_a_dropout_still_empty_after_the_retry_keeps_the_meeting_incomplete(tmp_path, monkeypatch):
    fake = DropoutGemini(fill=False)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(20, 10)
    ns.dropout_reference = _speech(0, 1200)
    ae.run_transcribe(ns)
    assert len(fake.posts) == 2  # retried once, never more
    r = ns.result
    assert r["dropouts_found"] and r["dropouts_filled"] == []
    assert r["dropouts_left"] and r["complete"] is False


def test_a_recess_in_the_reference_sends_no_retry(tmp_path, monkeypatch):
    fake = DropoutGemini()
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(20, 10)
    ns.dropout_reference = _speech(0, 600) + _speech(900, 1200)
    assert ae.run_transcribe(ns) == 0 and len(fake.posts) == 1
    assert ns.result["dropouts_found"] == [] and ns.result["complete"] is True


def test_no_reference_skips_the_check_and_says_so(tmp_path, monkeypatch):
    fake = DropoutGemini()
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(20, 10)  # conftest: the warehouse gives no reference
    assert ae.run_transcribe(ns) == 0 and len(fake.posts) == 1
    assert ns.result["dropout_check"] == "skipped: no reference transcript"
    assert ns.result["dropouts_found"] == [] and ns.result["complete"] is True


def test_a_retry_reply_is_never_reused_as_a_main_slice(tmp_path):
    (tmp_path / "transcribe-x-dropout01790to01800-raw.json").write_text(
        json.dumps({"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "x"}]}]})
    )
    assert ae.saved_slice(tmp_path, 1800) is None
    assert ae.saved_slice(tmp_path, ae.slice_tag(1790, 1800, True)) is not None


def test_a_run_stopped_on_its_last_main_slice_still_measures_the_dropouts(tmp_path, monkeypatch):
    fake = DropoutGemini()
    fake.out = None  # each slice writes to its output cap, so the cap stops before the second one
    _fake_env(monkeypatch, tmp_path, fake)
    worst = ae.slice_worst_usd(1800, ae.slice_max_output_tokens(1800))
    ns = _transcribe_ns(60, 1.5 * worst)
    ns.dropout_reference = _speech(0, 3600)
    assert ae.run_transcribe(ns) == 4 and len(fake.posts) == 1
    r = ns.result
    assert r["dropout_check"].startswith("ran without retries")
    assert r["dropouts_found"] and r["dropouts_left"] and r["complete"] is False


def test_a_retry_near_the_start_reads_its_times_the_right_way():
    # a stretch at 45-145 s: video times 50..140 and clip times 5..95 overlap under the 60 s margin
    video = "\n".join(f"{t // 60:02d}:{t % 60:02d} | S1 | public | - | w" for t in range(50, 141, 10))
    clip = "\n".join(f"{t // 60:02d}:{t % 60:02d} | S1 | public | - | w" for t in range(5, 96, 10))
    as_video = [int(ln.split("|")[0]) for ln in ae.dropout_lines(video, 45, 145, 0, (45, 145))]
    as_clip = [int(ln.split("|")[0]) for ln in ae.dropout_lines(clip, 45, 145, 0, (45, 145))]
    assert as_video == list(range(50, 141, 10))
    assert as_clip == list(range(50, 141, 10))


def test_music_cues_are_not_speech():
    segs = [{"start": 0, "text": "[Music]"}, {"start": 5, "text": "(applause)"}, {"start": 9, "text": "♪♪"},
            {"start": 12, "text": "Call to order."}]
    assert ae.reference_intervals(segs) == [(12.0, 22.0)]


def test_restitch_keeps_the_filled_stretches(tmp_path, monkeypatch):
    import argparse

    fake = DropoutGemini(fill=True)
    _fake_env(monkeypatch, tmp_path, fake)
    ns = _transcribe_ns(20, 10)
    ns.dropout_reference = _speech(0, 1200)
    assert ae.run_transcribe(ns) == 0
    first = Path(ns.result["file"]).read_text()
    stamp = Path(ns.result["file"]).stem[len("transcribe-"):]
    Path(ns.result["file"]).unlink()
    assert ae.run_restitch(argparse.Namespace(video_id="v1", stamp=stamp, slice_minutes=30)) == 0
    assert Path(ns.result["file"]).read_text() == first

# --- #3409: one meeting over the Pass 2 price tier is set aside; the batch goes on --------------------------------


def test_an_over_tier_meeting_is_set_aside_and_the_batch_goes_on(tmp_path, monkeypatch):
    import argparse
    import json as _json

    from llm.claude import meeting_pass2 as p2

    fake = FakeGemini(out_tokens=100)
    _fake_env(monkeypatch, tmp_path, fake)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    analyzed = []

    def fake_analyze(ns):
        analyzed.append(ns.video_id)
        if ns.video_id == "m1":
            return ae.OVER_PRICE_TIER  # the counted prompt is over the tier; nothing was sent
        ns.result = {"cost_usd": 0.0, "model_used": p2.DEFAULT_MODEL}
        return 0

    monkeypatch.setattr(ae, "run_analyze", fake_analyze)
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    meetings = [
        {"video_id": f"m{i}", "place": "Huntsville", "state": "AL", "date": "2026-04-23", "minutes": 30}
        for i in range(3)
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(_json.dumps(meetings))
    out = tmp_path / "progress.json"
    ns = argparse.Namespace(meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_1", cap_usd=50.0)
    assert ae.run_batch(ns) == 0
    rows = _json.loads(out.read_text())
    assert [(r["video_id"], r["status"]) for r in rows] == [
        ("m0", "passed"), ("m1", "analyze_over_tier"), ("m2", "passed"),
    ]
    assert analyzed == ["m0", "m1", "m2"]


def test_a_meeting_too_long_for_pass2_is_set_aside_before_any_transcription(tmp_path, monkeypatch):
    import argparse
    import json as _json

    from llm.claude import meeting_pass2 as p2

    fake = FakeGemini(out_tokens=100)
    _fake_env(monkeypatch, tmp_path, fake)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    analyzed = []

    def fake_analyze(ns):
        analyzed.append(ns.video_id)
        ns.result = {"cost_usd": 0.0, "model_used": p2.DEFAULT_MODEL}
        return 0

    monkeypatch.setattr(ae, "run_analyze", fake_analyze)
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)
    # 280 minutes at the lowest rate seen (6 tokens a second) is 100,800 tokens: over the tier whatever the rate
    too_long = ae.PASS2_PRICE_TIER_TOKENS / ae.PASS2_TOKENS_PER_SECOND_LOW / 60 + 1
    meetings = [
        {"video_id": "short", "place": "Athens", "state": "AL", "date": "2026-04-27", "minutes": 30},
        {"video_id": "long", "place": "Athens", "state": "AL", "date": "2026-05-11", "minutes": too_long},
        # 213 minutes (Huntsville) may still fit at a lower rate, so it is transcribed and Pass 2 decides
        {"video_id": "maybe", "place": "Athens", "state": "AL", "date": "2026-05-25", "minutes": 213},
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(_json.dumps(meetings))
    out = tmp_path / "progress.json"
    ns = argparse.Namespace(meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_1", cap_usd=50.0)
    assert ae.run_batch(ns) == 0
    rows = {r["video_id"]: r for r in _json.loads(out.read_text())}
    assert rows["long"]["status"] == "analyze_over_tier" and rows["long"]["over_tier_estimated"] is True
    assert rows["long"]["cost_usd"] == 0.0
    assert len(fake.posts) == 1 + 8  # one 30-minute slice for "short", eight for "maybe", none for "long"
    assert analyzed == ["short", "maybe"]
    assert rows["short"]["status"] == rows["maybe"]["status"] == "passed"
