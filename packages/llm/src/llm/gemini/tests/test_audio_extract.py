"""Offline tests for the Gemini audio pass helpers (#3042): offsets are added in code, turns snap to captions."""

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
        analyzed.append(ns.cap_usd)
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
    # Claude is handed only what the real spend left (the first meeting's four slices)
    assert analyzed == [pytest.approx(cap - ae.spent_on_disk(["m0"]), abs=1e-4)]
