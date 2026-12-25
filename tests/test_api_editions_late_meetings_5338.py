"""Archive and edition summary reconcile late-arriving meetings (#5338)."""

from __future__ import annotations

import api.routes.editions as ed


def _norm(sql: str) -> str:
    return " ".join(sql.lower().split())


def test_list_sql_reconciles_late_meetings_from_weekly_edition_item():
    sql = _norm(ed.LIST_SQL)
    assert "weekly_edition_item" in sql
    assert "'analysed_since'" in sql
    assert "'meetings'" in sql
    assert "source_kind = 'meeting'" in sql
    assert "date_trunc('week', i.occurred_on)::date" in sql
    assert "count(distinct i.source_id)::int" in sql
    assert "count(distinct i.source_id) filter (where i.decision_count is null)::int as held_pending" in sql
    assert "greatest(e.meeting_count, coalesce(h.held_meetings, 0))" in sql
    assert "greatest(e.pending_analysis_count, coalesce(h.held_pending, 0)) as pending_analysis_count" in sql
    assert "(e.is_quiet and coalesce(h.held_meetings, 0) = 0) as is_quiet" in sql
    assert "order by week_start desc" in sql


def test_edition_sql_reconciles_late_meetings_and_last_meeting_week():
    sql = _norm(ed.EDITION_SQL)
    assert "weekly_edition_item" in sql
    assert "'analysed_since'" in sql
    assert "date_trunc('week', i.occurred_on)::date" in sql
    assert "greatest(e.meeting_count, coalesce(h.held_meetings, 0))" in sql
    assert "greatest(e.pending_analysis_count, coalesce(h.held_pending, 0)) as pending_analysis_count" in sql
    assert "(e.is_quiet and coalesce(h.held_meetings, 0) = 0) as is_quiet" in sql
    assert "left join held hm on hm.week_start = m.week_start" in sql
    assert "not m.is_quiet or coalesce(hm.held_meetings, 0) > 0" in sql


def test_lines_sql_includes_late_meetings_and_live_lines_sql_does_not():
    sql = _norm(ed.LINES_SQL)
    assert "union all" in sql
    assert "i.section = 'analysed_since'" in sql
    assert "i.source_kind = 'meeting'" in sql
    assert "date_trunc('week', i.occurred_on)::date = $2" in sql
    assert "not exists" in sql
    assert "distinct on (i.source_id)" in sql
    assert "'meetings'::text as section" in sql
    assert "i.start_time, i.location," in ed.LINES_SQL
    assert "null::text as start_time, null::text as location," in _norm(ed.LINES_LEGACY_SQL)
    assert "analysed_since" not in _norm(ed.LIVE_LINES_SQL)
    assert "weekly_edition_live_item" in _norm(ed.LIVE_LINES_SQL)
    assert "weekly_edition_live_item" in _norm(ed.LIVE_LINES_LEGACY_SQL)
    assert "analysed_since" not in _norm(ed.LIVE_LINES_LEGACY_SQL)
