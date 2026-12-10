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

# #3025: the version of each further topic's questions. Each topic's readings and gate carry its version, so rewording
# a topic's side or on-topic question means reading that topic's units again and measuring its gate again.
TOPIC_QUESTION_VERSIONS = {
    "short-term-rentals": "6fff3a663244",
    "license-plate-readers": "79d13e41a028",
    "homelessness-and-shelters": "b23f80b27065",
    "traffic-safety": "332229ef61d1",
    "access-to-health-care": "b6ce6137cdaf",
    "jobs-and-workforce": "2c1f7fe164ac",
}


def _row(unit_id: str, kind: str, context: str, text: str, *, sha: str | None = None) -> tuple:
    sent = ur.sent_text(context, text)
    return (unit_id, "vid", kind, "s:1.000", sha or hashlib.sha256(sent.encode()).hexdigest(), context, text)


def test_question_version_is_the_stored_one() -> None:
    assert ur.question_version() == STORED_QUESTION_VERSION


def test_the_gate_seed_is_for_this_question_version() -> None:
    seed = (DBT / "seeds" / "unit_reading_gate.csv").read_text().strip().splitlines()
    header = seed[0].split(",")
    rows = [dict(zip(header, line.split(","))) for line in seed[1:]]
    assert {r["question_version"] for r in rows if r["topic_slug"] == ur.TOPIC_SLUG} == {STORED_QUESTION_VERSION}
    assert {r["topic_slug"] for r in rows} <= {ur.TOPIC_SLUG, *ur.TOPICS}
    for r in rows:
        # A gate describes the readings of one topic's questions as they were worded when it was measured.
        assert r["question_version"] == ur.question_version(r["topic_slug"])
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


# --- #3025: the same four questions for any topic on the topic bar ---


def _choices(question: dict) -> set[str]:
    labels = "public|official|staff_or_applicant|procedure|several_speakers|for|against|concerns_only|no_position|off_topic"
    return set(re.findall(rf"'({labels})'", repr(question)))


def test_data_center_questions_are_untouched_by_the_other_topics() -> None:
    assert ur.questions_for() is ur.QUESTIONS and ur.questions_for(ur.TOPIC_SLUG) is ur.QUESTIONS
    assert ur.question_version(ur.TOPIC_SLUG) == STORED_QUESTION_VERSION
    assert ur.TOPIC_SLUG not in ur.TOPICS


def test_each_topic_has_its_own_question_version() -> None:
    assert {slug: ur.question_version(slug) for slug in ur.TOPICS} == TOPIC_QUESTION_VERSIONS
    assert len({STORED_QUESTION_VERSION, *TOPIC_QUESTION_VERSIONS.values()}) == len(TOPIC_QUESTION_VERSIONS) + 1


@pytest.mark.parametrize("slug", sorted(TOPIC_QUESTION_VERSIONS))
def test_a_topic_changes_only_the_side_and_on_topic_questions(slug: str) -> None:
    asked = ur.questions_for(slug)
    assert list(asked) == list(ur.QUESTIONS)
    # Who is speaking and whether they ask a question do not depend on the topic.
    assert asked["who"] is ur.QUESTIONS["who"] and asked["asks"] is ur.QUESTIONS["asks"]
    assert asked["side"] != ur.QUESTIONS["side"] and asked["on_topic"] != ur.QUESTIONS["on_topic"]
    # The same five sides, so the staging tests and the marts read every topic the same way.
    assert _choices(asked["side"]) == _choices(ur.QUESTIONS["side"])
    assert "data center" not in repr(asked["side"]).lower() + repr(asked["on_topic"]).lower()


def test_every_topic_says_what_each_side_means() -> None:
    for slug, topic in ur.TOPICS.items():
        for words in (topic.subject, topic.side_for, topic.side_against, topic.concerns_only, topic.name, topic.on_topic):
            assert words.strip(), slug
        assert topic.side_for != topic.side_against, slug


def test_an_unknown_topic_is_refused_before_anything_is_sent() -> None:
    with pytest.raises(SystemExit):
        ur.questions_for("not-a-topic")
    with pytest.raises(SystemExit):
        ur.question_version("not-a-topic")


def test_a_job_asks_its_own_topics_questions() -> None:
    rows = [_row("w", "window", "", "a passage"), _row("c", "comment", "", "a comment")]
    jobs, _ = ur.build_jobs(rows, set(), "short-term-rentals")
    window, comment = jobs
    assert {j.topic_slug for j in jobs} == {"short-term-rentals"}
    assert list(window.questions) == ["on_topic"]
    assert comment.questions == ur.questions_for("short-term-rentals")
    # With no topic given, a job is a data center job, as before.
    default, _ = ur.build_jobs(rows, set())
    assert {j.topic_slug for j in default} == {ur.TOPIC_SLUG} and default[1].questions == ur.QUESTIONS


def test_a_reading_is_stored_under_its_topic() -> None:
    pytest.importorskip("psycopg2")
    from llm.typesafe.client import JevResponse

    job = ur.build_jobs([_row("w", "window", "", "a passage")], set(), "traffic-safety")[0][0]
    row = ur.reading_row(job, JevResponse(model="jev-test", answers={}, input_tokens=7, output_tokens=0, raw={}), ur.question_version("traffic-safety"))
    columns = [c.strip() for c in re.search(r"INSERT INTO \S+ \(([^)]+)\)", ur.UPSERT_SQL, re.DOTALL).group(1).split(",")]
    stored = dict(zip(columns, row))
    assert len(row) == len(columns)
    assert (stored["topic_slug"], stored["question_version"]) == ("traffic-safety", TOPIC_QUESTION_VERSIONS["traffic-safety"])
    assert stored["questions_asked"] == ["on_topic"]


def test_the_topics_are_the_scope_seed_and_the_maps_words() -> None:
    seed = (DBT / "seeds" / "unit_reading_scope.csv").read_text().strip().splitlines()
    assert seed[0] == "topic_slug,state_code"
    assert {line.split(",")[0] for line in seed[1:]} == set(ur.TOPICS)
    # The map only asks for unit readings of a topic it has words for (and it never invents a direction for a side).
    words = (DBT.parent / "web_app" / "src" / "components" / "stance" / "unitReadingTopics.ts").read_text()
    listed = set(re.findall(r"^  '([a-z0-9-]+)': ", words, re.MULTILINE))
    assert listed == {ur.TOPIC_SLUG, *ur.TOPICS}


def test_the_topic_gate_measures_windows_apart_and_data_centers_pass_both() -> None:
    # #3025: "is this about the topic?" is measured apart for windows (a passage around a keyword, no speaker) and for
    # speech units (comment, turn, op_speaker_turn, summary_bullet, added up), because most meetings are confirmed by
    # a window alone. Speech units: 85% of at least 20 compared. Windows: 85% of at least 10 compared. Both models
    # that read the on-topic answer hold the same rule.
    rule = (
        "(sum(g.topic_compared) >= (case when bool_and(g.unit_kind = 'window') then 10 else 20 end)"
        " and sum(g.topic_agreed)::numeric / nullif(sum(g.topic_compared), 0) >= 0.85) as publish_topic"
    )
    for model in ("intermediate/int_topic_reading__meeting.sql", "marts/topic_unit_reading.sql"):
        sql = " ".join((DBT / "models" / model).read_text().split())
        assert rule in sql, model
        assert "group by g.topic_slug, g.question_version, g.model, (g.unit_kind = 'window')" in sql, model
        assert "and tg.is_window = (u.unit_kind = 'window')" in sql, model
    # A read unit whose answer may not be used confirms nothing, and its meeting is never called "not the topic".
    meeting = " ".join((DBT / "models" / "intermediate" / "int_topic_reading__meeting.sql").read_text().split())
    assert "count(r.video_id) filter (where not coalesce(tg.publish_topic, false))::integer as units_read_not_usable" in meeting
    assert "when p.max_on_topic_p <= 0.2 and coalesce(p.units_read_not_usable, 0) = 0 then 'not_topic'" in meeting
    seed = (DBT / "seeds" / "unit_reading_gate.csv").read_text().strip().splitlines()
    header = seed[0].split(",")
    rows = [dict(zip(header, line.split(","))) for line in seed[1:]]
    for r in rows:
        assert int(r["topic_agreed"]) <= int(r["topic_compared"]) <= int(r["units_labelled"])
    mine = [r for r in rows if r["topic_slug"] == ur.TOPIC_SLUG and r["question_version"] == STORED_QUESTION_VERSION]
    # The data center map was built on these readings, windows included: both gates must hold, or the map would change.
    for is_window, least in ((False, 20), (True, 10)):
        group = [r for r in mine if (r["unit_kind"] == "window") == is_window]
        compared, agreed = sum(int(r["topic_compared"]) for r in group), sum(int(r["topic_agreed"]) for r in group)
        assert compared >= least and agreed / compared >= 0.85, (is_window, compared, agreed)


def test_a_topic_that_is_not_read_or_is_below_its_gate_has_no_place_rows() -> None:
    # #3025: a topic cut into units but not read (or below its topic gate) has every meeting "unclear". Its map must
    # keep what it drew before, so the place mart holds a topic and state only once a unit has an on-topic answer.
    sql = " ".join((DBT / "models" / "marts" / "topic_place_reading.sql").read_text().split())
    assert "select distinct u.topic_slug, u.state_code from {{ ref('topic_unit_reading') }} as u where u.about_topic is not null" in sql
    assert "inner join established as e on e.topic_slug = m.topic_slug and e.state_code = m.state_code" in sql
    unit = " ".join((DBT / "models" / "marts" / "topic_unit_reading.sql").read_text().split())
    assert "when not coalesce(tg.publish_topic, false) then null" in unit

