"""Tests for jurisdiction mapping unmapped SQL builders."""

from ingestion.jurisdictions.mapping.queries import (
    build_unmapped_where_asyncpg,
    build_unmapped_where_psycopg,
)


def test_build_unmapped_where_cities_state() -> None:
    sql, params = build_unmapped_where_psycopg("cities", state_code="al")
    assert "incorporated_city" in sql
    assert "NOT COALESCE(has_primary_website" in sql
    assert params == ["al"]


def test_build_unmapped_where_asyncpg_acs_bucket() -> None:
    sql, params, n = build_unmapped_where_asyncpg(
        "towns",
        acs_population_tier="Very Small (<15k)",
        param_start=1,
    )
    assert "acs_population_tier::text = $1" in sql
    assert params == ["Very Small (<15k)"]
    assert n == 2


def test_every_slice_counts_real_governments_only() -> None:
    from ingestion.jurisdictions.mapping.queries import ENTITY_SLICE_WHERE

    for key, where in ENTITY_SLICE_WHERE.items():
        if key == "state":
            continue
        assert where.startswith("is_government AND"), key


def test_township_entity_is_accepted_and_scoped() -> None:
    from ingestion.jurisdictions.mapping.queries import VALID_ENTITIES

    assert "township" in VALID_ENTITIES
    sql, params = build_unmapped_where_psycopg("township", state_code="MN")
    assert "jurisdiction_type = 'township'" in sql
    assert "is_government" in sql
    assert params == ["MN"]


def test_towns_slice_includes_townships_and_is_government_gated() -> None:
    from ingestion.jurisdictions.mapping.queries import ENTITY_SLICE_WHERE

    towns = ENTITY_SLICE_WHERE["towns"]
    assert "jurisdiction_type = 'township'" in towns
    assert towns.startswith("is_government AND")


def test_youtube_towns_slice_leaves_townships_out() -> None:
    from ingestion.jurisdictions.mapping.queries import YOUTUBE_ENTITY_SLICE_WHERE

    assert "township" not in YOUTUBE_ENTITY_SLICE_WHERE["towns"]
