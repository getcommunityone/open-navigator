"""Pass 2 reads an over-tier transcript in turn windows and merges the answers (#3443)."""

from __future__ import annotations

import pytest
from llm.claude import pass2_chunking as chunking
from llm.claude.meeting_pass2 import NumberedTurn, estimate_tokens, render_transcript


def _turns(n: int, *, words: int = 40) -> list[NumberedTurn]:
    text = " ".join(f"word{i}" for i in range(words))
    return [
        NumberedTurn(f"T{i}", i * 10, f"s{i}", "public", "First L.", text) for i in range(1, n + 1)
    ]


def test_analyze_windows_splits_when_over_budget():
    turns = _turns(40, words=80)
    windows = chunking.analyze_windows(turns, system_chars=5_000, limit=8_000)
    assert len(windows) >= 2
    assert [t.turn_id for w in windows for t in w] == [t.turn_id for t in turns]
    budget = chunking.transcript_token_budget(system_chars=5_000, limit=8_000)
    assert all(estimate_tokens(render_transcript(w)) <= budget + 50 for w in windows)


def test_analyze_windows_keeps_one_window_when_it_fits():
    turns = _turns(3, words=5)
    assert chunking.analyze_windows(turns, system_chars=100, limit=100_000) == [turns]


def test_fixed_prefix_over_tier_raises():
    with pytest.raises(ValueError, match="instructions alone"):
        chunking.transcript_token_budget(system_chars=500_000, limit=100_000)


def test_merge_renumbers_items_and_joins_summaries():
    a = {
        "summary": {
            "title": "First half",
            "text": "They heard from residents.",
            "stated_outcomes": [{"item_id": "I1", "outcome": "passed"}],
        },
        "meeting": {"body_heard": "City Council", "is_public_meeting": True},
        "items": [{"item_id": "I1", "turn_id": "T1", "title": "Moratorium"}],
        "votes": [{"item_id": "I1", "turn_id": "T2", "result": "passed", "ayes": 4, "nays": 0}],
        "sides": [{"proposition_slug": "data_centers", "speaker_label": "s1", "side": "against", "turn_id": "T3", "quote": "we do not want this project here"}],
        "flags": [],
        "missed_items_audit": [],
    }
    b = {
        "summary": {"title": "Second half", "text": "They voted.", "stated_outcomes": []},
        "meeting": {"place_heard": "Council chamber", "date_heard": "2026-04-23", "date_heard_turn": "T10"},
        "items": [{"item_id": "I1", "turn_id": "T10", "title": "Budget"}],
        "votes": [{"item_id": "I1", "turn_id": "T11", "result": "passed", "ayes": 5, "nays": 0}],
        "sides": [],
        "flags": [{"turn_id": "T12", "reason": "student"}],
        "missed_items_audit": [],
    }
    merged = chunking.merge_pass2_answers([a, b])
    assert merged["summary"]["title"] == "First half / Second half"
    assert "residents" in merged["summary"]["text"] and "voted" in merged["summary"]["text"]
    assert [i["item_id"] for i in merged["items"]] == ["I1", "I2"]
    assert [v["item_id"] for v in merged["votes"]] == ["I1", "I2"]
    assert merged["summary"]["stated_outcomes"][0]["item_id"] == "I1"
    assert merged["meeting"]["body_heard"] == "City Council"
    assert merged["meeting"]["place_heard"] == "Council chamber"
    # the date said in a later part is kept, with the turn it was said in (#3345)
    assert merged["meeting"]["date_heard"] == "2026-04-23" and merged["meeting"]["date_heard_turn"] == "T10"
    assert len(merged["sides"]) == 1 and merged["flags"][0]["turn_id"] == "T12"
    assert merged["_chunked"]["chunks"] == 2


def test_build_chunk_user_names_the_part():
    turns = _turns(2, words=3)
    text = chunking.build_chunk_user(
        place="Huntsville", state="AL", meeting_date="2026-04-23", window=turns, part=2, parts=3
    )
    assert "Part 2 of 3" in text and "T1" in text and "T2" in text
    assert "Huntsville" in text and "AL" in text


def test_run_analyze_chunks_when_the_full_prompt_is_over_tier(tmp_path, monkeypatch):
    """The counted full prompt is refused; windows are sent and the merged answer is checked (#3443)."""
    import argparse
    import json

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import ClaudePromptTooLongError
    from llm.gemini import audio_extract as ae

    turns_src = tmp_path / "turns.txt"
    lines = []
    for i in range(1, 21):
        lines.append(f"{i * 10} | s{i} | public | First L. | {'word ' * 30}item {i}")
    turns_src.write_text("\n".join(lines))
    out_dir = tmp_path / "vid"
    out_dir.mkdir()
    monkeypatch.setattr(ae, "_cache_dir", lambda _vid: out_dir)

    calls: list[str] = []

    def fake_guard(client, *, model, system, user_text, max_prompt_tokens):
        if "Part " not in user_text:
            raise ClaudePromptTooLongError(120_000, 100_000)
        calls.append(user_text)
        return 40_000

    def fake_attempt(client, model, system, user_text, turns, slugs, ns, reply_path, *a, **k):
        part = next(p for p in (1, 2, 3, 4, 5) if f"Part {p} of " in user_text)
        data = {
            "summary": {"title": f"Part {part}", "text": f"Window {part} decided an item.", "stated_outcomes": []},
            "meeting": {"is_public_meeting": True},
            "items": [{"item_id": "I1", "turn_id": f"T{part}", "title": f"Item {part}", "citation": None, "legislation_type": None, "topic_id": None}],
            "votes": [],
            "sides": [],
            "flags": [],
            "missed_items_audit": [],
        }
        reply_path.write_text(json.dumps(data))
        check = p2.check_answer(json.dumps(data), turns, slugs)
        return {
            "model": model,
            "retry_reason": None,
            "text": json.dumps(data),
            "usage": None,
            "error": None,
            "api_error": None,
            "check": check,
            "cost_usd": 0.01,
            "cost_estimated": False,
            "reply_file": str(reply_path),
        }

    import llm.claude.text_client as tc

    monkeypatch.setattr(tc, "guard_prompt_length", fake_guard)
    monkeypatch.setattr(ae, "_claude_attempt", fake_attempt)
    monkeypatch.setattr(ae, "spent_on_disk", lambda _ids: 0.0)
    monkeypatch.setattr(ae, "worst_case_usd", lambda *a, **k: 0.0)
    monkeypatch.setattr(p2, "estimate_usd", lambda *a, **k: 0.01)
    monkeypatch.setattr(ae, "tier1_subquestions", lambda: [("Data centers", "data_centers", "allowing new data centers")])

    class FakeAnthropic:
        def __init__(self, *a, **k):
            pass

    monkeypatch.setattr("anthropic.Anthropic", FakeAnthropic)

    ns = argparse.Namespace(
        transcript=str(turns_src),
        video_id="vid",
        place="Huntsville",
        state="AL",
        date="2026-04-23",
        model=p2.DEFAULT_MODEL,
        effort="medium",
        no_escalate=True,
        cap_usd=50.0,
        spent_before_usd=0.0,
        transcript_source="openpublica",
    )
    # Force windows: small system budget via monkeypatch on analyze_windows sizing.
    monkeypatch.setattr(
        chunking,
        "analyze_windows",
        lambda turns, *, system_chars, limit: [list(turns[:10]), list(turns[10:])],
    )

    code = ae.run_analyze(ns)
    assert code in (0, 1)  # merged report written; checks may flag missing votes
    assert len(calls) >= 2
    assert all("Part " in c for c in calls)
    assert ns.result.get("chunked", {}).get("chunks") == 2
    reports = list(out_dir.glob("pass2-*-report.json"))
    assert reports
