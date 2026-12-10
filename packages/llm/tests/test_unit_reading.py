"""#3006: Jev reads each reading unit. Jev is faked here; nothing is sent and nothing is spent."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pytest
import yaml
from llm.typesafe import unit_reading as ur

DBT = Path(__file__).resolve().parents[3] / "dbt_project"

# The question_version of every row in bronze.bronze_meeting_unit_reading_jev (local warehouse, 2026-12-10: 497 Alabama
# readings). Rewording a question changes the hash, and a run would then pay to read every unit again, and the gate in
# the unit_reading_gate seed (measured for this version) would no longer describe the readings. Change it only together
# with a deliberate, owner-approved re-read and a new gate.
STORED_QUESTION_VERSION = "45fdf0908d16"


def _row(unit_id: str, kind: str, context: str, text: str, *, sha: str | None = None) -> tuple:
    sent = ur.sent_text(context, text)
    return (unit_id, "vid", kind, "s:1.000", sha or hashlib.sha256(sent.encode()).hexdigest(), context, text)


def test_question_version_is_the_stored_one() -> None:
    assert ur.question_version() == STORED_QUESTION_VERSION


def test_the_gate_seed_is_for_this_question_version() -> None:
    seed = (DBT / "seeds" / "unit_reading_gate.csv").read_text().strip().splitlines()
    header = seed[0].split(",")
    rows = [dict(zip(header, line.split(","))) for line in seed[1:]]
    assert {r["question_version"] for r in rows} == {STORED_QUESTION_VERSION}
    assert {r["topic_slug"] for r in rows} == {ur.TOPIC_SLUG}
    for r in rows:
        assert int(r["role_agreed"]) <= int(r["role_compared"]) <= int(r["units_labelled"])
        assert int(r["side_agreed"]) <= int(r["side_compared"])
        # The labels behind the gate were made by an AI and not reviewed by a person: the seed must say so.
        assert r["labels_reviewed"] == "false"


def test_sent_text_matches_the_unit_builder() -> None:
    reading_units = pytest.importorskip("ingestion.meetings.reading_units")
    MAX_UNIT_CHARS, Unit = reading_units.MAX_UNIT_CHARS, reading_units.Unit

    assert ur.MAX_UNIT_CHARS == MAX_UNIT_CHARS
    for context, text in (("the chair calls a name", "my words"), ("", "x" * (MAX_UNIT_CHARS + 40))):
        unit = Unit(video_id="vid", unit_kind="comment", start_seconds=1.0, end_seconds=2.0, unit_text=text, start_key="s:1.000", context_before=context)
        assert ur.sent_text(context, text) == unit.sent_text
        assert hashlib.sha256(ur.sent_text(context, text).encode()).hexdigest() == unit.text_sha256


def test_a_window_is_asked_only_whether_it_is_on_topic() -> None:
    jobs, _ = ur.build_jobs([_row("w", "window", "", "a passage"), _row("c", "comment", "", "a comment")], set())
    window, comment = jobs
    assert list(window.questions) == ["on_topic"]
    assert list(comment.questions) == ["who", "side", "asks", "on_topic"]
    assert window.est_tokens < comment.est_tokens


def test_a_unit_already_read_or_whose_words_changed_is_not_sent() -> None:
    good = _row("a", "comment", "", "first words")
    read = _row("b", "comment", "", "second words")
    stale = _row("c", "comment", "", "third words", sha="0" * 64)
    done = {(read[1], read[3], read[4])}
    jobs, mismatched = ur.build_jobs([good, read, stale], done)
    assert [j.reading_unit_id for j in jobs] == ["a"]
    assert mismatched == 1


def test_reading_is_keyed_by_the_text_sent_never_by_a_speaker() -> None:
    key = re.search(r"PRIMARY KEY \(([^)]+)\)", ur.CREATE_SQL).group(1).replace(" ", "").split(",")
    assert key == ["video_id", "start_key", "sent_text_sha256", "question_version", "model"]
    assert "meeting_speaker_id" not in ur.CREATE_SQL


def test_units_sql_never_sends_a_possible_minor_or_an_unreadable_unit() -> None:
    sql = " ".join(ur.UNITS_SQL.split())
    assert "NOT u.possible_minor" in sql
    assert "(u.is_readable OR u.unit_kind = 'window')" in sql


def test_bronze_columns_are_the_dbt_source() -> None:
    created = re.findall(r"^\s{4}(\w+)\s+(?:text|integer|numeric|jsonb|timestamptz)\b", ur.CREATE_SQL, re.MULTILINE)
    staging = yaml.safe_load((DBT / "models" / "staging" / "_staging.yml").read_text())
    source = next(t for src in staging["sources"] for t in src.get("tables", []) if t["name"] == "bronze_meeting_unit_reading_jev")
    assert [c["name"] for c in source["columns"]] == created
    insert = re.search(r"INSERT INTO \S+ \(([^)]+)\)", ur.UPSERT_SQL, re.DOTALL).group(1)
    assert {c.strip() for c in insert.split(",")} == set(created) - {"screened_at"}
    stg = (DBT / "models" / "staging" / "stg_jev__meeting_unit_reading.sql").read_text()
    assert set(re.findall(r"\bs\.(\w+)", stg)) <= set(created)
    # Jev returns probabilities only: the staging view carries no text column.
    assert "unit_text" not in stg


def test_the_choices_are_the_staging_tests() -> None:
    schema = yaml.safe_load((DBT / "models" / "staging" / "_schema_stg_meeting_reading.yml").read_text())
    cols = {c["name"]: c for m in schema["models"] if m["name"] == "stg_jev__meeting_unit_reading" for c in m["columns"]}

    def accepted(column: str) -> set[str]:
        return set(next(t["accepted_values"]["values"] for t in cols[column]["data_tests"] if isinstance(t, dict)))

    def options(question: str) -> set[str]:
        # The choice labels as the client sends them, whatever shape choice() gives them.
        found = re.findall(r"'(public|official|staff_or_applicant|procedure|several_speakers|for|against|concerns_only|no_position|off_topic)'", repr(ur.QUESTIONS[question]))
        return set(found)

    assert options("who") == accepted("who")
    assert options("side") == accepted("side")


def test_the_cap_holds_every_attempt_that_may_have_been_billed() -> None:
    # The client retries inside one call and doesn't report how often, so an answered request holds its reported
    # tokens plus the estimate for each earlier attempt, and a failed one holds every attempt.
    assert ur.MAX_ATTEMPTS >= 2
    assert ur.held_tokens(1000, 1200) == 1000 + 1200 * (ur.MAX_ATTEMPTS - 1)
    assert ur.held_tokens(None, 1200) == 1200 * ur.MAX_ATTEMPTS
    assert ur.failed_tokens(1200) == 1200 * ur.MAX_ATTEMPTS
    assert ur.held_tokens(1000, 1200) > 1000
