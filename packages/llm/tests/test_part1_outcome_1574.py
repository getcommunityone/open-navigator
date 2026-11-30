"""#1574: reading Part 1 replies and grouping stored analysis errors.

Every reply below is cut from a real saved failure under data/cache/gemini_transcript_policy
(02_analysis/*.json "document1_excerpt"), with people's names reduced to "First L." or a role.
No network, no model calls.
"""

from __future__ import annotations

import json

import pytest
from llm.gemini import part1_outcome as po
from llm.gemini.genai_text_client import extract_json_from_model_text

# Head of a gemini-2.5-flash-lite reply that ran to the 65k-token cap (Winnebago County Board,
# 2018-04-17; 5,240+ chars saved, the rest cut off inside the people list).
CUT_OFF_FENCED = """```json
{
  "meeting": {
    "meeting_id": "MS001",
    "body_name": "Winnebago County Board",
    "meeting_date": "2018-04-17",
    "jurisdiction": "oshkosh_5560500",
    "session_info": {"is_multi_session": false, "session_number": null, "total_sessions": null},
    "meeting_summary": "The Winnebago County Board of Supervisors convened for its organizational meeting, electing a new Chairman and Vice-Chairman.",
    "agenda_summary": "Organizational meeting, election of officers, rules amendments, orientation sessions."
  },
  "people": [
    {"person_id": "supervisor_e_oshkosh_5560500", "full_name": "Supervisor E.", "role": "Supervisor"},
    {"person_id": "supervisor_n_oshkosh_5560500", "full_name": "Supervisor N.", "role": "Supervisor"},
    {"person_id": "supervisor_s_osh"""

# claude-haiku-5-5, 2026-11-29 (Town of Edenton): a stray `,"` before `}` inside uncontested_items.
STRAY_QUOTE = (
    '{"meeting":{"meeting_id":"edenton_20230123_special_regular","body_name":"Town of Edenton Town Council",'
    '"meeting_date":"2023-01-23","meeting_summary":"Council approved a block-party alcohol resolution."},'
    '"decisions":[],"uncontested_items":[{"item_id":"U001","headline":"Block party alcohol resolution approved",'
    '"outcome":"Approved","primary_cause_label":"Community event","},{"item_id":"U002",'
    '"headline":"Recreation master plan phase one proposal approved","outcome":"Approved"}]}'
)

# gemini-2.5-flash-lite (Beloit City Council, 2026-05-04): a whole meeting with nothing to extract.
NO_ITEMS = """```json
{
  "meeting": {"meeting_id": "city_council_meeting_2026-05-05", "body_name": "Beloit City Council",
              "meeting_date": "2026-05-05", "meeting_summary": "Largely procedural; much of the transcript is unintelligible."},
  "people": [], "organizations": [], "legislation": [], "financial_items": [], "places": [], "subjects": [],
  "uncontested_items": [],
  "decisions": [],
  "_error": "The provided transcript contains a significant amount of unintelligible speech and does not contain any discernible agenda items, discussions, or decisions that can be analyzed. Therefore, no structured data can be extracted."
}
```"""

# gemini-2.5-flash (Whitley County BZA, 2025-12-23): only a caveat, no meeting at all.
NOTE_ONLY = """```json
{
  "_error": "Analysis performed using transcript only, as per instructions. Direct video access was not available for this AI model."
}
```"""

# gemini-2.5-flash (Cherokee County GA, "Welcome to Cherokee County"): the model's non-meeting verdict.
NOT_A_MEETING = """```json
{
  "_error": "The provided transcript is an introductory welcome message and does not contain a governance meeting."
}
```"""

# gemini-2.5-flash-lite (Alcester City Council, 2023-08-16): a prose refusal, no JSON.
REFUSAL = (
    "I am sorry, but I cannot fulfill this request. The provided transcript does not contain enough information "
    "to analyze the meeting and extract the required data."
)

CAVEAT = "Video not directly accessible; analysis based on transcript captions only."


def _with_decision(note: str = CAVEAT) -> str:
    return json.dumps(
        {
            "meeting": {"meeting_id": "m1", "body_name": "City Council"},
            "decisions": [
                {
                    "decision_id": "D1",
                    "headline": "Rezoning approved",
                    "decision_statement": "Approved 5-0",
                }
            ],
            "uncontested_items": [],
            "_error": note,
        }
    )


# --- parse_model_json -----------------------------------------------------------------------------
def test_cut_off_fenced_reply_is_truncated_not_unparsed():
    reply = po.parse_model_json(CUT_OFF_FENCED)
    assert reply.truncated is True
    # what was complete before the cut is salvaged for the record, but never passed off as whole
    assert reply.obj["meeting"]["body_name"] == "Winnebago County Board"
    assert len(reply.obj["people"]) == 2
    assert extract_json_from_model_text(CUT_OFF_FENCED) is None


def test_stray_quote_before_closer_is_repaired():
    reply = po.parse_model_json(STRAY_QUOTE)
    assert reply.truncated is False and reply.repaired is True
    assert [u["item_id"] for u in reply.obj["uncontested_items"]] == ["U001", "U002"]


def test_closed_fence_and_braces_inside_strings():
    text = '```json\n{"meeting": {"meeting_summary": "Vote on {item 4} passed } early"}, "decisions": [{"d": 1}]}\n```'
    reply = po.parse_model_json(text)
    assert reply.truncated is False and reply.repaired is False
    assert reply.obj["meeting"]["meeting_summary"] == "Vote on {item 4} passed } early"
    # the old brace counter cut this at the `}` inside the string
    assert extract_json_from_model_text(text)["decisions"] == [{"d": 1}]


def test_top_level_list_and_wrapper_key():
    obj = {"meeting": {"meeting_id": "m"}, "decisions": [{"decision_id": "D1"}]}
    assert po.coerce_part1_root(po.parse_model_json(json.dumps([obj])).obj) == obj
    assert po.coerce_part1_root({"analysis": obj}) == obj
    assert extract_json_from_model_text(json.dumps([obj])) == obj


def test_trailing_comma_and_text_after_the_object():
    reply = po.parse_model_json(
        'Here you go:\n{"meeting": {"a": 1}, "decisions": [1, 2,],}\n---DOCUMENT_BREAK---\n# Report'
    )
    assert reply.obj == {"meeting": {"a": 1}, "decisions": [1, 2]}


def test_no_json_at_all():
    assert po.parse_model_json(REFUSAL).obj is None
    assert po.parse_model_json("").obj is None


# --- classify_part1 -------------------------------------------------------------------------------
def _outcome(text: str) -> po.Part1Outcome:
    reply = po.parse_model_json(text)
    return po.classify_part1(
        po.coerce_part1_root(reply.obj), response_text=text, truncated=reply.truncated
    )


def test_caveat_next_to_real_decisions_is_a_success_with_a_note():
    out = _outcome(_with_decision())
    assert out.kind == "ok" and out.analyzed and out.error is None
    assert out.note == CAVEAT
    payload = po.apply_note(dict(out.root), out.note)
    assert "_error" not in payload and payload["analysis_note"] == CAVEAT


def test_other_model_remarks_next_to_items_are_notes_too():
    note = "The provided transcript does not contain enough information to determine the jurisdiction for the meeting."
    assert _outcome(_with_decision(note)).kind == "ok"


def test_meeting_with_no_items_is_analyzed_not_failed():
    out = _outcome(NO_ITEMS)
    assert out.kind == "no_items" and out.analyzed and out.error is None
    assert "unintelligible" in out.note


def test_cut_off_reply_is_retryable_truncation():
    out = _outcome(CUT_OFF_FENCED)
    assert out.kind == "truncated" and not out.analyzed
    assert out.error.startswith(po.TRUNCATED_PREFIX)
    assert po.classify_analysis_error(out.error) == "truncated"
    assert po.analysis_group_retryable("truncated")


def test_note_only_and_not_a_meeting_and_refusal():
    assert _outcome(NOTE_ONLY).kind == "note_only"
    out = _outcome(NOT_A_MEETING)
    assert out.kind == "not_a_meeting" and out.error.startswith(po.NOT_A_MEETING_PREFIX)
    refusal = _outcome(REFUSAL)
    assert refusal.kind == "declined" and refusal.error.startswith(po.DECLINED_PREFIX)


def test_meeting_with_no_items_and_a_non_meeting_verdict_is_excluded():
    text = json.dumps(
        {
            "meeting": {"meeting_id": "m"},
            "decisions": [],
            "_error": "The provided transcript is a promotional video and does not contain any governance meeting discussions.",
        }
    )
    assert _outcome(text).kind == "not_a_meeting"


def test_decisions_not_a_list_is_unparsed():
    assert _outcome('{"meeting": {}, "decisions": "none"}').kind == "unparsed"


# --- classify_analysis_error: real stored texts ---------------------------------------------------
@pytest.mark.parametrize(
    "text,group",
    [
        (
            "Could not parse meeting JSON (expected meeting + decisions[])",
            "parse_failed",
        ),
        ("prompt is 113,908 tokens, over the 100,000-token price tier", "over_tier"),
        (
            "peer closed connection without sending complete message body (incomplete chunked read)",
            "network",
        ),
        ("Claude call failed for claude-haiku-5-5: Connection error.", "network"),
        (
            "gemini-2.5-flash-lite: failed after 5 attempt(s) (service overloaded (503)). ServerError — HTTP 503 — 503 UNAVAILABLE",
            "network",
        ),
        (
            "Claude call failed for claude-haiku-5-5: Error code: 429 - {'type': 'error', 'error': {'type': 'rate_limit_error'}}",
            "rate_limit",
        ),
        ("No decisions or uncontested items extracted from transcript.", "no_items"),
        (
            "Video not directly accessible; analysis based on transcript captions only.",
            "model_note",
        ),
        (
            "Video not directly accessed; analysis based solely on the provided transcript.",
            "model_note",
        ),
        (
            "Direct video access unavailable; analysis based solely on the provided transcript.",
            "model_note",
        ),
        (
            "I cannot access the video content. The analysis is based solely on the provided transcript and metadata.",
            "model_note",
        ),
        (
            "int() argument must be a string, a bytes-like object or a real number, not 'NoneType'",
            "persist_failed",
        ),
        (
            "The provided transcript is a promotional video and does not contain any governance meeting discussions or decisions.",
            "not_a_meeting",
        ),
        ('relation "bronze.bronze_events_youtube" does not exist', "other"),
        ("", "other"),
    ],
)
def test_stored_error_groups(text, group):
    assert po.classify_analysis_error(text) == group


def test_retryable_flags_match_the_fix():
    retry = {k for k, *_ in po.ANALYSIS_GROUPS if po.analysis_group_retryable(k)}
    assert retry == {"truncated", "parse_failed", "over_tier", "network", "rate_limit", "model_note", "no_items",
                     "persist_failed", "note_only"}  # fmt: skip
    assert {
        k for k, *_ in po.ANALYSIS_GROUPS if po.ANALYSIS_GROUP_META[k][2] == "restamp"
    } == {
        "model_note",
        "no_items",
        "persist_failed",
    }
