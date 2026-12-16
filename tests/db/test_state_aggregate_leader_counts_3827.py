"""jurisdiction_state_aggregate counts distinct leaders per city, state and nation from one sort (#3827)."""

from __future__ import annotations

import random
import re
from pathlib import Path

import jinja2
import psycopg2
import pytest

pytestmark = pytest.mark.db

MODEL = Path(__file__).resolve().parents[2] / "dbt_project/models/marts/jurisdiction_state_aggregate.sql"


def leader_ctes() -> str:
    raw = re.search(r"^leader_place_stats AS MATERIALIZED \(.*?(?=^bill_stats AS \()", MODEL.read_text("utf-8"), re.DOTALL | re.MULTILINE)
    return "WITH " + jinja2.Template(raw.group(0)).render(ref=lambda n: f"t_{n}").rstrip().rstrip(",")


def test_leader_counts_equal_count_distinct(seeded_db):
    rng = random.Random(3827)
    people = [None, *(f"p{i}" for i in range(25))]
    rows = [
        (rng.choice(people), rng.choice(["AL", "GA", "TX", None]), rng.choice(["mobile", "athens", "macon", None]),
         *(rng.random() < 0.3 for _ in range(4)))
        for _ in range(600)
    ]
    flags = "(is_officer OR is_director_trustee OR is_key_employee OR is_institutional_trustee)"
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE t_mdm_bridge_person_organization (officer_person_uid text, state_code text,"
                        " city_norm text, is_officer bool, is_director_trustee bool, is_key_employee bool,"
                        " is_institutional_trustee bool)")
            cur.executemany("INSERT INTO t_mdm_bridge_person_organization VALUES (%s,%s,%s,%s,%s,%s,%s)", rows)

            def both(new: str, old: str):
                cur.execute(f"{leader_ctes()} {new}")
                got = {r[:-1]: int(r[-1]) for r in cur.fetchall()}
                cur.execute(old.format("count(distinct officer_person_uid) FROM t_mdm_bridge_person_organization", flags))
                # A place whose only rows have no person id counts 0, or has no row: the same thing to the model.
                want = {r[:-1]: r[-1] for r in cur.fetchall() if r[-1]}
                assert want and got == want

            both("SELECT state_code, city_norm, board_count FROM leader_board_stats",
                 "SELECT state_code, city_norm, {0} WHERE state_code IS NOT NULL AND {1} GROUP BY 1, 2")
            both("SELECT state_code, board_count FROM leader_board_state_stats",
                 "SELECT state_code, {0} WHERE state_code IS NOT NULL AND {1} GROUP BY 1")
            both("SELECT sum(national_part) FROM leader_place_stats", "SELECT {0} WHERE {1}")
    finally:
        conn.close()
