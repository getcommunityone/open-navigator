"""Offline tests for the free pre-read gate (#3099): no warehouse, no paid call."""

import json

from llm.gemini import audio_extract as ae
from llm.gemini import topic_gate as g

PHRASES = {100001: ["data center", "data centers"]}


def cues(*pairs):
    return [(float(s), t) for s, t in pairs]


def test_phrase_split_across_two_captions_is_found():
    rx = g.phrase_regex(["data center"])
    assert g.hit_seconds(cues((0, "the new data"), (4, "center on Main"), (9, "unrelated")), rx) == [0]


def test_stretches_split_on_gap():
    assert g.stretches([10, 60, 100, 1000, 1010]) == [(10, 100, 3), (1000, 1010, 2)]


def test_stretch_of_talk_is_read_even_when_short_share_of_a_long_meeting():
    c = cues(*[(t, "the data center rezoning") for t in (3000, 3060, 3120, 3180)], (9000, "end"))
    row = g.gate_meeting("v1", [100001], c, PHRASES)
    assert row["decision"] == "read"
    assert row["substantive_minutes"] >= g.READ_MINUTES
    assert row["priority"] == row["substantive_minutes"]


def test_scattered_mentions_skip_only_when_the_hit_limit_allows():
    c = cues((100, "a data center"), (2000, "a data center"), (5000, "data centers"), (9000, "bye"))
    assert g.gate_meeting("v", [100001], c, PHRASES)["decision"] == "read"  # default limit 0 skips nothing it can see
    row = g.gate_meeting("v", [100001], c, PHRASES, max_skip_hits=3)
    assert row["decision"] == "skip" and "passing mention" in row["reason"] and row["priority"] == 0


def test_jev_screen_rescues_but_never_skips():
    c = cues((100, "a data center"), (5000, "bye"))
    row = g.gate_meeting("v", [100001], c, PHRASES, {"mentions_data_center_p": 0.9}, max_skip_hits=3)
    assert row["decision"] == "read" and "Jev" in row["reason"]


def test_unjudgeable_meetings_are_read():
    assert g.gate_meeting("v", [100001], [], PHRASES)["decision"] == "read"
    assert g.gate_meeting("v", [], cues((1, "x")), PHRASES)["decision"] == "read"


def test_priority_order_reads_most_substantive_first():
    rows = [
        {"video_id": "a", "decision": "read", "priority": 5.0},
        {"video_id": "b", "decision": "skip", "priority": 0.0},
        {"video_id": "c", "decision": "read", "priority": 40.0},
    ]
    assert [r["video_id"] for r in g.priority_order(rows)] == ["c", "a"]


def test_gate_cli_writes_rows_and_batch_gate_filters(tmp_path, monkeypatch):
    rows = [
        {"video_id": "a", "decision": "read", "priority": 5.0},
        {"video_id": "b", "decision": "skip", "priority": 0.0},
    ]
    monkeypatch.setattr(g, "gate_meetings", lambda ids, *a, **k: rows[: len(ids)])
    f = tmp_path / "m.json"
    f.write_text(json.dumps(["a", "b"]))
    out = tmp_path / "o.json"
    assert ae.main(["gate", "--meetings", str(f), "--out", str(out)]) == 0
    assert [r["decision"] for r in json.loads(out.read_text())] == ["read", "skip"]
