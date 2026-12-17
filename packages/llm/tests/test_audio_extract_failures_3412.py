"""Failure classes, key switching and billed-vs-list cost in the meeting-read batch (#3412). No real API call."""

from __future__ import annotations

import argparse
import json
import os
from types import SimpleNamespace

import httpx
import pytest
from llm.gemini import audio_extract as ae
from llm.gemini import failures as fail
from llm.gemini import keys
from llm.usage import calls
from llm.usage.report import summarize_calls

# A failed interaction as saved by a run on 2026-12-12 (steps left out): a server transient, no usage, not billed.
ENDED_UNAVAILABLE = {
    "id": "v1_abc",
    "status": "failed",
    "created": "2026-12-12T22:59:16Z",
    "updated": "2026-12-12T22:59:16Z",
    "errors": [
        {
            "message": "There was a problem processing your request. You will only be charged for tokens successfully generated.",
            "code": "UNAVAILABLE",
        }
    ],
    "object": "interaction",
    "model": "gemini-3.1-flash-lite",
}
DAILY_429 = json.dumps(
    {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, "
            "limit: 500, quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier",
        }
    }
)
MINUTE_429 = json.dumps(
    {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, "
            "quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier. Please retry in 20s",
        }
    }
)


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_KEY_STATE_FILE", str(tmp_path / "key_state.json"))
    monkeypatch.setenv("LLM_USAGE_LOG_DIR", str(tmp_path / "usage"))
    # Every numbered key, not only 1..10: a key past 10 stays in the pool and a failed
    # assertion would print its value (#3592, #4093).
    for name in list(os.environ):
        if name.startswith(("GEMINI_API_KEY", "GEMINI_KEY_TIER")):
            monkeypatch.delenv(name, raising=False)
    keys.reset_for_tests()
    yield
    keys.reset_for_tests()


def test_classes_from_the_saved_failed_interaction_and_http_errors():
    assert fail.classify_ended(ENDED_UNAVAILABLE) == fail.UNAVAILABLE
    assert fail.classify_ended({"status": "completed"}) is None
    assert (
        fail.classify_ended(
            {"status": "failed", "errors": [{"code": "INVALID_ARGUMENT"}]}
        )
        == fail.REFUSED
    )
    assert fail.classify_http(429, DAILY_429) == fail.FREE_DAILY_QUOTA
    assert fail.classify_http(429, MINUTE_429) == fail.PER_MINUTE_QUOTA
    assert fail.classify_http(503, "{}") == fail.UNAVAILABLE
    assert (
        fail.classify_http(400, '{"error": {"status": "INVALID_ARGUMENT"}}')
        == fail.REFUSED
    )
    assert fail.classify_http(402, "prepayment credits are depleted") == fail.REFUSED
    assert ae.InteractionEnded(ENDED_UNAVAILABLE, 1).failure_class == fail.UNAVAILABLE


def test_billed_is_zero_on_a_free_key_and_list_on_a_paid_one(monkeypatch):
    monkeypatch.setenv("GEMINI_KEY_TIER_8", "free")
    assert fail.tier_of("GEMINI_API_KEY_8") == "free"
    assert fail.tier_of("GEMINI_API_KEY_2") == "paid"
    assert fail.billed_usd(1.5, "free") == 0.0
    assert fail.billed_usd(1.5, "paid") == 1.5
    assert fail.billed_usd(None, "free") is None


# --- a scripted Interactions API ------------------------------------------------------------------------------------


class Scripted:
    """POST answers and poll outcomes come from lists: ``("http", status, body)``, ``"ok"`` / ``"failed"``."""

    def __init__(self, posts=(), polls=()):
        self.post_script = list(posts)
        self.poll_script = list(polls)
        self.keys_used = []
        self.sleeps = []

    def http(self, method, url, *, tries=4, before_retry=None, **kw):
        self.keys_used.append(kw["headers"]["x-goog-api-key"])
        step = self.post_script.pop(0) if self.post_script else "ok"
        if step == "ok":
            return httpx.Response(
                200,
                json={
                    "id": f"i{len(self.keys_used)}",
                    "status": "in_progress",
                    "body": kw["json"],
                },
            )
        _, status, body = step
        return httpx.Response(status, text=body)

    def poll(self, first, key, trace, **kw):
        step = self.poll_script.pop(0) if self.poll_script else "ok"
        if step == "failed":
            raise ae.InteractionEnded({**ENDED_UNAVAILABLE, "id": first["id"]}, 3)
        return {
            "id": first["id"],
            "status": "completed",
            "usage": {
                "total_input_tokens": 50_000,
                "input_tokens_by_modality": [{"modality": "audio", "tokens": 50_000}],
                "total_output_tokens": 9_000,
                "total_thought_tokens": 0,
            },
            "steps": [
                {
                    "type": "model_output",
                    "content": [
                        {"type": "text", "text": "00:05 | S1 | official | - | Hi."}
                    ],
                }
            ],
        }


def _setup(monkeypatch, tmp_path, script, env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(
        ae,
        "_cache_dir",
        lambda vid: (tmp_path / vid).mkdir(exist_ok=True) or tmp_path / vid,
    )
    monkeypatch.setattr(
        ae, "_api_keys", lambda: [(k.name, k.value) for k in keys.ordered_keys()]
    )
    monkeypatch.setattr(ae, "_http", script.http)
    monkeypatch.setattr(ae, "_poll", script.poll)
    monkeypatch.setattr(ae.time, "sleep", lambda s: script.sleeps.append(s))


def _ns(key="GEMINI_API_KEY_8", minutes=30, cap=10.0, **extra):
    return argparse.Namespace(
        video_id="v1",
        minutes=minutes,
        slice_minutes=30,
        place="Athens",
        state="AL",
        date="2026-04-27",
        roster=[],
        key=key,
        cap_usd=cap,
        spent_before_usd=0.0,
        **extra,
    )


FREE8 = {"GEMINI_API_KEY_8": "k8", "GEMINI_KEY_TIER_8": "free"}


def test_unavailable_is_retried_with_backoff_then_the_slice_is_read(
    tmp_path, monkeypatch
):
    script = Scripted(polls=["failed", "failed", "ok"])
    _setup(monkeypatch, tmp_path, script, FREE8)
    ns = _ns()
    assert ae.run_transcribe(ns) == 0
    assert len(script.keys_used) == 3
    assert script.sleeps == [10, 30]
    assert (
        ns.result["complete"]
        and ns.result["billed_usd"] == 0.0
        and ns.result["list_usd"] > 0
    )
    assert ns.result["cost_usd"] == ns.result["list_usd"]  # the alias
    assert ns.unconfirmed_usd == 0


def test_unavailable_four_times_gives_up_with_its_class(tmp_path, monkeypatch):
    script = Scripted(polls=["failed"] * 4)
    _setup(monkeypatch, tmp_path, script, FREE8)
    ns = _ns()
    with pytest.raises(ae.InteractionEnded) as err:
        ae.run_transcribe(ns)
    assert err.value.failure_class == fail.UNAVAILABLE
    assert len(script.keys_used) == 4 and script.sleeps == [10, 30, 90]
    assert ns.failure_class == fail.UNAVAILABLE


def test_per_minute_quota_waits_and_retries_the_same_key(tmp_path, monkeypatch):
    script = Scripted(posts=[("http", 429, MINUTE_429)])
    _setup(monkeypatch, tmp_path, script, FREE8)
    ns = _ns()
    assert ae.run_transcribe(ns) == 0
    assert script.keys_used == ["k8", "k8"] and script.sleeps == [
        ae.MINUTE_WAIT_SECONDS
    ]


def test_free_daily_quota_switches_to_the_next_free_key(tmp_path, monkeypatch):
    env = {
        **FREE8,
        "GEMINI_API_KEY_9": "k9",
        "GEMINI_KEY_TIER_9": "free",
        "GEMINI_API_KEY_1": "k1",
    }
    script = Scripted(posts=[("http", 429, DAILY_429)])
    _setup(monkeypatch, tmp_path, script, env)
    ns = _ns()
    assert ae.run_transcribe(ns) == 0
    assert script.keys_used == ["k8", "k9"]  # never the untagged (paid) key 1
    assert (
        ns.result["api_key_name"] == "GEMINI_API_KEY_9"
        and ns.result["api_key_tier"] == "free"
    )
    assert ns.result["billed_usd"] == 0.0
    assert "GEMINI_API_KEY_8" in keys.set_aside()
    saved = json.loads(next(tmp_path.glob("v1/transcribe-*-raw.json")).read_text())
    assert saved["api_key_tier"] == "free"


def test_no_free_key_left_stops_with_the_reset_time(tmp_path, monkeypatch):
    script = Scripted(posts=[("http", 429, DAILY_429)])
    _setup(monkeypatch, tmp_path, script, {**FREE8, "GEMINI_API_KEY_1": "k1"})
    ns = _ns()
    assert ae.run_transcribe(ns) == 5
    assert script.keys_used == ["k8"]  # the paid key was not touched
    assert ns.failure_class == fail.FREE_DAILY_QUOTA
    assert ns.stop_message.startswith("free quota used; resumes after ")


def test_allow_paid_keys_goes_on_with_the_paid_key_and_bills_list_price(
    tmp_path, monkeypatch
):
    script = Scripted(posts=[("http", 429, DAILY_429)])
    _setup(monkeypatch, tmp_path, script, {**FREE8, "GEMINI_API_KEY_1": "k1"})
    ns = _ns(allow_paid_keys=True)
    assert ae.run_transcribe(ns) == 0
    assert script.keys_used == ["k8", "k1"]
    assert ns.result["api_key_tier"] == "paid"
    assert ns.result["billed_usd"] == ns.result["list_usd"] > 0


def test_the_cap_counts_billed_dollars_only(tmp_path, monkeypatch):
    tiny = 0.001  # far under one slice's worst case at list price
    script = Scripted()
    _setup(monkeypatch, tmp_path, script, FREE8)
    ns = _ns(cap=tiny)
    assert (
        ae.run_transcribe(ns) == 0 and ns.result["list_usd"] > tiny
    )  # free key: the cap is not touched
    script = Scripted()
    _setup(monkeypatch, tmp_path / "p", script, {"GEMINI_API_KEY_1": "k1"})
    (tmp_path / "p").mkdir()
    ns = _ns(key="GEMINI_API_KEY_1", cap=tiny)
    assert (
        ae.run_transcribe(ns) == 4 and script.keys_used == []
    )  # paid key: stops before sending


def test_free_requests_are_bounded_by_their_own_cap(tmp_path, monkeypatch):
    script = Scripted()
    _setup(monkeypatch, tmp_path, script, FREE8)
    ns = _ns(minutes=90, cap_free_requests=2)
    assert ae.run_transcribe(ns) == 5
    assert len(script.keys_used) == 2 and ns.free_requests == 2
    assert "free-request cap" in ns.stop_message


def test_a_missing_key_is_no_key_before_any_request(tmp_path, monkeypatch):
    script = Scripted()
    _setup(monkeypatch, tmp_path, script, {})
    ns = _ns()
    assert (
        ae.run_transcribe(ns) == 2
        and ns.failure_class == fail.NO_KEY
        and script.keys_used == []
    )


# --- the batch ------------------------------------------------------------------------------------------------------


def _batch(tmp_path, monkeypatch, script, env, **extra):
    from llm.claude import meeting_pass2 as p2

    _setup(monkeypatch, tmp_path, script, env)
    monkeypatch.setattr(ae, "run_compare", lambda ns: 0)
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.0)

    def fake_analyze(ns):
        ns.result = {"cost_usd": 0.05, "model_used": p2.DEFAULT_MODEL}
        return 0

    monkeypatch.setattr(ae, "run_analyze", fake_analyze)
    meetings = [
        {
            "video_id": f"m{i}",
            "place": "Athens",
            "state": "AL",
            "date": "2026-04-27",
            "minutes": 30,
        }
        for i in range(3)
    ]
    mpath = tmp_path / "meetings.json"
    mpath.write_text(json.dumps(meetings))
    out = tmp_path / "progress.json"
    ns = argparse.Namespace(
        meetings=str(mpath), out=str(out), key="GEMINI_API_KEY_8", cap_usd=10.0, **extra
    )
    return ns, out


def _summary(printed: str) -> dict:
    """The batch's own JSON summary: the last object printed (each transcribe prints its result first)."""
    return json.loads(printed[printed.rindex('{\n "meetings"') :])


def test_batch_with_no_key_stops_before_any_meeting_is_marked_failed(
    tmp_path, monkeypatch
):
    script = Scripted()
    ns, out = _batch(tmp_path, monkeypatch, script, {})
    assert ae.run_batch(ns) == 2
    assert not out.exists() and script.keys_used == []


def test_batch_rows_carry_tier_billed_and_list_and_claude_is_billed(
    tmp_path, monkeypatch, capsys
):
    script = Scripted()
    ns, out = _batch(tmp_path, monkeypatch, script, FREE8)
    assert ae.run_batch(ns) == 0
    rows = json.loads(out.read_text())
    assert [r["status"] for r in rows] == ["passed"] * 3
    r = rows[0]
    assert (r["api_key_name"], r["api_key_tier"]) == ("GEMINI_API_KEY_8", "free")
    assert r["billed_usd"] == pytest.approx(0.05)  # only the Claude pass is billed
    assert (
        r["list_usd"] == pytest.approx(r["billed_usd"] + (r["list_usd"] - 0.05))
        and r["list_usd"] > 0.05
    )
    assert r["cost_usd"] == r["list_usd"]
    summary = _summary(capsys.readouterr().out)
    assert (
        summary["billed_usd"] == pytest.approx(0.15)
        and summary["list_usd"] > summary["billed_usd"]
    )
    assert summary["free_requests"] == 3


def test_batch_stops_on_the_free_cap_without_marking_the_meeting_failed(
    tmp_path, monkeypatch, capsys
):
    script = Scripted(posts=["ok", ("http", 429, DAILY_429)])
    ns, out = _batch(tmp_path, monkeypatch, script, FREE8)
    assert ae.run_batch(ns) == 3
    rows = json.loads(out.read_text())
    assert [r["status"] for r in rows] == [
        "passed"
    ]  # m1 is not recorded as failed: a rerun reads it
    summary = _summary(capsys.readouterr().out)
    assert summary["stopped"].startswith("free quota used; resumes after ")


def test_batch_marks_an_unavailable_meeting_with_its_class(tmp_path, monkeypatch):
    script = Scripted(polls=["failed"] * 4)
    ns, out = _batch(tmp_path, monkeypatch, script, FREE8)
    assert ae.run_batch(ns) == 0
    rows = json.loads(out.read_text())
    assert (
        rows[0]["status"] == "transcribe_failed_9"
        and rows[0]["failure_class"] == fail.UNAVAILABLE
    )
    assert rows[1]["status"] == "passed"


def test_batch_cli_flags():
    import sys

    argv = [
        "batch",
        "--meetings",
        "m.json",
        "--out",
        "o.json",
        "--cap-usd",
        "1",
        "--allow-paid-keys",
        "--cap-free-requests",
        "7",
    ]
    seen = {}
    orig = ae.run_batch
    try:
        ae.run_batch = lambda ns: seen.update(vars(ns)) or 0
        assert ae.main(argv) == 0
    finally:
        ae.run_batch = orig
    assert seen["allow_paid_keys"] is True and seen["cap_free_requests"] == 7
    assert sys.modules  # keep the import used


# --- usage rows and the report ----------------------------------------------------------------------------------------


def test_llm_call_rows_carry_list_and_billed_by_tier():
    usage = calls.LLMCallUsage(input_token_count=10_000, output_token_count=1_000)
    free = calls.record_llm_call(
        provider="gemini",
        model=ae.MODEL,
        usage=usage,
        is_ok=True,
        api_key_name="GEMINI_API_KEY_8",
        api_key_tier="free",
    )
    paid = calls.record_llm_call(
        provider="gemini",
        model=ae.MODEL,
        usage=usage,
        is_ok=True,
        api_key_name="GEMINI_API_KEY_1",
        api_key_tier="paid",
    )
    claude = calls.record_llm_call(
        provider="anthropic",
        model="claude-haiku-5-5",
        usage=usage,
        is_ok=True,
        list_usd=0.02,
    )
    assert (
        free["billed_usd"] == 0.0
        and free["list_usd"]
        and free["list_usd"] == paid["list_usd"] == paid["billed_usd"]
    )
    assert claude["billed_usd"] == claude["list_usd"] == 0.02


def test_report_shows_billed_and_list_side_by_side():
    from llm.usage.prices import load_prices

    rows = [
        {
            "called_at": "2026-12-12T01:00:00+00:00",
            "model": ae.MODEL,
            "provider": "gemini",
            "is_ok": True,
            "input_token_count": 1_000_000,
            "output_token_count": 0,
            "api_key_tier": "free",
            "billed_usd": 0.0,
        },
        {
            "called_at": "2026-12-12T02:00:00+00:00",
            "model": ae.MODEL,
            "provider": "gemini",
            "is_ok": True,
            "input_token_count": 1_000_000,
            "output_token_count": 0,
            "api_key_tier": "paid",
        },
    ]
    (out,) = summarize_calls(rows, load_prices())
    assert out["free_call_count"] == 1 and out["cost_usd"] > 0
    assert out["billed_usd"] == pytest.approx(out["cost_usd"] / 2)
    assert SimpleNamespace  # keep the import used


def test_the_cli_loads_a_key_from_dotenv(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("GEMINI_API_KEY_5=from-dotenv\nGEMINI_KEY_TIER_5=free\n")
    monkeypatch.delenv("LLM_SKIP_DOTENV")
    monkeypatch.delenv("GEMINI_API_KEY_5", raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("llm.usage.calls._main_checkout_root", lambda root: tmp_path)
    monkeypatch.setattr(ae, "run_batch", lambda ns: 0)
    argv = ["batch", "--meetings", "m.json", "--out", "o.json", "--cap-usd", "1"]
    try:
        assert ae.main(argv) == 0
        loaded = list(keys.ordered_keys())
        assert [(k.name, k.tier) for k in loaded] == [("GEMINI_API_KEY_5", "free")]
        # The value is checked without putting it in the assertion text (#4093).
        if not loaded or loaded[0].value != "from-dotenv":
            raise AssertionError("dotenv key value did not match; value omitted")
    finally:
        for name in ("GEMINI_API_KEY_5", "GEMINI_KEY_TIER_5"):
            os.environ.pop(name, None)


def test_batch_leaves_out_a_meeting_with_no_length(tmp_path, monkeypatch):
    """#3442: a list row with no minutes is skipped with a reason, not a TypeError, and no request is made."""
    script = Scripted()
    ns, out = _batch(tmp_path, monkeypatch, script, FREE8)
    from pathlib import Path

    mpath = Path(ns.meetings)
    meetings = json.loads(mpath.read_text())
    meetings[0]["minutes"] = None
    mpath.write_text(json.dumps(meetings))
    assert ae.run_batch(ns) == 0
    rows = json.loads(out.read_text())
    assert [r["status"] for r in rows] == ["skipped_no_length", "passed", "passed"]

def test_batch_sets_an_over_tier_meeting_aside_and_goes_on(tmp_path, monkeypatch, capsys):
    """#3443: one transcript over the 100,000-token tier no longer stops the batch, and a rerun skips it."""
    script = Scripted()
    ns, out = _batch(tmp_path, monkeypatch, script, FREE8)
    from llm.claude import meeting_pass2 as p2

    calls = []

    def fake_analyze(a_ns):
        calls.append(a_ns.transcript)
        if len(calls) == 2:
            a_ns.result = {}
            return ae.OVER_PRICE_TIER
        a_ns.result = {"cost_usd": 0.05, "model_used": p2.DEFAULT_MODEL}
        return 0

    monkeypatch.setattr(ae, "run_analyze", fake_analyze)
    assert ae.run_batch(ns) == 0
    rows = json.loads(out.read_text())
    assert [r["status"] for r in rows] == ["passed", "analyze_over_tier", "passed"]
    assert [d["video_id"] for d in _summary(capsys.readouterr().out)["over_price_tier"]] == ["m1"]
    calls.clear()
    assert ae.run_batch(ns) == 0
    assert calls == []  # nothing is read again, the over-tier meeting included


def test_analyze_status_names_the_over_tier_code():
    assert ae.analyze_status(ae.OVER_PRICE_TIER) == "analyze_over_tier"
    assert ae.analyze_status(2) == "analyze_stopped_2"
    assert ae.analyze_status(0) == "passed"
