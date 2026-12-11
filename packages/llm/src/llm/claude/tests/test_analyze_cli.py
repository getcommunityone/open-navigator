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


def _prefix_tokens() -> int:
    from llm.claude import meeting_pass2 as p2

    blocks = p2.build_system_blocks([("data-centers", SLUG, "allow a data center")])
    return min(2_000, sum(len(b["text"]) for b in blocks) // 2)


PREFIX = _prefix_tokens()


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
        if isinstance(r, BaseException):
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


class Killed(BaseException):
    """Stands in for a kill or reboot mid-call: not an Exception, so nothing in the attempt catches it."""


def test_a_kill_during_sonnet_leaves_haiku_and_the_sonnet_worst_case_on_disk(setup):
    # Refutation (cost-cap 1): Claude spend reached disk only through the final report, so a kill mid-escalation
    # left a rerun's cap blind to the paid Haiku call and the Sonnet call that may have been billed.
    from llm.claude import meeting_pass2 as p2

    fake_calls(setup, [BAD, Killed()])
    with pytest.raises(Killed):
        ae.main(setup.args)
    assert not list(setup.dir.glob("*-report.json"))
    haiku = p2.cost_usd(p2.DEFAULT_MODEL, usage())
    sonnet_worst = p2.estimate_usd(p2.ESCALATION_MODEL, 2_000, cache_write_tokens=PREFIX)
    assert ae.spent_on_disk(["v1"]) == pytest.approx(haiku + sonnet_worst, abs=1e-4)


def test_once_the_report_is_saved_its_cost_is_counted_once(setup):
    from llm.claude import meeting_pass2 as p2

    fake_calls(setup, [BAD, GOOD])
    assert ae.main(setup.args) == 0
    assert not list(setup.dir.glob("*-pending.json"))
    expected = p2.cost_usd(p2.DEFAULT_MODEL, usage()) + p2.cost_usd(p2.ESCALATION_MODEL, usage())
    assert ae.spent_on_disk(["v1"]) == pytest.approx(expected, abs=1e-4)


def test_the_paid_call_gets_no_sdk_retries(setup):
    built = []
    setup.mp.setattr(anthropic, "Anthropic", lambda **kw: built.append(kw) or object())
    fake_calls(setup, [GOOD])
    assert ae.main(setup.args) == 0
    assert {"max_retries": 0} in built  # the messages client; only the free token count may retry


def test_an_error_event_mid_stream_is_counted_at_its_worst_case(setup):
    # Refutation (cost-cap 2): the SDK raises an SSE error event on the 200 stream as an APIStatusError.
    from llm.claude import meeting_pass2 as p2

    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    mid = anthropic.InternalServerError(
        "{'type': 'error', 'error': {'type': 'overloaded_error'}}",
        response=httpx.Response(200, request=req),
        body=None,
    )
    fake_calls(setup, [mid, mid])  # a dropped stream is retried once on the same model
    assert ae.main(setup.args) == 3
    a = report(setup)["attempts"][0]
    assert a["cost_estimated"] is True
    assert a["cost_usd"] == p2.estimate_usd(p2.DEFAULT_MODEL, 2_000, cache_write_tokens=PREFIX)


def test_a_refused_status_is_retried_free_and_not_counted(setup):
    from llm.claude import meeting_pass2 as p2

    setup.mp.setattr(ae.time, "sleep", lambda s: None)
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    overloaded = anthropic.InternalServerError(
        "overloaded", response=httpx.Response(529, request=req), body=None
    )
    seen = fake_calls(setup, [overloaded, GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5", "claude-haiku-5-5"]
    assert report(setup)["cost_usd"] == pytest.approx(p2.cost_usd(p2.DEFAULT_MODEL, usage()), abs=1e-5)
    assert ae.spent_on_disk(["v1"]) == pytest.approx(p2.cost_usd(p2.DEFAULT_MODEL, usage()), abs=1e-4)


# --- #3097: retry on transport, cached prefix, always-recorded reasons, Message Batches ---------------------------------


def drop():
    return httpx.RemoteProtocolError("peer closed connection without sending complete message body")


def test_a_dropped_connection_retries_haiku_once_and_never_reaches_sonnet(setup):
    seen = fake_calls(setup, [drop(), GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5", "claude-haiku-5-5"]
    r = report(setup)
    assert r["model_used"] == "claude-haiku-5-5"
    assert [a["kind"] for a in r["attempts"]] == ["first", "retry"]
    assert r["attempts"][0]["retry_reason"] == "network"
    assert r["attempts"][0]["cost_estimated"] is True  # the dropped call is counted at its worst case


def test_a_second_drop_stops_without_a_sonnet_read(setup):
    seen = fake_calls(setup, [drop(), drop()])
    assert ae.main(setup.args) == 1
    assert seen == ["claude-haiku-5-5", "claude-haiku-5-5"]
    r = report(setup)
    assert not r["passed"] and r["attempts"][1]["kind"] == "retry"


def test_unparseable_reply_retries_once_then_passes(setup):
    seen = fake_calls(setup, ["not json at all", GOOD])
    assert ae.main(setup.args) == 0
    assert seen == ["claude-haiku-5-5"] * 2


def test_content_failure_still_escalates_and_the_sonnet_attempt_records_why(setup):
    fake_calls(setup, [BAD, GOOD])
    assert ae.main(setup.args) == 0
    rows = report(setup)["attempts"]
    assert rows[1]["kind"] == "escalation"
    assert rows[1]["escalation_reasons"] == ["summary is required (title and text)"]
    assert rows[1]["problems"] == []  # Sonnet passed, yet the reason it ran is on record


def test_worst_case_counts_a_retry_of_each_model(setup):
    from llm.claude import meeting_pass2 as p2

    one_h = p2.estimate_usd(p2.DEFAULT_MODEL, 2_000, cache_write_tokens=PREFIX)
    one_s = p2.estimate_usd(p2.ESCALATION_MODEL, 2_000, cache_write_tokens=PREFIX)
    assert ae.worst_case_usd(p2.DEFAULT_MODEL, 2_000, PREFIX, escalate=True, retries=1) == pytest.approx(
        2 * one_h + 2 * one_s, abs=1e-4
    )
    # a cap that fits one attempt of each model but not the retries sends nothing
    setup.args[-1] = str(round(one_h + one_s + 0.001, 4))
    seen = fake_calls(setup, [GOOD])
    assert ae.main(setup.args) == 2 and seen == []


def test_the_request_has_a_cached_prefix_and_an_uncached_transcript(setup):
    sent = {}

    class Stream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            u = SimpleNamespace(
                input_tokens=100, cache_read_input_tokens=1_900, cache_creation_input_tokens=0, output_tokens=50
            )
            block = SimpleNamespace(type="text", text=json.dumps(GOOD))
            return SimpleNamespace(content=[block], usage=u, stop_reason="end_turn")

    client = SimpleNamespace(messages=SimpleNamespace(stream=lambda **kw: sent.update(kw) or Stream()))
    setup.mp.setattr(anthropic, "Anthropic", lambda **kw: client)
    assert ae.main(setup.args) == 0
    system = sent["system"]
    assert isinstance(system, list) and system[-1]["cache_control"] == {"type": "ephemeral"}
    assert "Sub-questions" in system[-1]["text"] and SLUG in system[-1]["text"]
    assert "cache_control" not in sent  # no automatic breakpoint after the never-repeated transcript
    assert isinstance(sent["messages"][0]["content"], str)
    a = report(setup)["attempts"][0]
    assert a["cache_read_tokens"] == 1_900 and a["cache_write_tokens"] == 0


def test_cost_prices_cache_reads_and_writes_from_prices_yaml():
    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import ClaudeUsage

    u = ClaudeUsage(
        input_token_count=10_000, cached_input_token_count=3_000, output_token_count=1_000,
        cache_write_token_count=2_000,
    )
    # haiku interactive: plain 5,000 x 0.10, read 3,000 x 0.01, write 2,000 x 0.125, output 1,000 x 0.50 (per 1M)
    assert p2.cost_usd("claude-haiku-5-5", u) == pytest.approx(
        (5_000 * 0.10 + 3_000 * 0.01 + 2_000 * 0.125 + 1_000 * 0.50) / 1e6, abs=1e-5
    )
    assert p2.cost_usd("claude-haiku-5-5", u, "batch") == pytest.approx(
        (5_000 * 0.05 + 3_000 * 0.005 + 2_000 * 0.0625 + 1_000 * 0.25) / 1e6, abs=1e-5
    )
    assert p2.cost_usd("claude-sonnet-5-5", u) == pytest.approx(
        (5_000 * 2.0 + 3_000 * 0.10 + 2_000 * 2.50 + 1_000 * 10.0) / 1e6, abs=1e-5
    )


# Message Batches


class FakeBatches:
    def __init__(self):
        self.created = []
        self.outcomes = {}  # batch id -> {custom_id: result}

    def create(self, *, requests):
        bid = f"msgbatch_{len(self.created) + 1}"
        self.created.append((bid, requests))
        return SimpleNamespace(id=bid)

    def retrieve(self, bid):
        return SimpleNamespace(processing_status="ended")

    def results(self, bid):
        return list(self.outcomes[bid].values())


def ok_result(cid, body, *, read=0, write=0):
    u = SimpleNamespace(input_tokens=100, cache_read_input_tokens=read, cache_creation_input_tokens=write, output_tokens=500)
    msg = SimpleNamespace(
        content=[SimpleNamespace(type="text", text=body if isinstance(body, str) else json.dumps(body))],
        usage=u, stop_reason="end_turn",
    )
    return SimpleNamespace(custom_id=cid, result=SimpleNamespace(type="succeeded", message=msg))


def expired(cid):
    return SimpleNamespace(custom_id=cid, result=SimpleNamespace(type="expired"))


@pytest.fixture
def batch(setup, tmp_path):
    fake = FakeBatches()
    bdir = tmp_path / "batches"
    bdir.mkdir()
    setup.mp.setattr(ae, "_batches_dir", lambda: bdir)
    setup.mp.setattr(anthropic, "Anthropic", lambda **kw: SimpleNamespace(messages=SimpleNamespace(batches=fake)))
    snapped = tmp_path / "transcribe-1-snapped.txt"
    snapped.write_text(TRANSCRIPT)
    vids = tmp_path / "videos.json"
    vids.write_text(json.dumps([{"video_id": "v1", "place": "Athens", "state": "AL", "date": "2026-04-27"}]))
    setup.fake, setup.vids = fake, vids
    return setup


def submit(b, cap="1"):
    return ae.main(["analyze-batch", "--videos", str(b.vids), "--cap-usd", cap])


def collect(b, bid):
    return ae.main(["collect-analyze-batch", "--batch-id", bid])


def test_analyze_batch_sends_the_cached_prefix_and_reserves_the_worst_case(batch):
    from llm.claude import meeting_pass2 as p2

    assert submit(batch) == 0
    _bid, requests = batch.fake.created[0]
    assert len(requests) == 1 and requests[0]["custom_id"] == "v1"
    params = requests[0]["params"]
    assert params["model"] == "claude-haiku-5-5" and params["max_tokens"] == p2.MAX_OUTPUT_TOKENS
    assert params["system"][-1]["cache_control"] == {"type": "ephemeral"} and "stream" not in params
    reserved = p2.estimate_usd(p2.DEFAULT_MODEL, 2_000, "batch", cache_write_tokens=PREFIX)
    assert ae.spent_on_disk(["v1"]) == pytest.approx(reserved, abs=1e-4)


def test_analyze_batch_over_the_cap_sends_nothing(batch):
    assert submit(batch, cap="0.0001") == 2 and batch.fake.created == []


def test_collect_a_good_batch_writes_the_report_and_settles_at_batch_prices(batch):
    from llm.claude import meeting_pass2 as p2

    submit(batch)
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": ok_result("v1", GOOD, read=1_900)}
    assert collect(batch, bid) == 0
    r = report(batch)
    assert r["passed"] and r["batch"] and r["attempts"][0]["cache_read_tokens"] == 1_900
    assert len(batch.fake.created) == 1  # nothing to follow up
    assert not list(batch.dir.glob("*-pending.json"))
    assert r["cost_usd"] < p2.cost_usd(p2.DEFAULT_MODEL, usage(2_000, 500))  # half price and a cache read
    assert ae.spent_on_disk(["v1"]) == pytest.approx(r["cost_usd"], abs=1e-4)


def test_collect_sends_an_expired_request_again_to_haiku_not_sonnet(batch):
    submit(batch)
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": expired("v1")}
    assert collect(batch, bid) == 0
    bid2, requests = batch.fake.created[1]
    assert requests[0]["params"]["model"] == "claude-haiku-5-5"
    batch.fake.outcomes[bid2] = {"v1": ok_result("v1", GOOD)}
    assert collect(batch, bid2) == 0
    r = report(batch)
    assert r["passed"] and [a["kind"] for a in r["attempts"]] == ["first", "retry"]


def test_collect_puts_content_failures_in_a_second_batch_on_sonnet(batch):
    submit(batch)
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": ok_result("v1", BAD)}
    assert collect(batch, bid) == 0
    bid2, requests = batch.fake.created[1]
    assert requests[0]["params"]["model"] == "claude-sonnet-5-5"
    batch.fake.outcomes[bid2] = {"v1": ok_result("v1", GOOD)}
    assert collect(batch, bid2) == 0
    r = report(batch)
    assert r["model_used"] == "claude-sonnet-5-5" and r["passed"]
    assert r["attempts"][1]["escalation_reasons"] == ["summary is required (title and text)"]
    assert not list(batch.dir.glob("*-pending.json"))


def test_an_escalation_that_would_pass_the_cap_is_not_sent(batch):
    from llm.claude import meeting_pass2 as p2

    first = p2.estimate_usd(p2.DEFAULT_MODEL, 2_000, "batch", cache_write_tokens=PREFIX)
    submit(batch, cap=str(first + 0.01))  # room for Haiku, none for a Sonnet follow-up
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": ok_result("v1", BAD)}
    assert collect(batch, bid) == 0
    assert len(batch.fake.created) == 1
    r = report(batch)
    assert r["stopped_at_cap"] and not r["passed"]
    assert ae.spent_on_disk(["v1"]) <= first + 0.01


def test_a_follow_up_batch_counts_the_whole_runs_spend_against_the_cap(batch, tmp_path):
    """Two meetings; v1 already has $0.50 on disk and finishes in stage 1, v2 fails checks and escalates. The Sonnet
    follow-up must be checked against v1's spend too, so the cap holds (review of #3109, blocking 1)."""
    from llm.claude import meeting_pass2 as p2

    for v in ("v1", "v2"):
        (tmp_path / v).mkdir()
        (tmp_path / v / "transcribe-1-snapped.txt").write_text(TRANSCRIPT)
    batch.mp.setattr(ae, "_cache_dir", lambda vid: tmp_path / vid)
    (tmp_path / "v1" / "pass2-old-report.json").write_text(json.dumps({"cost_usd": 0.5}))
    vids = tmp_path / "two.json"
    vids.write_text(json.dumps([{"video_id": v, "place": "A", "state": "AL", "date": "2026-04-27"} for v in ("v1", "v2")]))
    prefix = min(2_000, sum(len(b["text"]) for b in p2.build_system_blocks(ae.tier1_subquestions())) // 2)
    h = p2.estimate_usd(p2.DEFAULT_MODEL, 2_000, "batch", cache_write_tokens=prefix)
    cap = 0.5 + 2 * h + 0.001  # room for both Haiku requests, none for a Sonnet follow-up
    assert ae.main(["analyze-batch", "--videos", str(vids), "--cap-usd", str(cap)]) == 0
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": ok_result("v1", GOOD), "v2": ok_result("v2", BAD)}
    assert collect(batch, bid) == 0
    assert len(batch.fake.created) == 1  # the Sonnet follow-up did not fit under the cap, so none was sent
    assert ae.spent_on_disk(["v1", "v2"]) <= cap


def _two_meetings(batch, tmp_path):
    for v in ("v1", "v2"):
        (tmp_path / v).mkdir()
        (tmp_path / v / "transcribe-1-snapped.txt").write_text(TRANSCRIPT)
    batch.mp.setattr(ae, "_cache_dir", lambda vid: tmp_path / vid)
    vids = tmp_path / "two.json"
    vids.write_text(json.dumps([{"video_id": v, "place": "A", "state": "AL", "date": "2026-04-27"} for v in ("v1", "v2")]))
    assert ae.main(["analyze-batch", "--videos", str(vids), "--cap-usd", "1"]) == 0
    bid = batch.fake.created[0][0]
    batch.fake.outcomes[bid] = {"v1": ok_result("v1", GOOD), "v2": ok_result("v2", BAD)}
    return bid


def _pending(tmp_path):
    return sorted(tmp_path.glob("v*/*-pending.json"))


def test_a_collect_that_dies_on_the_follow_up_create_can_be_run_again(batch, tmp_path):
    """v1 passes and gets its report, v2 escalates; the Sonnet follow-up create drops its connection. A second collect
    finishes the batch: no FileNotFoundError, no second report for v1, v2's Haiku cost counted once, and the dropped
    create's Sonnet reservation recorded (it may have queued, so it is never released) (#3124)."""
    from llm.claude import meeting_pass2 as p2

    bid = _two_meetings(batch, tmp_path)
    create = batch.fake.create

    def drop(*, requests):
        raise anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com/v1/messages/batches"))

    batch.mp.setattr(batch.fake, "create", drop)
    with pytest.raises(anthropic.APIConnectionError):
        collect(batch, bid)
    v1_report = json.loads(next((tmp_path / "v1").glob("*-report.json")).read_text())
    spent_after_crash = ae.spent_on_disk(["v1", "v2"])
    sonnet_worst = p2.estimate_usd("claude-sonnet-5-5", 2_000, "batch", cache_write_tokens=PREFIX)

    batch.mp.setattr(batch.fake, "create", create)
    assert collect(batch, bid) == 0  # the rerun finishes
    assert len(list((tmp_path / "v1").glob("*-report.json"))) == 1  # v1 is not reported twice
    assert len(batch.fake.created) == 2  # the rerun sent the Sonnet follow-up
    bid2, requests = batch.fake.created[1]
    assert [r["custom_id"] for r in requests] == ["v2"] and requests[0]["params"]["model"] == "claude-sonnet-5-5"
    # nothing settled twice: only the new Sonnet reservation was added
    assert ae.spent_on_disk(["v1", "v2"]) == pytest.approx(spent_after_crash + sonnet_worst, abs=1e-4)
    assert collect(batch, bid) == 0  # a third run does nothing more
    assert len(batch.fake.created) == 2

    batch.fake.outcomes[bid2] = {"v2": ok_result("v2", GOOD)}
    assert collect(batch, bid2) == 0
    r2 = json.loads(next((tmp_path / "v2").glob("*-report.json")).read_text())
    assert r2["passed"] and [a["model"] for a in r2["attempts"]] == ["claude-haiku-5-5", "claude-sonnet-5-5"]
    assert r2["unconfirmed_batch_usd"] == pytest.approx(sonnet_worst, abs=1e-5)  # the dropped create, recorded
    assert not _pending(tmp_path)
    assert ae.spent_on_disk(["v1", "v2"]) == pytest.approx(
        v1_report["cost_usd"] + r2["cost_usd"] + r2["unconfirmed_batch_usd"], abs=1e-4
    )
    assert ae.spent_on_disk(["v1", "v2"]) <= 1


def test_a_kill_after_a_report_is_written_does_not_write_a_second_one(batch, tmp_path):
    """Killed between writing v1's report and dropping its reservations: the rerun drops them and writes no second
    report, and the follow-up is sent once (#3124)."""
    bid = _two_meetings(batch, tmp_path)
    clear = ae.PendingRequests.clear

    def killed(self):
        raise Killed

    batch.mp.setattr(ae.PendingRequests, "clear", killed)
    with pytest.raises(Killed):
        collect(batch, bid)
    assert len(list((tmp_path / "v1").glob("*-report.json"))) == 1
    batch.mp.setattr(ae.PendingRequests, "clear", clear)
    assert collect(batch, bid) == 0
    v1 = json.loads(next((tmp_path / "v1").glob("*-report.json")).read_text())
    assert len(list((tmp_path / "v1").glob("*-report.json"))) == 1
    assert not list((tmp_path / "v1").glob("*-pending.json"))
    assert len(batch.fake.created) == 2 and "unconfirmed_batch_usd" not in v1
