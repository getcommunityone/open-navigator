"""Offline tests of the Haiku caption screen (#3140) with a fake Claude: quotes checked, decisions, cap, caching."""

import json
from types import SimpleNamespace

import pytest
from llm.claude import topic_screen as ts
from llm.gemini import audio_extract as ae

CUES = [
    (0.0, "good evening and welcome to the regular meeting of the city council"),
    (
        40.0,
        "the next item is a rezoning request for a proposed data center on county road nine",
    ),
    (75.0, "we have three residents signed up to speak about the data center"),
    (120.0, "motion to approve second all in favor aye the motion carries"),
]


class Usage:
    input_tokens = 3000
    output_tokens = 120
    cache_read_input_tokens = 0
    cache_creation_input_tokens = 2000


def fake_client(replies, tokens=3000):
    sent = []

    class Stream:
        def __init__(self, text):
            self.text = text

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text=self.text)],
                usage=Usage(),
                stop_reason="end_turn",
            )

    def stream(**kw):
        sent.append(kw)
        return Stream(replies[min(len(sent) - 1, len(replies) - 1)])

    msgs = SimpleNamespace(
        stream=stream, count_tokens=lambda **kw: SimpleNamespace(input_tokens=tokens)
    )
    return SimpleNamespace(messages=msgs, sent=sent)


@pytest.fixture
def env(tmp_path, monkeypatch):
    def cache_dir(vid):
        d = tmp_path / vid
        d.mkdir(exist_ok=True)
        return d

    monkeypatch.setattr(ae, "_cache_dir", cache_dir)
    monkeypatch.setattr("llm.usage.calls.record_llm_call", lambda **kw: {})
    return tmp_path


def run_one(client, **kw):
    args = {"model": ts.DEFAULT_MODEL, "cap_usd": 1.0, "spent_usd": 0.0}
    args.update(kw)
    return ts.screen_meeting("vid1", CUES, client=client, count_client=client, **args)


def yes(quote="rezoning request for a proposed data center", t="0:40"):
    return json.dumps(
        {
            "topics": [
                {
                    "topic_id": "data-centers",
                    "kind": "vote",
                    "t": t,
                    "quote": quote,
                }
            ]
        }
    )


def test_a_verified_quote_reads_and_t_sec_comes_from_the_captions(env):
    row = run_one(fake_client([yes(t="9:99")]))
    assert row["decision"] == "read"
    assert row["topics"] == [
        {
            "topic_id": "data-centers",
            "kind": "vote",
            "quote": "rezoning request for a proposed data center",
            "t_sec": 40,
        }
    ]
    assert row["cost_usd"] > 0 and row["model"] == "claude-haiku-5-5"


def test_no_topics_skips(env):
    assert run_one(fake_client(['{"topics": []}']))["decision"] == "skip"


def test_an_invented_quote_is_not_kept_but_still_reads(env):
    row = run_one(
        fake_client([yes(quote="the council voted to ban all data centers forever")])
    )
    assert row["decision"] == "read" and row["topics"] == [] and row["unverified"]


def test_unknown_topic_still_reads(env):
    reply = json.dumps(
        {
            "topics": [
                {
                    "topic_id": "pickleball",
                    "kind": "vote",
                    "t": "0:40",
                    "quote": "the next item is a rezoning request",
                }
            ]
        }
    )
    row = run_one(fake_client([reply]))
    assert row["decision"] == "read" and row["topics"] == []
    assert row["unverified"][0]["topic_id"] == "pickleball"


def test_no_captions_reads_without_a_call():
    row = ts.screen_meeting(
        "v", [], client=None, count_client=None, model="m", cap_usd=1, spent_usd=0
    )
    assert row["decision"] == "read" and row["cost_usd"] == 0 and row["topics"] == []


def test_unparseable_reply_is_retried_once_then_reads(env):
    client = fake_client(["not json"])
    row = run_one(client)
    assert row["decision"] == "read" and len(client.sent) == 2


def test_cap_stops_before_the_call(env):
    client = fake_client([yes()])
    with pytest.raises(ts.CapReached):
        run_one(client, cap_usd=0.0001)
    assert client.sent == []


def test_instructions_are_a_cached_prefix_and_the_captions_are_not(env):
    client = fake_client([yes()])
    run_one(client)
    sent = client.sent[0]
    assert sent["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert "cache_control" not in sent and "[0:40]" in sent["messages"][0]["content"]


def test_a_rerun_reuses_the_saved_row_and_pays_nothing(env):
    client = fake_client([yes()])
    first = run_one(client)
    again = run_one(client)
    assert (
        len(client.sent) == 1
        and again["cost_usd"] == 0
        and again["decision"] == first["decision"]
    )


def test_pending_file_is_cleared_after_the_row_is_saved(env):
    run_one(fake_client([yes()]))
    assert not list(env.glob("*/*-pending.json"))


def test_cli_writes_rows_and_stops_at_the_cap(env, tmp_path):
    meetings = tmp_path / "m.json"
    meetings.write_text(json.dumps([{"video_id": "a"}, "b"]))
    out = tmp_path / "out.json"
    ns = SimpleNamespace(
        meetings=str(meetings),
        out=str(out),
        cap_usd=1.0,
        model=ts.DEFAULT_MODEL,
        effort="low",
    )
    client = fake_client(['{"topics": []}'])
    assert (
        ts.run(
            ns, client=client, count_client=client, cues_by_video={"a": CUES, "b": CUES}
        )
        == 0
    )
    assert [r["video_id"] for r in json.loads(out.read_text())] == ["a", "b"]


def test_caption_lines_group_by_thirty_seconds_and_stamp_them():
    text = ts.render_captions(ts.caption_lines(CUES))
    assert (
        text.splitlines()[0].startswith("[0:00] good evening")
        and "[2:00] motion" in text
    )


def test_parse_stamp():
    assert (
        ts.parse_stamp("1:02:03") == 3723
        and ts.parse_stamp("[12:34]") == 754
        and ts.parse_stamp("x") is None
    )


# --- Review fixes (PR #3142) ------------------------------------------------------------------------------------------


class NoUsage:
    input_tokens = None
    output_tokens = None


def test_a_reply_with_no_usage_is_counted_at_its_worst_case(env):
    client = fake_client(['{"topics": []}'])
    real_stream = client.messages.stream

    def stream(**kw):
        s = real_stream(**kw)
        msg = s.get_final_message()
        msg.usage = NoUsage()
        s.get_final_message = lambda: msg
        return s

    client.messages.stream = stream
    row = run_one(client)
    from llm.claude import meeting_pass2 as p2

    worst_one = p2.estimate_usd(
        ts.DEFAULT_MODEL,
        3000,
        output_tokens=ts.MAX_OUTPUT_TOKENS,
        cache_write_tokens=min(3000, len(ts.build_system()) // 2),
    )
    assert row["cost_usd"] == pytest.approx(worst_one) and row["cost_usd"] > 0


def refusing_client(status=529):
    import anthropic
    import httpx

    client = fake_client(['{"topics": []}'])

    def stream(**kw):
        client.sent.append(kw)
        req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
        raise anthropic.APIStatusError(
            "overloaded", response=httpx.Response(status, request=req), body=None
        )

    client.messages.stream = stream
    return client


def test_a_refused_call_reads_is_free_and_is_not_saved(env, monkeypatch):
    monkeypatch.setattr(ae, "CLAUDE_RETRY_WAIT_S", 0)
    client = refusing_client()
    row = run_one(client)
    assert row["decision"] == "read" and row["cost_usd"] == 0 and row["note"]
    assert len(client.sent) == 1 + ae.CLAUDE_RETRIES
    assert not list(env.glob("*/*-row.json")) and not list(env.glob("*/*-pending.json"))
    # a rerun screens it instead of reusing the `read`
    again = run_one(fake_client(['{"topics": []}']))
    assert again["decision"] == "skip"


def test_a_failed_call_whose_text_parses_still_reads(env):
    from llm.claude.text_client import ClaudeTruncatedError

    client = fake_client(['{"topics": []}'])
    real_stream = client.messages.stream

    def stream(**kw):
        s = real_stream(**kw)
        msg = s.get_final_message()
        msg.stop_reason = "max_tokens"
        s.get_final_message = lambda: msg
        return s

    client.messages.stream = stream
    assert ClaudeTruncatedError  # the client raises it on max_tokens
    row = run_one(client)
    assert row["decision"] == "read" and row["note"] and row["cost_usd"] > 0


def test_cap_counts_saved_rows_and_leftover_reservations(env, tmp_path):
    vid_dir = ae._cache_dir("a")
    (vid_dir / f"{ts.PROMPT_VERSION}-{ts.DEFAULT_MODEL}-row.json").write_text(
        json.dumps({"video_id": "a", "decision": "read", "topics": [], "cost_usd": 0.3})
    )
    stale = ae._cache_dir("b") / f"{ts.PROMPT_VERSION}-20261210T000000Z-pending.json"
    stale.write_text(
        json.dumps({"worst_usd_per_request": 0.2, "requests": 1, "paid_usd": 0.1})
    )
    assert ts.spent_on_disk(["a", "b"], ts.DEFAULT_MODEL) == pytest.approx(0.6)

    meetings = tmp_path / "m.json"
    meetings.write_text(json.dumps(["a", "b"]))
    ns = SimpleNamespace(
        meetings=str(meetings),
        out=str(tmp_path / "out.json"),
        cap_usd=0.6,
        model=ts.DEFAULT_MODEL,
        effort="low",
    )
    client = fake_client(['{"topics": []}'])
    code = ts.run(
        ns, client=client, count_client=client, cues_by_video={"a": CUES, "b": CUES}
    )
    # "a" is reused for free; "b" would pass the cap with $0.60 already on disk, so nothing is sent
    assert code == 2 and client.sent == []


def test_an_unreadable_reservation_stops_the_run(env):
    (ae._cache_dir("a") / f"{ts.PROMPT_VERSION}-x-pending.json").write_text("{not json")
    with pytest.raises(RuntimeError, match="unreadable pending"):
        ts.spent_on_disk(["a"], ts.DEFAULT_MODEL)


# --- v2 (#3212): a public side or a yes/no vote, each backed by a found quote -------------------------------------


def test_v2_asks_for_a_public_side_or_a_vote_not_substance():
    system = ts.build_system()
    assert ts.PROMPT_VERSION == "topic-screen-v2"
    assert ts.ASKED_KINDS == ("public_side", "vote")
    assert "public_side" in system and "yes/no vote" in system
    assert "SUBSTANTIVELY" not in system
    assert set(ts.V1_KINDS) | set(ts.ASKED_KINDS) == set(ts.KINDS)


def test_v2_keeps_a_side_and_a_vote_on_the_same_topic(env):
    reply = json.dumps(
        {
            "topics": [
                {
                    "topic_id": "data-centers",
                    "kind": "public_side",
                    "t": "1:15",
                    "quote": "three residents signed up to speak",
                },
                {
                    "topic_id": "data-centers",
                    "kind": "vote",
                    "t": "2:00",
                    "quote": "motion to approve second all in favor",
                },
            ]
        }
    )
    row = run_one(fake_client([reply]))
    assert row["decision"] == "read"
    assert [(t["kind"], t["t_sec"]) for t in row["topics"]] == [
        ("public_side", 75),
        ("vote", 120),
    ]


def test_v2_a_kind_it_did_not_ask_for_is_unverified_and_still_reads(env):
    reply = json.dumps(
        {
            "topics": [
                {
                    "topic_id": "data-centers",
                    "kind": "sustained_discussion",
                    "t": "0:40",
                    "quote": "a proposed data center on county road nine",
                }
            ]
        }
    )
    row = run_one(fake_client([reply]))
    assert row["decision"] == "read" and row["topics"] == []
    assert row["unverified"][0]["kind"] == "sustained_discussion"


def test_a_saved_v1_row_is_never_reused_for_v2(env):
    (ae._cache_dir("vid1") / f"topic-screen-v1-{ts.DEFAULT_MODEL}-row.json").write_text(
        json.dumps(
            {
                "video_id": "vid1",
                "decision": "skip",
                "topics": [],
                "prompt_version": "topic-screen-v1",
            }
        )
    )
    client = fake_client(['{"topics": []}'])
    row = run_one(client)
    assert len(client.sent) == 1 and row["prompt_version"] == "topic-screen-v2"
    assert (
        ae._cache_dir("vid1") / f"topic-screen-v2-{ts.DEFAULT_MODEL}-row.json"
    ).exists()


def test_v2_a_malformed_kind_or_topic_is_unverified_not_a_crash(env):
    reply = json.dumps(
        {
            "topics": [
                {
                    "topic_id": ["data-centers"],
                    "kind": {"x": 1},
                    "t": "0:40",
                    "quote": "a proposed data center on county road nine",
                }
            ]
        }
    )
    row = run_one(fake_client([reply]))
    assert row["decision"] == "read" and row["topics"] == [] and row["unverified"]
