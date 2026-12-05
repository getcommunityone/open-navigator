"""Pure parts of the gated-meeting cleanup (#1771): statements, order, refusal. No database."""

from __future__ import annotations

import pytest
from ingestion.youtube import purge_gated_meetings as pg


def _targets():
    return pg.build_targets(
        fk_children=[("event_person", "analysis_id"), ("event_organization", "first_seen_analysis_id"),
                     ("event_organization", "last_seen_analysis_id"), ("event_decision", "analysis_id")],
        meeting_key_tables=["meeting_document"],
        decision_key_tables=["event_decision", "decision_speakers"],
        video_key_tables=["event_documents", "meeting_body"],
    )


def test_parent_comes_last():
    order = [t.table for t in _targets()]
    assert order[-1] == "event_meeting"
    assert order.count("event_meeting") == 1


def test_decision_keyed_tables_go_before_event_decision_and_meeting_keyed():
    order = [(t.table, t.column) for t in _targets()]
    assert order.index(("decision_speakers", "event_decision_id")) < order.index(("event_decision", "analysis_id"))
    assert ("event_decision", "event_decision_id") not in order
    assert order.index(("event_person", "analysis_id")) < order.index(("event_documents", "video_id"))


def test_each_fk_column_of_a_table_gets_its_own_statement():
    order = [(t.table, t.column) for t in _targets()]
    assert ("event_organization", "first_seen_analysis_id") in order
    assert ("event_organization", "last_seen_analysis_id") in order


def test_removal_statements_are_schema_qualified_and_scoped_to_the_gate():
    for t in _targets():
        stmt, count = t.delete_sql(), t.count_sql()
        assert stmt.startswith(f"DELETE FROM gold.{t.table} WHERE {t.column} IN (")
        assert count.startswith(f"SELECT count(*) FROM gold.{t.table} WHERE")
        assert "bronze.bronze_youtube_channel_classification" in stmt
        assert "is_junk IS TRUE OR is_government IS FALSE" in stmt


def test_only_gold_tables_are_the_target_of_a_removal():
    for t in _targets():
        assert t.delete_sql().split()[2].startswith("gold.")


def test_count_statements_are_selects_only():
    for t in _targets():
        sql = t.count_sql().upper()
        assert sql.startswith("SELECT") and "DELETE" not in sql


def test_skip_table_is_honoured_but_never_skips_the_parent():
    t = pg.build_targets(fk_children=[], meeting_key_tables=[], decision_key_tables=[],
                         video_key_tables=["event_documents"], skip=frozenset({"event_documents", "event_meeting"}))
    assert [x.table for x in t] == ["event_meeting"]


@pytest.mark.parametrize("url,expected", [
    ("postgresql://u:p@localhost:5433/open_navigator", True),
    ("postgresql://u:p@127.0.0.1:5433/x", True),
    ("postgresql://u:p@db.example.com:5432/x?host=localhost", False),
    ("postgresql://u:p@localhost.evil.com/x", False),
    ("not a url", False),
])
def test_is_local_url(url, expected):
    assert pg.is_local_url(url) is expected


def test_refuses_non_local_default_target():
    with pytest.raises(SystemExit):
        pg.resolve_target_url({pg.DEFAULT_URL_ENV: "postgresql://u:p@ep-x.neon.tech/db"}, None)


def test_default_is_local_and_explicit_env_name_may_point_elsewhere():
    assert pg.resolve_target_url({pg.DEFAULT_URL_ENV: "postgresql://u:p@localhost:5433/db"}, None).endswith("/db")
    env = {"OTHER": "postgresql://u:p@remote.example.com/db"}
    assert pg.resolve_target_url(env, "OTHER").startswith("postgresql://")
    with pytest.raises(SystemExit):
        pg.resolve_target_url(env, "MISSING")


def test_unset_default_exits_with_clear_error():
    with pytest.raises(SystemExit, match="NEON_DATABASE_URL_DEV"):
        pg.resolve_target_url({}, None)


def test_a_url_with_a_host_parameter_is_not_local():
    from ingestion.youtube.purge_gated_meetings import is_local_url

    assert not is_local_url("postgresql://u@localhost/db?host=remote.example.com")
    assert not is_local_url("postgresql://u@localhost/db?hostaddr=10.0.0.5")


def test_child_rows_point_at_the_parent_rows_that_go():
    from ingestion.youtube.purge_gated_meetings import child_rows_sql

    sql = child_rows_sql("data_center_comment_place", "data_center_comment_id", "data_center_comment",
                         "data_center_comment_id", "video_id IN (SELECT 1)")
    assert sql == ("data_center_comment_id IN (SELECT data_center_comment_id FROM gold.data_center_comment "
                   "WHERE video_id IN (SELECT 1))")


def test_child_targets_walks_down_and_puts_the_deepest_first():
    from ingestion.youtube.purge_gated_meetings import child_targets

    class Cur:
        def __init__(self):
            self.rows = []

        def execute(self, sql, params=None):
            self.rows = {"a": [("b", "a_id", "id")], "b": [("c", "b_id", "id")]}.get(params[0], [])

        def fetchall(self):
            return self.rows

    out = child_targets(Cur(), "a", "x = 1")
    assert [t for t, _ in out] == ["c", "b"]
