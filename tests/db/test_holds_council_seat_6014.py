"""#6014: who counts as a council or board member of each kind of government. Runs the real macros on a throwaway Postgres."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2

MACROS = Path(__file__).resolve().parents[2] / "dbt_project/macros"

SEAT = [
    ("county", "County Commissioner (At-Large)"), ("county", "County Council District 2"), ("county", "County Supervisor"),
    ("city", "Council Member"), ("city", "Mayor Pro Tem"), ("city", "DISTRICT 1"), ("town", "Select Board Member"),
    ("school_district", "BOARD MEMBER"), ("school_district", "BOARD VICE-PRESIDENT"), ("school_district", "Trustee"),
    ("school_district", "School Director"), ("school_district", "School Commissioner - Ward 1"),
]
NOT_A_SEAT = [
    ("county", "Election Commissioner"), ("county", "Sheriff"), ("county", "County Court Judge"),
    ("county", "County Council Clerk"), ("city", "City Attorney"), ("city", "District 1 Liaison"), ("town", "Planning Board Member"),
    ("town", "Library Trustee"), ("school_district", "Superintendent"), ("school_district", "Treasurer"),
    ("school_district", None),
]


def test_each_kind_counts_its_own_seats(seeded_db):
    raw = (MACROS / "body_membership.sql").read_text(encoding="utf-8")
    found = [
        re.search(r"\{%\s*macro " + name + r"\(.*?\{%-?\s*endmacro\s*-?%\}", raw, re.DOTALL).group(0)
        for name in ("holds_governing_seat", "holds_council_seat")
    ]
    sql = jinja2.Environment().from_string("\n".join(found) + "{{ holds_council_seat('t.title', 't.kind') }}").render()
    with psycopg2.connect(seeded_db) as conn, conn.cursor() as cur:
        pairs = SEAT + NOT_A_SEAT
        cur.execute(
            f"select t.kind, t.title, coalesce({sql}, false) from unnest(%s::text[], %s::text[]) as t(kind, title)",
            ([k for k, _ in pairs], [t for _, t in pairs]),
        )
        got = {(k, t): seat for k, t, seat in cur.fetchall()}
    assert [p for p in SEAT if not got[p]] == []
    assert [p for p in NOT_A_SEAT if got[p]] == []
