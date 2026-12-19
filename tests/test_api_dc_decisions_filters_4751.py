"""Year and relevance query filters on GET /api/data-centers/decisions (#4751)."""

from api.routes.data_centers import (
    DataCenterDecision,
    DataCenterDecisionCounts,
    JobClaimScope,
    build_decision_queries,
    decision_headlines_sql,
    mark_decision_relevance,
)


def test_build_decision_queries_filters_by_year():
    scope = JobClaimScope(level="state", state_code="GA", state="Georgia", city=None)
    counts_sql, params, items_sql, item_params = build_decision_queries(scope, 20, year=2025)
    assert "EXTRACT(YEAR FROM d.meeting_date)::int = $2" in counts_sql
    assert "EXTRACT(YEAR FROM d.meeting_date)::int = $2" in items_sql
    assert params == ["GA", 2025]
    assert item_params == ["GA", 2025, 20]


def test_build_decision_queries_omits_year_when_none():
    scope = JobClaimScope(level="national", state_code=None, state=None, city=None)
    counts_sql, params, items_sql, item_params = build_decision_queries(scope, 10)
    assert "EXTRACT(YEAR" not in counts_sql
    assert "EXTRACT(YEAR" not in items_sql
    assert params == []
    assert item_params == [10]


def test_decision_headlines_sql_filters_by_year():
    scope = JobClaimScope(level="state", state_code="VA", state="Virginia", city=None)
    sql, params = decision_headlines_sql(scope, year=2024)
    assert "EXTRACT(YEAR FROM d.meeting_date)::int = $2" in sql
    assert params == ["VA", 2024]


def test_mark_decision_relevance_supports_filtering():
    counts = DataCenterDecisionCounts()
    items = [
        DataCenterDecision(data_center_decision_id="1", contested=False, headline="Approve rezoning for hyperscale data center"),
        DataCenterDecision(data_center_decision_id="2", contested=False, headline="Adopt annual budget mentioning data centers"),
    ]
    mark_decision_relevance(counts, items, [it.headline for it in items])
    on_topic = [it for it in items if it.relevance == "on_topic"]
    in_passing = [it for it in items if it.relevance == "in_passing"]
    assert counts.on_topic == len(on_topic)
    assert counts.in_passing == len(in_passing)
    assert len(on_topic) + len(in_passing) == 2
