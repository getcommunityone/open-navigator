"""llm.claude.comment_stance: answer checks, resume, cost cap and eval scoring with a fake client (#2990). No real call."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from llm.claude import comment_stance as cs

SEG = cs.Segment(
    comment_segment_id="seg-1",
    text="I live on Elm Street and I am against this rezoning because the traffic will be terrible. Who pays for the road?",
    context_before="Chair: next speaker please.",
    topic_question="Should the council approve the data center rezoning?",
)


def _reply(**over):
    ans = {
        "is_public_member": "yes",
        "topic_text": "data center rezoning",
        "side": "against",
        "side_evidence": "I am against this rezoning",
        "asks_own_question": True,
        "question_text": "Who pays for the new road?",
    }
    ans.update(over)
    return json.dumps(ans)


def _fake(*texts):
    calls = []
    replies = iter(texts)

    def call(model, system, user_text):
        calls.append(user_text)
        return SimpleNamespace(text=next(replies), input_tokens=1400, output_tokens=70)

    return call, calls


def test_a_good_answer_keeps_the_segments_own_words():
    answer, dropped = cs.check_answer(
        cs.parse_reply(
            "```json\n" + _reply(side_evidence="i am AGAINST this rezoning") + "\n```"
        ),
        SEG,
    )
    assert answer["side"] == "against"
    assert (
        answer["side_evidence"] == "I am against this rezoning"
    )  # the segment's own text for the span
    assert answer["question_text"] == "Who pays for the new road?"
    assert dropped == []


def test_evidence_from_the_context_or_made_up_is_dropped():
    answer, dropped = cs.check_answer(
        json.loads(_reply(side_evidence="next speaker please")), SEG
    )
    assert answer["side_evidence"] is None and answer["side"] == "against"
    assert dropped == ["side_evidence not found in the segment"]


def test_a_non_public_speaker_has_no_side():
    answer, dropped = cs.check_answer(json.loads(_reply(is_public_member="no")), SEG)
    assert answer["side"] == "no_position" and answer["side_evidence"] is None
    assert dropped and "is_public_member=no" in dropped[0]


@pytest.mark.parametrize(
    "question",
    [
        "Will [name] answer me?",
        "Can someone email me at a@b.org?",
        "Call me at 205-555-1234?",
    ],
)
def test_a_question_with_private_details_is_dropped(question):
    answer, dropped = cs.check_answer(json.loads(_reply(question_text=question)), SEG)
    assert answer["question_text"] is None and dropped


def test_question_without_asks_flag_is_dropped():
    answer, _ = cs.check_answer(json.loads(_reply(asks_own_question=False)), SEG)
    assert answer["question_text"] is None and answer["asks_own_question"] is False


@pytest.mark.parametrize("bad", [{"side": "maybe"}, {"is_public_member": "resident"}])
def test_an_answer_off_the_lists_is_rejected(bad):
    with pytest.raises(ValueError):
        cs.check_answer(json.loads(_reply(**bad)), SEG)


def test_classify_writes_rows_resumes_and_retries_rejected(tmp_path):
    other = cs.Segment(
        "seg-2", "Thank you, I yield my time to the council.", "", SEG.topic_question
    )
    call, _calls = _fake(_reply(), "not json at all")
    first = cs.classify([SEG, other], tmp_path, cap_usd=1.0, call=call)
    assert (first["kept"], first["rejected"]) == (1, 1)
    rows = [
        json.loads(x)
        for f in tmp_path.glob("*.jsonl")
        for x in f.read_text().splitlines()
    ]
    assert len(rows) == 1
    row = rows[0]
    assert (
        row["comment_segment_id"] == "seg-1"
        and row["prompt_version"] == cs.PROMPT_VERSION
    )
    assert set(row) >= {
        "model",
        "is_public_member",
        "topic_text",
        "side",
        "side_evidence",
        "asks_own_question",
        "question_text",
        "input_tokens",
        "output_tokens",
        "classified_at",
    }
    # a rerun sends only the rejected segment
    call2, calls2 = _fake(
        _reply(
            is_public_member="unsure",
            side="no_position",
            side_evidence=None,
            asks_own_question=False,
            question_text=None,
        )
    )
    second = cs.classify([SEG, other], tmp_path, cap_usd=1.0, call=call2)
    assert (
        second["already_done"] == 1
        and len(calls2) == 1
        and "yield my time" in calls2[0]
    )


def test_the_cap_stops_before_sending(tmp_path):
    call, calls = _fake(_reply())
    summary = cs.classify([SEG], tmp_path, cap_usd=0.0, call=call)
    assert calls == [] and summary["sent"] == 0


def test_dry_run_and_cli_send_nothing(tmp_path, capsys, monkeypatch):
    seg_file = tmp_path / "segments.jsonl"
    seg_file.write_text(
        json.dumps(SEG.__dict__) + "\n" + json.dumps({"comment_segment_id": "x"}) + "\n"
    )
    monkeypatch.setattr(
        cs, "_default_call", lambda *a: pytest.fail("no call in a dry run")
    )
    assert (
        cs.main(
            [
                "classify",
                "--segments",
                str(seg_file),
                "--out-dir",
                str(tmp_path / "out"),
                "--dry-run",
            ]
        )
        == 0
    )
    est = json.loads(capsys.readouterr().out)
    assert est["segments"] == 1 and est["worst_case_usd"] >= est["expected_usd"] > 0
    with pytest.raises(SystemExit):
        cs.main(
            [
                "classify",
                "--segments",
                str(seg_file),
                "--out-dir",
                str(tmp_path / "out"),
            ]
        )  # no --cap-usd


def test_score_reports_public_and_side_rates():
    labels = [
        {"comment_segment_id": "a", "is_public_member": "yes", "side": "against"},
        {"comment_segment_id": "b", "is_public_member": "yes", "side": "for"},
        {"comment_segment_id": "c", "is_public_member": "no"},
        {"comment_segment_id": "d", "is_public_member": "no"},
        {"comment_segment_id": "e", "is_public_member": "yes", "side": "for"},
    ]
    answers = {
        "a": {"is_public_member": "yes", "side": "against"},
        "b": {"is_public_member": "yes", "side": "concerns_only"},
        "c": {"is_public_member": "yes", "side": "no_position"},
        "d": {"is_public_member": "unsure", "side": "no_position"},
    }
    s = cs.score(labels, answers)
    assert s["labelled"] == 4 and s["missing_answers"] == 1
    assert (s["public_accuracy"], s["public_precision"], s["public_recall"]) == (
        0.75,
        0.667,
        1.0,
    )
    assert (s["side_agreement"], s["clear_side_share"]) == (0.5, 0.5)
