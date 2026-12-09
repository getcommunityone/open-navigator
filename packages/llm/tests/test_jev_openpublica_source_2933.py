"""Jev meeting screens read Open Publica transcripts with ``--source openpublica`` (#2933).

No database and no network: SQL builders, the key helpers, the parsers and a fake connection.
"""

from __future__ import annotations

from typing import Any

import pytest
from llm.typesafe import screen_propositions as sp
from llm.typesafe import screen_transcripts as st
from llm.typesafe import topic_lean as tl
from llm.typesafe import transcript_source as ts

TOPIC = tl.TOPICS["pickleball"]


def test_key_helpers_round_trip() -> None:
    key = ts.openpublica_key("6b0d")
    assert key == "openpublica:6b0d"
    assert ts.is_openpublica_key(key) and not ts.is_openpublica_key("dQw4w9WgXcQ")
    assert ts.meeting_id_of(key) == "6b0d"


def test_unknown_source_is_refused() -> None:
    with pytest.raises(ValueError):
        ts.check_source("vimeo")


# --- topic lean --------------------------------------------------------------------------------------------------


def test_topic_lean_default_is_youtube() -> None:
    sql, _ = tl.select_sql(TOPIC, rescreen=True)
    assert "bronze_event_youtube_transcript" in sql and "openpublica" not in sql


def test_topic_lean_openpublica_table_key_and_state() -> None:
    sql, params = tl.select_sql(TOPIC, rescreen=False, states=["al"], source="openpublica")
    assert "bronze.bronze_openpublica_transcript" in sql and "public.meeting_openpublica" in sql
    assert "('openpublica:' || t.meeting_id) AS video_id" in sql
    assert "bronze_event_youtube" not in sql
    assert params[0] == TOPIC.topic_id and ["AL"] in params
    assert tl.question_version(TOPIC) in params  # same question versions as YouTube


def test_topic_lean_loader_dispatches_on_the_key() -> None:
    class Cur:
        def __init__(self) -> None:
            self.sql = ""
            self.params: Any = None

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            self.sql, self.params = sql, params

        def fetchone(self):
            return {"video_id": "openpublica:m1", "raw_text": "Hello there. Second one."}

    cur = Cur()

    class Conn:
        def cursor(self, **_):
            return cur

    row = tl._load_transcript(Conn(), "openpublica:m1")
    assert "bronze_openpublica_transcript" in cur.sql and cur.params["meeting_id"] == "m1"
    assert row["video_id"] == "openpublica:m1"
    assert st._segment_texts(row) == ["Hello there.", "Second one."]


# --- plain screen ------------------------------------------------------------------------------------------------


def test_screen_default_is_youtube() -> None:
    sql, _ = st.select_sql(states=["AL"], jurisdiction_id="", rescreen=True)
    assert "bronze_event_youtube_transcript" in sql and "openpublica" not in sql
    assert st.build_parser().parse_args([]).source == "youtube"


def test_screen_openpublica_cohort_state_and_key() -> None:
    sql, params = st.select_sql(
        states=["AL"], jurisdiction_id="", rescreen=False, cohorts=["data-centers"], source="openpublica"
    )
    assert "bronze.bronze_openpublica_transcript" in sql
    assert "('openpublica:' || t.meeting_id) IN (SELECT video_id FROM public.data_center_meeting_mention)" in sql
    assert ["AL"] in params and st.QUESTION_VERSION in params


def test_screen_openpublica_refuses_analyzed_only() -> None:
    with pytest.raises(ValueError):
        st.select_sql(states=[], jurisdiction_id="", rescreen=True, analyzed_only=True, source="openpublica")


def test_youtube_rows_still_read_captions() -> None:
    row = {"video_id": "dQw4w9WgXcQ", "segments": [{"text": "a b", "start": 0.0}], "raw_text": ""}
    assert st._segment_texts(row) == ["a b"]


# --- propositions ------------------------------------------------------------------------------------------------


class _Cur:
    def __init__(self, log: list) -> None:
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.log.append((sql, params))

    def fetchall(self):
        return [("openpublica:m1",)]


class _Conn:
    def __init__(self) -> None:
        self.log: list = []

    def cursor(self):
        return _Cur(self.log)

    def rollback(self):
        pass


def test_propositions_meetings_openpublica() -> None:
    conn = _Conn()
    assert sp._meetings(conn, 7, 50, "openpublica", ["al"]) == ["openpublica:m1"]
    sql, params = conn.log[0]
    assert "bronze_openpublica_transcript" in sql and "'openpublica:' || t.meeting_id" in sql
    assert params == [7, ["AL"], ["AL"], 50]


def test_propositions_default_unchanged() -> None:
    conn = _Conn()
    sp._meetings(conn, 7, 50)
    assert conn.log[0] == (sp.MEETINGS_SQL, [7, 50])


def test_propositions_youtube_state_filter_param_order() -> None:
    conn = _Conn()
    sp._meetings(conn, 7, 50, "youtube", ["AL"])
    sql, params = conn.log[0]
    assert sql.index("e.state_code = ANY(%s)") < sql.index("topic_transcript_link")
    assert params == [["AL"], 7, 50]


def test_propositions_openpublica_skips_nothing() -> None:
    assert sp._skipped(None, 7, "openpublica") == {k: 0 for k in sp.SKIP_REASONS}


def test_propositions_parser() -> None:
    a = sp.build_parser().parse_args(["--topic", "all", "--source", "openpublica", "--state", "AL", "--dry-run"])
    assert (a.source, a.state, a.topic) == ("openpublica", ["AL"], "all")
    assert sp.build_parser().parse_args(["--topic", "guns"]).source == "youtube"
    assert set(sp.resolve_topics("all")) == set(sp.PROPOSITIONS)
