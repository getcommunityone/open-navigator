"""USA Structures near any point set (#2564): hospitals first, data center sites unchanged."""

from __future__ import annotations

from ingestion.data_centers import structures as st
from ingestion.structures import near_points as np_


def _feature(uuid: str, occ: str = "Commercial") -> dict:
    ring = [[-87.5, 33.2], [-87.5, 33.21], [-87.49, 33.21], [-87.5, 33.2]]
    return {
        "type": "Feature",
        "properties": {"UUID": uuid, "OCC_CLS": occ, "SQFEET": 120000.0},
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


def test_hospital_point_set_reads_the_typed_staging_model_not_jsonb():
    ps = np_.POINT_SETS["hospital"]
    sql = ps.select_sql(missing_only=False)
    assert (
        "staging.stg_hifld__location" in sql and "source_dataset = 'hospitals'" in sql
    )
    assert "raw_record" not in sql and "->>" not in sql
    assert ps.candidate_table == "bronze.bronze_hospital_structure_candidate"


def test_missing_only_skips_points_already_in_the_candidate_table():
    ps = np_.POINT_SETS["hospital"]
    sql = ps.select_sql(missing_only=True)
    assert "NOT EXISTS (SELECT 1 FROM bronze.bronze_hospital_structure_candidate" in sql
    assert "c.hifld_hospital_id = p.point_id" in sql
    assert "NOT EXISTS" not in ps.select_sql(missing_only=False)


def test_create_sql_shares_the_building_table_and_keys_candidates_by_point_and_building():
    ddl = np_.POINT_SETS["hospital"].create_sql()
    assert ddl.startswith(st.CREATE_STRUCTURES_SQL)
    assert "PRIMARY KEY (hifld_hospital_id, structure_uuid)" in ddl
    assert (
        "ON CONFLICT (hifld_hospital_id, structure_uuid)"
        in np_.POINT_SETS["hospital"].upsert_candidate_sql()
    )


def test_data_center_point_set_keeps_the_2557_tables():
    ps = np_.POINT_SETS["data_center_site"]
    assert (
        ps.candidate_table == st.CANDIDATES and ps.key_column == "data_center_site_id"
    )
    assert "public.data_center_site" in ps.select_sql(False)
    # the old loader's DDL still creates the same tables
    assert (
        st.CREATE_SQL.startswith(st.CREATE_STRUCTURES_SQL)
        and st.CANDIDATES in st.CREATE_SQL
    )


def test_fetch_point_set_stores_every_candidate_and_keeps_all_occupancies():
    calls: list[tuple[float, float]] = []
    stored: list[tuple[list, list]] = []

    def fetch(lat, lon):
        calls.append((lat, lon))
        return [_feature("b-1", "Residential"), _feature("b-2")] if lat > 33 else []

    n, found = np_.fetch_point_set(
        [("h-1", "33.2", "-87.5"), ("h-2", 30.0, -87.0)],
        fetch,
        lambda s, c: stored.append((s, c)),
        150,
    )
    assert (n, found) == (2, 2) and calls == [(33.2, -87.5), (30.0, -87.0)]
    assert len(stored) == 1  # nothing stored for a point with no buildings
    structures, candidates = stored[0]
    assert [r[0] for r in structures] == ["b-1", "b-2"]
    # the loader keeps every candidate; dbt drops Residential for hospitals
    assert candidates == [("h-1", "b-1", 150), ("h-1", "b-2", 150)]


def test_dry_run_stores_nothing():
    n, found = np_.fetch_point_set(
        [("h-1", 33.2, -87.5)], lambda a, b: [_feature("b-1")], None, 100
    )
    assert (n, found) == (1, 1)
