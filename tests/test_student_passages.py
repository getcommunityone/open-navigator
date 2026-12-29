"""#2021: student events stay out of served topic passages, and school-district passages lose given first names."""

from __future__ import annotations

from pathlib import Path

import pytest

from api import privacy_redaction as pr
from api.student_events import not_student_event
from core_lib.privacy.student_passages import (
    MEETING_WORDS_RE,
    STUDENT_EVENT_WORDS_RE,
    is_student_event_title,
    python_re,
    redact_school_given_names,
    student_event_reason,
)

# Invented text; nothing here is served by the app.
MARIA = "Maria also volunteers with her church helping with the homeless and tutors younger students."
BOARD = "The board voted 5-2 to approve the transportation contract and the budget amendment for next year."

ROOT = Path(__file__).resolve().parents[1]


def test_student_event_titles_are_marked():
    assert student_event_reason("Hampton City Schools - 2025/2026 Academic Excellence Banquet - May 19, 2026") == "banquet"
    assert student_event_reason("Pickens High School Graduation | May 22, 2026") == "graduation"
    assert is_student_event_title("West Laurens High School Honors Night 2026")
    assert is_student_event_title("Smiths Station High School Signing Day")


def test_meeting_titles_are_not_student_events():
    assert not is_student_event_title("1/12/2026 - BOE Regular Meeting & Gold Key Awards")
    assert not is_student_event_title("Brockton School Committee Meeting & Awards 6-6-17")
    assert not is_student_event_title("City Council Work Session")
    assert not is_student_event_title(None)
    assert not is_student_event_title("")


def test_sql_predicate_uses_the_same_pattern():
    sql = not_student_event("l")
    assert "l.event_title" in sql and STUDENT_EVENT_WORDS_RE in sql and MEETING_WORDS_RE in sql


def test_dbt_mart_uses_the_same_pattern():
    model = (ROOT / "dbt_project" / "models" / "marts" / "student_event_video.sql").read_text(encoding="utf-8")
    assert STUDENT_EVENT_WORDS_RE in model and MEETING_WORDS_RE in model
    python_re(STUDENT_EVENT_WORDS_RE)  # compiles as a Python regex too


def test_maria_passage_is_withheld_because_a_church_shares_her_sentence():
    assert redact_school_given_names(MARIA) is None


def test_given_name_without_religion_becomes_a_student():
    out = redact_school_given_names("Maria was on the honor roll. Maria's mother spoke.")
    assert out == "A student was on the honor roll. A student's mother spoke."
    assert "Maria" not in out


def test_religion_in_another_sentence_keeps_the_passage():
    out = redact_school_given_names("Maria won the award. The church hall was full.")
    assert out == "A student won the award. The church hall was full."


def test_regular_board_passage_is_unchanged():
    assert redact_school_given_names(BOARD) == BOARD


def test_titles_places_officials_and_ordinary_words_are_kept():
    assert redact_school_given_names("Thank you, Dr. Maria Lopez.") == "Thank you, Dr. Maria Lopez."
    assert redact_school_given_names("We meet in Madison tonight.", place_words=["Madison"]) == "We meet in Madison tonight."
    assert redact_school_given_names("Maria moved the item.", keep=["maria"]) == "Maria moved the item."
    assert redact_school_given_names("Will you approve it? Grant funds are low.") == "Will you approve it? Grant funds are low."


def test_redact_text_applies_the_rule_only_to_school_passages():
    school = pr.redact_text(
        "Maria was recognized for her grades.", "VA", "Hampton City Schools"
    )
    assert school == "A student was recognized for her grades."
    assert pr.redact_text(MARIA, "VA", "Hampton City Schools") == ""
    # A city council passage keeps a first name said by an official or resident (the full-name rule still applies).
    city = pr.redact_text("Maria thanked the clerk.", "VA", "City of Hampton")
    assert city == "Maria thanked the clerk."


def test_redact_payload_drops_a_withheld_passage_instead_of_restoring_it():
    payload = {"jurisdiction_name": "Hampton City Schools", "state_code": "VA", "evidence_passage": MARIA}
    pr.redact_payload(payload)
    assert payload["evidence_passage"] == ""


@pytest.mark.parametrize(
    "said",
    [
        "Minutes of April 14 and June 3 approved",
        "School Committee June 9, 2026",
        "April Vacation Forgone",
        "June School Board Meeting",
        "The work is done in June, with funding.",
        "The budget runs from July to June.",
        "April, May and June totals",
        "The 14th of April is a holiday.",
        "August the 24th at the high school",
        "April twenty-seventh board meeting",
        "It passed in April of 2025.",
        "Board meeting, Jan. 8, 2026",
        "Board meeting, Jan 8, 2026",
    ],
)
def test_a_month_is_not_a_child(said: str) -> None:
    """#5551: April, June and August are given names too, and a school board's dates were served as "a student 9"."""
    assert redact_school_given_names(said) == said


@pytest.mark.parametrize(
    "said, served",
    [
        ("April told us about the bus.", "A student told us about the bus."),
        ("We heard from June and her mother.", "We heard from a student and her mother."),
        ("Thank you, August.", "Thank you, a student."),
        ("On June 9 June spoke first.", "On June 9 a student spoke first."),
    ],
)
def test_a_child_named_after_a_month_is_still_hidden(said: str, served: str) -> None:
    assert redact_school_given_names(said) == served
