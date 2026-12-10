"""Jev screen of Open Publica transcripts (#2246): questions, chunking and the row written. No network."""

from __future__ import annotations

import json
from typing import Any

from llm.openpublica import jev_screen as js
from llm.typesafe.client import JevResponse
from llm.typesafe.screen_transcripts import ASKED


class FakeJev:
    model = "jev-test"

    def __init__(self, right: list[float]) -> None:
        self.right = list(right)
        self.calls: list[dict[str, Any]] = []

    def system_one(self, *, state: str, questions: dict[str, Any]) -> JevResponse:
        self.calls.append({"state": state, "questions": questions})
        answers = {
            "meeting_kind": {
                "type": "choice",
                "probabilities": {"government_meeting": 0.9, "not_government": 0.1},
            },
            "has_decisions": {"type": "noul", "noul": 0.8},
            "right_meeting": {"type": "noul", "noul": self.right.pop(0)},
        }
        return JevResponse.from_json(
            {"model": "jev-1.14.0", "answers": answers, "usage": {"input_tokens": len(state) // 4}}
        )


def test_questions_add_right_meeting_naming_the_title_not_the_category() -> None:
    qs = js.questions_for("Zoning Board of Adjustments Meeting", "City Council Meetings", "Tuscaloosa, AL")
    assert set(ASKED) <= set(qs)
    assert "dc_public_lean" not in qs  # #3043
    text = json.dumps(qs["right_meeting"])
    assert "Zoning Board of Adjustments Meeting" in text and "Tuscaloosa, AL" in text
    assert "City Council Meetings" not in text


def test_title_loses_its_date_in_any_form() -> None:
    cases = {
        "Woodstock City Council Meeting - February 21, 2023": "Woodstock City Council Meeting",
        "Hillsborough County TDC Meeting: October 29, 2026 - Tampa Bay Rays Ballpark Funding Discussion": (
            "Hillsborough County TDC Meeting: Tampa Bay Rays Ballpark Funding Discussion"
        ),
        "Hillsborough County BOCC Public Hearing on CPA & Rezonings - Feb 12, 2026": (
            "Hillsborough County BOCC Public Hearing on CPA & Rezonings"
        ),
        "Payroll Modernization Update - City IT Meeting (May 21, 2026)": "Payroll Modernization Update - City IT Meeting",
        "Broken Arrow Board of Adjustment Meeting Summary - 2026-01-12": "Broken Arrow Board of Adjustment Meeting Summary",
        "October 27, 2025 Tuscaloosa Zoning Board of Adjustments Meeting Summary": (
            "Tuscaloosa Zoning Board of Adjustments Meeting Summary"
        ),
        "Rapid City Council Meeting on November 3, 2026": "Rapid City Council Meeting",
        "Red Wing City Council Workshop – October 26, 2026: Budget and Snow Policy": (
            "Red Wing City Council Workshop – Budget and Snow Policy"
        ),
    }
    for before, after in cases.items():
        assert js.title_without_date(before) == after


def test_words_that_look_like_months_stay() -> None:
    assert js.title_without_date("May Budget Workshop") == "May Budget Workshop"
    assert js.title_without_date("Committee on 2025 GO Bond Program") == "Committee on 2025 GO Bond Program"


def test_question_never_carries_the_title_date() -> None:
    text = json.dumps(js.right_meeting_question("Jersey City Zoning Board Meeting - November 9, 2026", None, "Jersey City, NJ"))
    assert "November 9" not in text and "Jersey City Zoning Board Meeting" in text


def test_missing_title_falls_back_to_the_category_then_a_governing_body() -> None:
    assert "City Council meeting" in json.dumps(js.right_meeting_question(None, "City Council", "Mobile, AL"))
    assert "a governing body" in json.dumps(js.right_meeting_question(None, None, "Mobile, AL"))


def test_place_label() -> None:
    assert js.place_label("Mobile", "AL", "City of Mobile") == "Mobile, AL"
    assert js.place_label(None, None, "Pittsburg") == "Pittsburg"


def test_sentences_split_at_sentence_ends() -> None:
    assert js.sentences("Call to order. Roll call! Any objections? None") == [
        "Call to order.",
        "Roll call!",
        "Any objections?",
        "None",
    ]
    assert js.sentences(None) == []


def test_screen_reads_the_whole_transcript_and_takes_the_highest_right_meeting() -> None:
    text = " ".join(f"Sentence number {i} of the meeting." for i in range(400))  # ~13,600 chars
    client = FakeJev(right=[0.2, 0.95, 0.4])
    result = js.screen_meeting(
        client,
        meeting_id="6af7d55d9ae107d1630cce08",
        video_id="f7Vl71OO854",
        text=text,
        title="Jersey City Council Regular Meeting",
        body="City Council",
        place="Jersey City, NJ",
        chunk_chars=5_000,
        max_chunks=4,
    )
    assert result is not None
    assert result.chunk_count == 3 and result.chunks_screened == 3
    # Every character of the transcript is read: the chunks cover it all.
    assert sum(len(c["state"]) for c in client.calls) == result.transcript_chars
    assert result.right_meeting_p == 0.95
    row = result.row()
    assert row["meeting_id"] == "6af7d55d9ae107d1630cce08"
    assert row["question_version"] == js.QUESTION_VERSION
    assert row["meeting_kind"] == "government_meeting"
    assert row["has_decisions_p"] == 0.8
    assert json.loads(row["readings"])["meeting_kind"] == "government_meeting"


def test_empty_transcript_is_skipped() -> None:
    assert js.screen_meeting(FakeJev([]), meeting_id="x", video_id=None, text="", title=None, body=None, place="X") is None


def test_select_sql_skips_screened_unless_rescreen() -> None:
    sql, params = js.select_sql(meeting_ids=None, rescreen=False)
    assert "NOT EXISTS" in sql and params == [js.QUESTION_VERSION]
    sql, params = js.select_sql(meeting_ids=["a"], rescreen=True)
    assert "NOT EXISTS" not in sql and params == [["a"]]


def test_question_version_is_stable_and_short() -> None:
    assert len(js.QUESTION_VERSION) == 12
