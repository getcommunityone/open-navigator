"""#5152: which official titles hold a seat on the governing body. Runs the real macro on a throwaway Postgres."""
from __future__ import annotations

import re
from pathlib import Path

import jinja2
import psycopg2

MACRO_SQL = Path(__file__).resolve().parents[2] / "dbt_project/macros/body_membership.sql"

SEAT = [
    "Mayor", "Mayor Pro Tem, Place 5", "Deputy Mayor", "Village Mayor", "Council Member", "City Councilmember, Place 4",
    "Councilman/Councilwoman (mixed by gender)", "City Councilor-at-Large", "Ward City Councillor", "City Council Place 4",
    "Council President", "Alderman", "Alderperson", "Alderman, Place 2", "Selectboard Member", "Select Board Member",
    "Board of Selectmen Member", "Commissioner", "City Commissioner, Place 2", "Village Trustee", "Village President",
]
NOT_A_SEAT = [
    "Justice of the Peace", "Planning Board Member", "Library Trustee", "City Secretary", "City Attorney", "Fire Chief",
    "Cemetery Commissioner", "Planning Commissioner", "Representative Town Meeting Member", "Chief of Staff",
    "Executive Assistant to the Mayor", "Mayor's Chief of Staff", "Chief of Staff for Councilwoman Castillo",
    "Newton Highlands Neighborhood Area Councilor", "Trustee of Public Funds", "Trustee", "Council Clerk", "", None,
]


def test_only_governing_seats_count(seeded_db):
    raw = re.sub(r"\{#.*?#\}", "", MACRO_SQL.read_text(encoding="utf-8"), flags=re.DOTALL)
    match = re.search(r"\{%\s*macro holds_governing_seat\(title\)\s*-?%\}(.*?)\{%-?\s*endmacro", raw, re.DOTALL)
    assert match is not None
    sql = jinja2.Environment().from_string(match.group(1)).render(title="t.title")
    with psycopg2.connect(seeded_db) as conn, conn.cursor() as cur:
        cur.execute(f"select t.title, {sql} from unnest(%s::text[]) as t(title)", (SEAT + NOT_A_SEAT,))
        got = dict(cur.fetchall())
    assert [t for t in SEAT if not got[t]] == []
    assert [t for t in NOT_A_SEAT if got[t]] == []
