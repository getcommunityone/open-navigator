"""Regression tests (#1227): health systems and hospitals from religious-order
HIFLD/IRS group exemptions are reclassified out of org_type='church' in
stg_locations__org, stg_hifld__location, and mdm_organization."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
MACRO_HEALTH_SQL = REPO_ROOT / "dbt_project/macros/is_healthcare_org_name.sql"
MACRO_ORG_TYPE_SQL = REPO_ROOT / "dbt_project/macros/canonical_org_type.sql"
MDM_ORG_SQL = REPO_ROOT / "dbt_project/models/marts/mdm_organization.sql"
SINGULAR_TEST_SQL = REPO_ROOT / "dbt_project/tests/assert_mdm_organization_no_health_system_as_church.sql"


def _load_macro(path: Path, name: str):
    env = jinja2.Environment()
    mod = env.from_string(path.read_text(encoding="utf-8")).module
    return getattr(mod, name)


def _render_mdm_organization_sql() -> str:
    is_healthcare = _load_macro(MACRO_HEALTH_SQL, "is_healthcare_org_name")
    env = jinja2.Environment()
    raw = MDM_ORG_SQL.read_text(encoding="utf-8")
    # Strip the top-level {{ config(...) }} block (which contains nested "{{ swap_guard() }}" strings).
    raw = re.sub(r"\A\s*\{\{\s*config\([\s\S]*?\n\s*\)\s*\}\}", "", raw)
    tmpl = env.from_string(raw)
    return tmpl.render(
        ref=lambda name: f"tmp_{name}",
        is_healthcare_org_name=is_healthcare,
        display_org_name=lambda expr: expr,
    )


@pytest.mark.db
def test_mdm_organization_reclassifies_health_systems_from_church(seeded_db: str) -> None:
    """Health systems, hospitals, and clinics from HIFLD Places of Worship become
    healthcare while true churches, hospitality houses, and chaplaincies stay church."""
    mdm_sql = _render_mdm_organization_sql()
    is_healthcare = _load_macro(MACRO_HEALTH_SQL, "is_healthcare_org_name")
    guard_sql = jinja2.Environment().from_string(
        SINGULAR_TEST_SQL.read_text(encoding="utf-8")
    ).render(
        ref=lambda name: f"tmp_{name}",
        is_healthcare_org_name=is_healthcare,
    )

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_int_organizations__clustered (
                    master_org_id text,
                    org_uid text,
                    source_system text,
                    source_pk text,
                    org_name text,
                    org_name_norm text,
                    org_type text,
                    org_subtype text,
                    ein text,
                    city_norm text,
                    state_code text,
                    zip5 text,
                    lat double precision,
                    lon double precision,
                    website text,
                    as_of_year integer
                );
                INSERT INTO tmp_int_organizations__clustered VALUES
                    -- Misclassified health systems / hospitals from HIFLD Places of Worship (#1227)
                    ('m1', 'u1', 'bronze_locations', 'p:1',
                     'Adventist Health System Sunbelt Health Care Corp Group Return',
                     'adventist health system sunbelt health care corp group return',
                     'church', 'place_of_worship', NULL, 'orlando', 'FL', '32803', 28.5, -81.3, NULL, 2024),
                    ('m2', 'u2', 'bronze_locations', 'p:2',
                     '9 11 Health Now Inc', '9 11 health now inc',
                     'church', 'place_of_worship', NULL, 'new york', 'NY', '10001', 40.7, -74.0, NULL, 2024),
                    ('m3', 'u3', 'bronze_locations', 'p:3',
                     'Candler Hospital Incorporated', 'candler hospital incorporated',
                     'church', 'place_of_worship', NULL, 'savannah', 'GA', '31405', 32.0, -81.1, NULL, 2024),
                    ('m4', 'u4', 'bronze_locations', 'p:4',
                     'Jefferson Parish Hospital Service District Number 1',
                     'jefferson parish hospital service district number 1',
                     'church', 'place_of_worship', NULL, 'marrero', 'LA', '70072', 29.9, -90.1, NULL, 2024),
                    ('m5', 'u5', 'bronze_locations', 'p:5',
                     'Mercy Medical Center New Hampton', 'mercy medical center new hampton',
                     'church', 'place_of_worship', NULL, 'new hampton', 'IA', '50659', 43.0, -92.3, NULL, 2024),
                    -- Genuine churches, hospitality houses, chaplaincies, and prayer clinics stay church
                    ('m6', 'u6', 'bronze_locations', 'p:6',
                     'All Faiths Church Of Spirituality And Health',
                     'all faiths church of spirituality and health',
                     'church', 'place_of_worship', NULL, 'austin', 'TX', '78701', 30.2, -97.7, NULL, 2024),
                    ('m7', 'u7', 'bronze_locations', 'p:7',
                     'Bishop Dudley Hospitality House', 'bishop dudley hospitality house',
                     'church', 'place_of_worship', NULL, 'sioux falls', 'SD', '57104', 43.5, -96.7, NULL, 2024),
                    ('m8', 'u8', 'bronze_locations', 'p:8',
                     'Tri-State Hospital Chaplaincy', 'tri-state hospital chaplaincy',
                     'church', 'place_of_worship', NULL, 'evansville', 'IN', '47708', 37.9, -87.5, NULL, 2024),
                    ('m9', 'u9', 'bronze_locations', 'p:9',
                     'All Nations Pentecostal Prayer Clinic', 'all nations pentecostal prayer clinic',
                     'church', 'place_of_worship', NULL, 'atlanta', 'GA', '30303', 33.7, -84.3, NULL, 2024),
                    ('m10', 'u10', 'bronze_locations', 'p:10',
                     'First Baptist Church', 'first baptist church',
                     'church', 'place_of_worship', NULL, 'tuscaloosa', 'AL', '35401', 33.2, -87.5, NULL, 2024);
                """
            )
            cur.execute(f"CREATE TEMP TABLE tmp_mdm_organization AS {mdm_sql}")
            cur.execute("SELECT master_org_id, org_type, org_subtype FROM tmp_mdm_organization")
            rows = {r[0]: (r[1], r[2]) for r in cur.fetchall()}

            assert rows["m1"] == ("healthcare", "healthcare")
            assert rows["m2"] == ("healthcare", "healthcare")
            assert rows["m3"] == ("healthcare", "hospital")
            assert rows["m4"] == ("healthcare", "hospital")
            assert rows["m5"] == ("healthcare", "hospital")

            assert rows["m6"] == ("church", "place_of_worship")
            assert rows["m7"] == ("church", "place_of_worship")
            assert rows["m8"] == ("church", "place_of_worship")
            assert rows["m9"] == ("church", "place_of_worship")
            assert rows["m10"] == ("church", "place_of_worship")

            # Singular dbt test must return 0 offending rows.
            cur.execute(guard_sql)
            assert cur.fetchall() == []
    finally:
        conn.close()
