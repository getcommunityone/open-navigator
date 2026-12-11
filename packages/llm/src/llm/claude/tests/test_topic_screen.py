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
                    "kind": "agenda_item",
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
            "kind": "agenda_item",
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


def test_unknown_topic_is_ignored(env):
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
    assert run_one(fake_client([reply]))["decision"] == "skip"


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
