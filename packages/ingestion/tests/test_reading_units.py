"""Reading units (#3006): one kind per stretch of a meeting, no overlap, each meeting once, and never a guess."""

from __future__ import annotations

import csv
import hashlib
import re
from datetime import date
from pathlib import Path
from typing import Self

import pytest
import yaml
from ingestion.meetings import reading_units as ru

REPO = Path(__file__).resolve().parents[3]
DBT = REPO / "dbt_project"


def unit(kind: str, start: float | None, end: float | None, text: str = "words about a data center", **kw) -> ru.Unit:
    key = f"s:{start:.3f}" if start is not None else "p:0"
    return ru.Unit(video_id="vid", unit_kind=kind, start_seconds=start, end_seconds=end, unit_text=text, start_key=key, **kw)


def meeting(
    video_id: str, source: str, day: date | None, text: str, *, jid: str | None = "town_1", name: str | None = "Town"
) -> ru.Meeting:
    return ru.Meeting(
        video_id=video_id, source=source, meeting_id=None, jurisdiction_id=jid, jurisdiction_name=name,
        meeting_date=day, meeting_title=None, text=text, transcript_chars=len(text),
    )


# Two transcripts that share no four-word run, and a re-captioned copy of the first.
WORDS_A = " ".join(f"alpha{i}" for i in range(400))
WORDS_B = " ".join(f"bravo{i}" for i in range(400))
WORDS_A_AGAIN = " ".join(f"alpha{i}" for i in range(20, 400)) + " and a closing remark"


def test_regex_is_the_dbt_macros() -> None:
    macro = (DBT / "macros" / "data_center_terms.sql").read_text()
    body = re.search(r"macro data_center_regex\(\) -%}\s*(.+?)\s*{%- endmacro", macro, re.DOTALL).group(1)
    assert ru.DATA_CENTER_REGEX == body.replace(r"\y", r"\b")
    assert ru.says_data_center("a hyperscale campus") and ru.says_data_center("the Data-Center vote")
    assert not ru.says_data_center("the metadata center of the report")


def test_sent_text_is_what_is_hashed_and_keyed() -> None:
    u = unit("comment", 10.0, 20.0, context_before="the chair calls the next speaker")
    assert u.sent_text == "CONTEXT BEFORE:\nthe chair calls the next speaker\n\nSEGMENT:\nwords about a data center"
    same = unit("comment", 10.0, 20.0, context_before="the chair calls the next speaker")
    assert (u.text_sha256, u.reading_unit_id) == (same.text_sha256, same.reading_unit_id)
    # Other words, another kind or another start is another unit; a new end alone is not (the reading keeps its key).
    assert unit("comment", 10.0, 20.0, text="other words").reading_unit_id != u.reading_unit_id
    assert unit("turn", 10.0, 20.0, context_before=u.context_before).reading_unit_id != u.reading_unit_id
    assert unit("comment", 11.0, 20.0, context_before=u.context_before).reading_unit_id != u.reading_unit_id
    assert unit("comment", 10.0, 25.0, context_before=u.context_before).reading_unit_id == u.reading_unit_id


def test_long_unit_is_cut_to_the_cap_before_hashing() -> None:
    long = unit("comment", 0.0, 5.0, text="x" * (ru.MAX_UNIT_CHARS + 500))
    assert long.sent_text.endswith("x" * ru.MAX_UNIT_CHARS)
    assert len(long.sent_text.split("SEGMENT:\n", 1)[1]) == ru.MAX_UNIT_CHARS


@pytest.mark.parametrize(
    ("basis", "in_section", "expected"),
    [
        ("self_intro>turn_marker", False, "introduction"),
        ("chair_call+self_intro>chair_call", False, "introduction"),
        ("chair_call>turn_marker", False, "chair_call"),
        ("turn_marker>turn_marker", True, "comment_section"),
        ("turn_marker>turn_marker", False, "none"),
        ("", False, "none"),
    ],
)
def test_public_needs_evidence(basis: str, in_section: bool, expected: str) -> None:
    assert ru.comment_evidence(basis, in_section) == expected


def test_separate_trims_a_boundary_overlap_and_drops_a_real_one() -> None:
    a, b, c = unit("comment", 0.0, 32.0), unit("comment", 30.0, 60.0), unit("turn", 40.0, 70.0)
    untimed = unit("window", None, None)
    kept, dropped = ru.separate([c, untimed, b, a])
    assert [u.start_seconds for u in kept] == [0.0, 30.0, None]
    assert dropped == 1
    assert a.end_seconds == 30.0 and a.extra["end_seconds_before_trim"] == 32.0
    ru.assert_no_overlap(kept)


def test_overlap_is_refused() -> None:
    with pytest.raises(ValueError, match="overlaps"):
        ru.assert_no_overlap([unit("comment", 0.0, 40.0), unit("turn", 30.0, 60.0)])


def test_text_overlap_tells_the_same_meeting_from_another() -> None:
    assert ru.text_overlap(WORDS_A, WORDS_A_AGAIN) > 0.8
    assert ru.text_overlap(WORDS_A, WORDS_B) == 0.0
    assert ru.text_overlap("", WORDS_A) == 0.0


def test_a_meeting_on_youtube_and_open_publica_is_counted_once() -> None:
    yt = meeting("yt1", "youtube", date(2026, 4, 29), WORDS_A)
    op = meeting("openpublica:1", "openpublica", date(2026, 4, 28), WORDS_A_AGAIN)
    other = meeting("openpublica:2", "openpublica", date(2026, 4, 28), WORDS_B)
    ru.mark_same_meetings([op, other, yt])
    assert (yt.status, op.status, other.status) == ("read", "duplicate", "read")
    assert op.same_meeting_as == "yt1" and op.same_meeting_overlap > 0.8


def test_two_youtube_channels_of_one_city_are_counted_once() -> None:
    # One channel is matched to the government's id, the other only carries its name.
    matched = meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A, jid="town_1", name="Town")
    named = meeting("yt_b", "youtube", date(2025, 7, 14), WORDS_A_AGAIN, jid=None, name="Town")
    ru.mark_same_meetings([named, matched])
    assert (matched.status, named.status) == ("read", "duplicate")
    assert named.same_meeting_as == "yt_a"


def test_same_words_far_apart_or_in_another_place_are_two_meetings() -> None:
    first = meeting("yt_a", "youtube", date(2025, 7, 1), WORDS_A)
    later = meeting("yt_b", "youtube", date(2025, 7, 20), WORDS_A_AGAIN)
    elsewhere = meeting("yt_c", "youtube", date(2025, 7, 1), WORDS_A_AGAIN, jid="town_2", name="Other Town")
    ru.mark_same_meetings([first, later, elsewhere])
    assert {m.status for m in (first, later, elsewhere)} == {"read"}


def test_a_meeting_with_no_date_is_matched_on_wording_alone_at_a_higher_bar() -> None:
    dated = meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A)
    undated_copy = meeting("yt_b", "youtube", None, WORDS_A_AGAIN)
    undated_other = meeting("yt_c", "youtube", None, WORDS_B)
    ru.mark_same_meetings([undated_copy, undated_other, dated])
    assert (dated.status, undated_copy.status, undated_other.status) == ("read", "duplicate", "read")
    assert undated_copy.same_meeting_as == "yt_a"

    # A third of the words in common is the same meeting with dates a day apart, and not without a date.
    partly = " ".join(f"alpha{i}" for i in range(140)) + " " + " ".join(f"charlie{i}" for i in range(260))
    assert ru.SAME_MEETING_OVERLAP < ru.text_overlap(partly, WORDS_A) < ru.SAME_MEETING_OVERLAP_UNDATED
    near, first = meeting("yt_d", "youtube", date(2025, 7, 15), partly), meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A)
    ru.mark_same_meetings([near, first])
    assert sorted((near.status, first.status)) == ["duplicate", "read"]
    no_date, first = meeting("yt_e", "youtube", None, partly), meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A)
    ru.mark_same_meetings([no_date, first])
    assert (no_date.status, first.status) == ("read", "read")


def test_meetings_with_no_place_are_still_compared_with_each_other() -> None:
    a = meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A + " and more words to make this the longer record", jid=None, name=None)
    b = meeting("openpublica:9", "openpublica", date(2025, 7, 15), WORDS_A_AGAIN, jid=None, name=None)
    ru.mark_same_meetings([b, a])
    assert (a.status, b.status) == ("read", "duplicate")


def test_a_child_or_student_said_anywhere_in_what_is_sent_holds_the_unit_back() -> None:
    late = "we live two miles from the site and the noise never stops. " * 20 + "I am a junior at Central High School"
    assert len(late) > 1000 and ru._possible_minor(late, "")
    assert ru._possible_minor("we oppose the rezoning", "I'm 15 years old. " + "the chair thanked the last speaker. " * 12)
    assert not ru._possible_minor("we oppose the data center rezoning near our homes", "the chair called the next speaker")


def test_a_window_with_a_childs_age_grade_or_school_is_held_back_too() -> None:
    # A window has no speaker turns, so it is sent whole: it gets the same check as a comment or a turn. Before
    # #3025's review a window was never checked, and the reader sends every window that is not flagged.
    passages = [
        ru.Passage(passage_index=0, start_seconds=10.0, text="I'm 12 and I cross that road to the elementary school every day"),
        ru.Passage(passage_index=1, start_seconds=400.0, text="the council approved the speed humps on Oak Street"),
        ru.Passage(passage_index=2, start_seconds=None, text="I'm a sophomore at Central High School and I want a stop sign"),
    ]
    windows = ru._window_units("vid", passages, [])
    assert [w.unit_kind for w in windows] == ["window"] * 3
    assert [w.possible_minor for w in windows] == [True, False, True]


def test_a_window_that_starts_inside_a_unit_is_refused() -> None:
    with pytest.raises(ValueError, match="starts inside"):
        ru.assert_no_overlap([unit("comment", 0.0, 40.0), unit("window", 20.0, None)])
    ru.assert_no_overlap([unit("comment", 0.0, 40.0), unit("window", 55.0, None)])


def test_a_held_back_meeting_is_never_the_kept_copy() -> None:
    held = meeting("yt_a", "youtube", date(2025, 7, 14), WORDS_A)
    held.status = "other_state"
    op = meeting("openpublica:1", "openpublica", date(2025, 7, 14), WORDS_A_AGAIN)
    ru.mark_same_meetings([held, op])
    assert (held.status, op.status) == ("other_state", "read")


def test_school_board_by_name_title_or_wording() -> None:
    assert ru.is_school_board("Town School District", "Regular Meeting")
    assert ru.is_school_board("Town", "Board of Education Work Session")
    assert not ru.is_school_board("Town", "City Council Meeting")
    # Titled only "Board Meeting": the wording says what it is.
    school = "the superintendent reported on students and teachers. " * 12 + "the council approved it."
    assert ru.school_board_wording(school)
    assert ru.is_school_board("County", "Board Meeting", school)
    # A council that hears from the superintendent once in a while is not a school board.
    council = "the council and the mayor heard the commission. " * 40 + "the superintendent spoke about students. " * 12
    assert not ru.school_board_wording(council)
    assert not ru.school_board_wording("the superintendent spoke. " * 3)
    assert not ru.school_board_wording(None)


def test_other_state_is_a_hold_only_on_clear_wording() -> None:
    assert ru.other_state("Alabama", {"Tennessee": 6, "Alabama": 1}, {}) == "Tennessee"
    assert ru.other_state("Alabama", {"Tennessee": 2}, {"Tennessee": 2, "Alabama": 4}) is None
    assert ru.other_state("Alabama", {"Tennessee": 3, "Alabama": 2}, {"Alabama": 9, "Tennessee": 3}) is None
    # The whole channel never names the home state and names another often.
    assert ru.other_state("Alabama", {}, {"Michigan": 5}) == "Michigan"
    assert ru.other_state("Alabama", {}, {}) is None


def test_state_mentions_counts_whole_names() -> None:
    counts = ru.state_mentions("Alabama Power serves Alabama; West Virginia is not Virginia alone.")
    assert counts["Alabama"] == 2
    assert counts.get("West Virginia") == 1


def test_bronze_columns_are_the_dbt_sources() -> None:
    staging = yaml.safe_load((DBT / "models" / "staging" / "_staging.yml").read_text())
    tables = {t["name"]: [c["name"] for c in t["columns"]] for src in staging["sources"] for t in src.get("tables", []) if "columns" in t}
    for table in (ru.MEETING_TABLE, ru.UNIT_TABLE):
        name = table.split(".", 1)[1]
        body = re.search(rf"CREATE TABLE IF NOT EXISTS {re.escape(table)} \((.+?)\n\);", ru.DDL, re.DOTALL).group(1)
        created = [m.group(1) for m in re.finditer(r"^\s{4}(\w+)\s+\w+", body, re.MULTILINE) if m.group(1) != "PRIMARY"]
        assert tables[name] == created, name
    # The staging views read only columns the tables have, and never the words or the name a speaker gave.
    unit_view = (DBT / "models" / "staging" / "stg_meeting_reading__unit.sql").read_text()
    assert set(re.findall(r"\bs\.(\w+)", unit_view)) <= set(tables["bronze_meeting_reading_unit"])
    for private in ("unit_text", "context_before", "evidence_text", "intro_name"):
        assert f"s.{private}" not in unit_view
    meeting_view = (DBT / "models" / "staging" / "stg_meeting_reading__meeting.sql").read_text()
    assert set(re.findall(r"\bs\.(\w+)", meeting_view)) <= set(tables["bronze_meeting_reading_meeting"])


def test_statuses_and_kinds_are_the_staging_tests() -> None:
    schema = yaml.safe_load((DBT / "models" / "staging" / "_schema_stg_meeting_reading.yml").read_text())
    models = {m["name"]: {c["name"]: c for c in m["columns"]} for m in schema["models"]}

    def accepted(model: str, column: str) -> list[str]:
        tests = models[model][column]["data_tests"]
        return next(t["accepted_values"]["values"] for t in tests if isinstance(t, dict) and "accepted_values" in t)

    assert set(accepted("stg_meeting_reading__unit", "unit_kind")) == set(ru.UNIT_KINDS)
    assert "read" in accepted("stg_meeting_reading__meeting", "status")
    source = Path(ru.__file__).read_text()
    for status in re.findall(r'm\.status(?:, m\.same_meeting_as, m\.same_meeting_overlap)? = "(\w+)"', source):
        assert status in accepted("stg_meeting_reading__meeting", "status"), status


# --- #3025: the same units for any topic on the topic bar ---

STR = ru.TopicSpec(
    slug="short-term-rentals",
    regex=r"\b(?:short[\s-]+term[\s-]+rental|airbnb)(?:s|es)?\b",
    meetings_sql="", passages_sql="", no_item_sql="",
)


class _Conn:
    """A connection that answers the topic lookup with one stored pattern, and counts the queries it was sent."""

    def __init__(self, row: tuple | None) -> None:
        self.row, self.queries = row, 0

    def cursor(self) -> Self:
        return self

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str, params: dict) -> None:
        self.queries += 1

    def fetchone(self) -> tuple | None:
        return self.row

    def commit(self) -> None:
        return None


def test_a_topic_matches_its_own_words_only() -> None:
    assert STR.says("the Short-Term Rentals ordinance") and STR.says("three Airbnbs on our street")
    assert not STR.says("a hyperscale data center") and not STR.says(None)
    assert STR.postgres_regex == STR.regex.replace(r"\b", r"\y")
    assert STR.no_item_status == "no_topic_item"
    # Data centers keep the words and the status their stored rows carry.
    assert ru.DATA_CENTERS.regex == ru.DATA_CENTER_REGEX
    assert ru.DATA_CENTERS.no_item_status == "no_data_center_item"
    assert ru.DATA_CENTERS.says("a hyperscale campus") and not ru.DATA_CENTERS.says("an airbnb")


def test_data_center_unit_ids_are_the_stored_ones_and_another_topic_gets_its_own() -> None:
    dc = unit("comment", 10.0, 20.0)
    assert dc.topic_slug == ru.TOPIC_SLUG
    # The first form of the id: paid readings point at it, so it must never change.
    assert dc.reading_unit_id == hashlib.md5(f"vid|comment|s:10.000|{dc.text_sha256}".encode()).hexdigest()
    rentals = unit("comment", 10.0, 20.0, topic_slug="short-term-rentals")
    traffic = unit("comment", 10.0, 20.0, topic_slug="traffic-safety")
    # The same words are sent, and they are a unit of each topic that reads them.
    assert rentals.text_sha256 == traffic.text_sha256 == dc.text_sha256
    assert len({dc.reading_unit_id, rentals.reading_unit_id, traffic.reading_unit_id}) == 3


def test_a_long_turn_is_cut_around_the_topics_own_word() -> None:
    filler = "word " * (ru.MAX_UNIT_CHARS // 2)
    text = "the data center vote " + filler + "then the airbnb next door " + filler
    assert len(text) > ru.MAX_UNIT_CHARS
    for_rentals = ru._centre_on_term(text, STR)
    assert len(for_rentals) == ru.MAX_UNIT_CHARS and "airbnb" in for_rentals and "data center" not in for_rentals
    for_data_centers = ru._centre_on_term(text)
    assert for_data_centers.startswith("the data center vote") and "airbnb" not in for_data_centers


def test_topic_spec_reads_the_dbt_pattern_and_refuses_a_topic_it_does_not_cover() -> None:
    conn = _Conn((r"\y(?:short[\s-]+term[\s-]+rental|airbnb)(?:s|es)?\y",))
    spec = ru.topic_spec(conn, "short-term-rentals")
    assert (spec.slug, spec.regex, conn.queries) == ("short-term-rentals", STR.regex, 1)
    assert spec.says("a Short Term Rental permit") and spec.postgres_regex == conn.row[0]
    assert (spec.meetings_sql, spec.passages_sql, spec.no_item_sql) == (
        ru.TOPIC_MEETINGS_SQL, ru.TOPIC_PASSAGES_SQL, ru.TOPIC_NO_ITEM_SQL,
    )
    # Data centers never ask the warehouse: they keep their own marts.
    untouched = _Conn(None)
    assert ru.topic_spec(untouched, ru.TOPIC_SLUG) is ru.DATA_CENTERS and untouched.queries == 0
    with pytest.raises(SystemExit):
        ru.topic_spec(_Conn(None), "not-a-topic")


def test_the_topic_queries_read_the_dbt_models_by_topic_and_state() -> None:
    models = {p.stem for p in (DBT / "models" / "intermediate").glob("int_topic_reading__*.sql")}
    assert {ru.TOPIC_PASSAGE_TABLE.split(".")[1], ru.TOPIC_TABLE.split(".")[1]} <= models
    for sql in (ru.TOPIC_MEETINGS_SQL, ru.TOPIC_PASSAGES_SQL, ru.TOPIC_NO_ITEM_SQL):
        assert "%(topic)s" in sql and "%(state)s" in sql
    assert "%(topic)s" in ru.TOPIC_REGEX_SQL and "%(regex)s" in ru.BULLETS_SQL


def test_every_scoped_topic_has_keywords_to_build_its_pattern() -> None:
    def rows(name: str) -> list[dict[str, str]]:
        with (DBT / "seeds" / name).open(newline="") as fh:
            return list(csv.DictReader(fh))

    scope = rows("unit_reading_scope.csv")
    assert scope and {r["state_code"] for r in scope} == {"AL"}
    assert len({(r["topic_slug"], r["state_code"]) for r in scope}) == len(scope)
    # Data centers have their own words (the dbt macro) and their own marts: they are not in the scope seed.
    assert ru.TOPIC_SLUG not in {r["topic_slug"] for r in scope}
    keywords = {r["query_id"]: r["keywords"] for r in rows("curated_topics.csv")}
    for r in scope:
        assert keywords.get(r["topic_slug"], "").strip(), r["topic_slug"]
