"""Data-center story endpoints accept a county scope (#1323)."""

from api.routes.data_centers import (
    JobClaimScope,
    build_agenda_queries,
    build_decision_queries,
    build_scope,
    county_id_match,
)


def test_build_scope_county_geoid_sets_county_level() -> None:
    scope = build_scope("AL", "Homewood", None, "01073")
    assert scope.level == "county"
    assert scope.county_geoid == "01073"
    assert scope.city is None
    assert scope.state_code == "AL"


def test_invalid_county_geoid_is_ignored() -> None:
    scope = build_scope("AL", "Homewood", None, "1073")
    assert scope.level == "city"
    assert scope.county_geoid is None
    assert scope.city == "Homewood"


def test_agenda_and_decision_queries_narrow_by_county_mapping() -> None:
    scope = JobClaimScope(level="county", state_code="AL", county_geoid="01073")
    agenda_sql, agenda_params, _, _ = build_agenda_queries(scope, "all", 10)
    assert "jurisdiction_county" in agenda_sql
    assert "01073" in agenda_params
    decision_sql, decision_params, _, _ = build_decision_queries(scope, 10)
    assert "jurisdiction_county" in decision_sql
    assert "01073" in decision_params


def test_county_id_match_binds_the_geoid() -> None:
    params: list[object] = []
    sql = county_id_match("m.jurisdiction_id", "01073", params)
    assert params == ["01073"]
    assert "jurisdiction_county" in sql
    assert "$1" in sql
