"""backfill_transcripts --skip-jev-meta-below: the opt-in caption gate on the Jev metadata keep-score (#662).

No database or network: the cursor is a stub that records the SQL it is given.
"""

from __future__ import annotations

from typing import Any

import pytest
from scrapers.youtube import backfill_transcripts as bt


class _Cursor:
    def __init__(self, regclass: Any = None) -> None:
        self.sql = ""
        self.params: list[Any] = []
        self.regclass = regclass

    def execute(self, sql: str, params: list[Any]) -> None:
        self.sql, self.params = sql, params

    def fetchall(self) -> list[dict]:
        return []

    def fetchone(self) -> tuple:
        return (self.regclass,)

    def close(self) -> None:
        pass


class _Conn:
    def __init__(self, regclass: Any = None) -> None:
        self.cur = _Cursor(regclass)

    def cursor(self, cursor_factory: Any = None) -> _Cursor:
        return self.cur


def test_default_is_off_and_the_query_never_reads_the_meta_screen() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn, limit=5)
    assert bt.JEV_META_TABLE not in conn.cur.sql


def test_the_gate_skips_only_a_scored_row_below_t_and_keeps_title_cues() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn, limit=5, skip_jev_meta_below=0.6)
    sql, params = conn.cur.sql, conn.cur.params
    # a NOT EXISTS over the screen: a video with no screen row is never left out
    assert f"OR NOT EXISTS (SELECT 1 FROM {bt.JEV_META_TABLE} m WHERE m.video_id = u.video_id" in sql
    # keep-score = P(government_meeting) + P(town_hall)
    assert "(m.meeting_kind_probabilities->>'government_meeting')::float" in sql
    assert "(m.meeting_kind_probabilities->>'town_hall')::float" in sql
    assert ") < %s))" in sql
    assert 0.6 in params
    # a title cue (#664) keeps the video whatever its score
    for cue in ("pre-council", "briefing", "meeting room"):
        assert f"%{cue}%" in params
    # ordering and LIMIT unchanged, LIMIT still last
    assert sql.index(bt.JEV_META_TABLE) < sql.index("ORDER BY (a.video_id IS NOT NULL)")
    assert params[-1] == 5


def test_placeholders_match_params() -> None:
    conn = _Conn()
    bt.get_events_missing_transcripts(conn, states=["AL"], limit=3, skip_jev_meta_below=0.4, video_ids=["dQw4w9WgXcQ"])
    assert conn.cur.sql.count("%s") == len(conn.cur.params)


def test_the_clause_is_one_parenthesised_and_term() -> None:
    clause, params = bt.jev_meta_skip_clause(0.6)
    assert clause.startswith(" AND (") and clause.endswith(")")
    assert clause.count("(") == clause.count(")")
    assert params[-1] == pytest.approx(0.6)


@pytest.mark.parametrize("regclass, expected", [(None, False), ("bronze.bronze_video_meta_screen_jev", True)])
def test_table_exists_check(regclass: Any, expected: bool) -> None:
    assert bt.jev_meta_table_exists(_Conn(regclass)) is expected


def test_keep_kinds_and_title_cues_match_the_llm_package() -> None:
    llm_screen = pytest.importorskip("llm.typesafe.screen_transcripts")
    llm_keep = pytest.importorskip("llm.typesafe.keep_decision")
    assert bt.JEV_META_KEEP_KIND_KEYS == llm_screen.MEETING_KEEP_KIND_KEYS
    assert bt.JEV_META_TITLE_CUES == llm_keep.META_GOV_MEETING_TITLE_CUES
