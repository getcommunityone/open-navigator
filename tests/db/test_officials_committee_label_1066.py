"""Regression test (#1066): state legislature committee rows whose OpenStates org name
is a bare county name (e.g. Alabama's 'Tuscaloosa County' delegation committee) are
labeled as state legislature committees rather than county government officials."""
from __future__ import annotations

import re
from pathlib import Path

import psycopg2
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
STG_OFFICIAL_SQL = REPO_ROOT / "dbt_project/models/staging/stg_openstates__official.sql"


@pytest.mark.db
def test_state_legislature_county_committee_is_labeled_as_committee(seeded_db: str) -> None:
    raw = STG_OFFICIAL_SQL.read_text(encoding="utf-8")
    sql = re.sub(r"\{\{\s*config\(.*?\)\s*\}\}", "", raw, flags=re.DOTALL)
    sql = sql.replace("{{ source('bronze', 'bronze_officials_openstates') }}", "tmp_bronze_officials")
    sql = sql.replace("{{ state_code_to_name('state_code') }}", "'Alabama'::text")

    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TEMP TABLE tmp_bronze_officials (
                    ocd_membership_id text,
                    ocd_person_id text,
                    ocd_organization_id text,
                    ocd_jurisdiction_id text,
                    full_name text,
                    party text,
                    role text,
                    district text,
                    organization_name text,
                    organization_classification text,
                    email text,
                    image text,
                    start_date text,
                    end_date text,
                    synced_at timestamptz
                );
                INSERT INTO tmp_bronze_officials VALUES
                    -- #1066: Alabama state legislature delegation committee named bare 'Tuscaloosa County'
                    ('m1', 'p1', 'o1', 'ocd-jurisdiction/country:us/state:al/government',
                     'Curtis Travis', 'Democratic', 'member', NULL,
                     'Tuscaloosa County', 'committee', NULL, NULL, '2023-01-01', NULL, now()),
                    -- Already clearly named committee stays unchanged
                    ('m2', 'p2', 'o2', 'ocd-jurisdiction/country:us/state:al/government',
                     'Bryan Brinyark', 'Republican', 'member', NULL,
                     'Jefferson County Legislation', 'committee', NULL, NULL, '2023-01-01', NULL, now()),
                    -- Real county government official keeps bare county name
                    ('m3', 'p3', 'o3', 'ocd-jurisdiction/country:us/state:al/county:tuscaloosa/government',
                     'County Commissioner', NULL, 'commissioner', '1',
                     'Tuscaloosa County', 'government', NULL, NULL, '2023-01-01', NULL, now());
                """
            )
            cur.execute(sql)
            by_id = {r[0]: {"full_name": r[4], "jurisdiction": r[9], "chamber": r[10]} for r in cur.fetchall()}

        assert by_id["m1"]["chamber"] == "committee"
        assert by_id["m1"]["jurisdiction"] == "Tuscaloosa County Legislative Delegation (State Legislature Committee)"
        assert by_id["m2"]["jurisdiction"] == "Jefferson County Legislation"
        assert by_id["m3"]["jurisdiction"] == "Tuscaloosa County"
        assert by_id["m3"]["chamber"] == "government"
    finally:
        conn.close()
