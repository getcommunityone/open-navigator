"""Offline tests of ``audio_extract analyze`` (#3042) with a fake Claude: exit codes, saved replies, escalation."""

import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from llm.claude import text_client
from llm.gemini import audio_extract as ae

TRANSCRIPT = "\n".join(  # noqa: FLY002 - one line per turn reads better
    [
        "5 | s1:S1 | official | Mayor Marks | We'll call the meeting to order.",
        "120 | s1:S2 | public | Etter | I am against this data center because of the noise and the water use.",
        "300 | s1:S1 | official | Mayor Marks | All in favor of Resolution 2026-14? Motion carries five to one.",
    ]
)
SLUG = "data-centers.p1-allow"
GOOD = {
    "summary": {
        "title": "Council passes data center resolution",
        "text": "Passed 5-1.",
        "stated_outcomes": [{"item_id": "I1", "outcome": "passed"}],
    },
    "items": [{"item_id": "I1", "turn_id": "T3", "title": "Resolution 2026-14"}],
    "votes": [
        {"item_id": "I1", "turn_id": "T3", "ayes": 5, "nays": 1, "result": "passed"}
    ],
    "sides": [
        {
            "proposition_slug": SLUG,
            "speaker_label": "s1:S2",
            "side": "against",
            "turn_id": "T2",
            "quote": "I am against this data center because of the noise",
        }
    ],
}
BAD = {**GOOD, "summary": {"title": "", "text": ""}}


def usage(i=30_000, o=3_000):
    from llm.usage.calls import LLMCallUsage

    return LLMCallUsage(input_token_count=i, output_token_count=o)


def api_error():
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.BadRequestError(
        "Your credit balance is too low",
        response=httpx.Response(400, request=req),
        body=None,
    )


@pytest.fixture
def setup(tmp_path, monkeypatch):
    t = tmp_path / "t.txt"
    t.write_text(TRANSCRIPT)
    monkeypatch.setattr(ae, "_cache_dir", lambda vid: tmp_path)
    monkeypatch.setattr(
        ae,
        "tier1_subquestions",
        lambda: [("data-centers", SLUG, "allow a data center")],
    )
    monkeypatch.setattr(anthropic, "Anthropic", lambda **kw: object())
    monkeypatch.setattr(text_client, "guard_prompt_length", lambda *a, **k: 2_000)
    calls = []
    monkeypatch.setattr(
        "llm.usage.calls.record_llm_call", lambda **kw: calls.append(kw)
    )
    args = [
        "analyze",
        "--video-id",
        "v1",
        "--transcript",
        str(t),
        "--place",
        "Athens",
        "--state",
        "AL",
        "--date",
        "2026-04-27",
        "--cap-usd",
        "1",
    ]
    return SimpleNamespace(dir=tmp_path, args=args, calls=calls, mp=monkeypatch)


def fake_calls(setup, replies):
    seen = []

    def call(*, model, **kw):
        seen.append(model)
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return text_client.ClaudeAnalysisResult(
            text=json.dumps(r), usage=usage(), stop_reason="end_turn"
        )

    setup.mp.setattr(text_client, "call_claude_analysis", call)
    return seen


def report(setup):
    return json.loads(next(setup.dir.glob("*-report.json")).read_text())


def test_good_haiku_answer_passes(setup):
    seen = fake_calls(setup, [GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5"]
    r = report(setup)
    assert (
        r["passed"] and r["outcomes"] == {"I1": "passed"} and len(r["sides_kept"]) == 1
    )
    assert len(setup.calls) == 1 and setup.calls[0]["stage"] == "transcript_analysis"


def test_failed_checks_escalate_to_sonnet_once(setup):
    seen = fake_calls(setup, [BAD, GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert report(setup)["model_used"] == "claude-sonnet-5-5"


def test_both_fail_exits_1(setup):
    fake_calls(setup, [BAD, BAD])
    assert ae.main(setup.args) == 1


def test_api_error_on_first_call_sends_nothing_more(setup):
    seen = fake_calls(setup, [api_error()])
    assert ae.main(setup.args) == 2
    assert seen == ["claude-haiku-5-5"]


def test_api_error_on_escalation_keeps_the_paid_haiku_reply(setup):
    fake_calls(setup, [BAD, api_error()])
    assert ae.main(setup.args) == 3
    replies = list(setup.dir.glob("*claude-haiku-5-5-reply.txt"))
    assert (
        len(replies) == 1
        and json.loads(replies[0].read_text())["summary"]["title"] == ""
    )
    assert report(setup)["attempts"][1]["error"].startswith("BadRequestError")


def test_over_the_cap_sends_nothing(setup):
    seen = fake_calls(setup, [GOOD])
    setup.args[-1] = "0.001"
    assert ae.main(setup.args) == 2 and seen == []


def test_refused_count_sends_nothing(setup):
    def refuse(*a, **k):
        raise api_error()

    setup.mp.setattr(text_client, "guard_prompt_length", refuse)
    seen = fake_calls(setup, [GOOD])
    assert ae.main(setup.args) == 2 and seen == []


def test_a_result_against_its_tally_escalates_to_sonnet(setup):
    # Review finding 4: Haiku says passed on a 2-5 count; the code check catches it and Sonnet re-reads the meeting.
    wrong = {**GOOD, "votes": [{"item_id": "I1", "turn_id": "T3", "ayes": 2, "nays": 5, "result": "passed"}],
             "summary": {**GOOD["summary"], "stated_outcomes": []}}
    seen = fake_calls(setup, [wrong, GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    r = report(setup)
    assert "contradicts the tally 2-5" in r["attempts"][0]["escalation_reasons"][0]
    assert r["outcomes"] == {"I1": "passed"} and r["outcome_notes"] == []
