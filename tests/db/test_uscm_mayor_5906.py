"""#5906: which mayors on the US Conference of Mayors' list may show, run on the real model SQL with made-up people."""

from __future__ import annotations

from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"


def _render(path: str) -> str:
    env = jinja2.Environment()
    ctx = {
        "config": lambda **_k: "",
        "ref": lambda name: f"tmp_{name}",
        "source": lambda _schema, name: f"tmp_{name}",
    }
    for macro in ("normalize_jurisdiction_label_for_match", "is_mayor_title"):
        module = env.from_string((DBT / f"macros/{macro}.sql").read_text(encoding="utf-8")).make_module(ctx)
        ctx[macro] = getattr(module, macro)
    return env.from_string(path if "{{" in path else (DBT / path).read_text(encoding="utf-8")).render(**ctx)


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    with conn, conn.cursor() as c:
        c.execute(
            "create temp table tmp_bronze_jurisdictions_municipalities_uscm"
            " (state_code text, municipality_name text, mayor_name text, next_election_raw text, source_url text, scraped_at timestamptz)"
        )
        c.execute(
            "create temp table tmp_jurisdictions (jurisdiction_id text, name text, state_code text, state_name text,"
            " website_url text, is_government boolean, jurisdiction_type text)"
        )
        yield c
    conn.close()


@pytest.mark.db
def test_only_a_mayor_still_in_term_with_one_matching_city_is_kept(cur) -> None:
    cur.execute("select to_char(current_date + 200, 'MM/DD/YYYY'), to_char(current_date - 5, 'MM/DD/YYYY')")
    later, passed = cur.fetchone()
    cur.executemany(
        "insert into tmp_bronze_jurisdictions_municipalities_uscm values ('AL', %s, %s, %s, 'https://example.org', now() - %s::interval)",
        [
            ("Alphaville", "Ada Example", later, "1 hour"),
            ("Betatown", "Ben Example", passed, "1 hour"),
            ("Gammaton", "Cy Example", "TBD", "1 hour"),
            ("Deltaburg", "Vacant", later, "1 hour"),
            ("Twinford", "Dee Example", later, "1 hour"),
            ("Oldport", "Eli Example", later, "90 days"),
            ("Nowhere", "Flo Example", later, "1 hour"),
        ],
    )
    cur.executemany(
        "insert into tmp_jurisdictions values (%s, %s, 'AL', 'Alabama', null, true, %s)",
        [
            ("a", "City of Alphaville", "city"),
            ("a2", "Alphaville County", "county"),
            ("b", "Betatown", "city"),
            ("g", "Gammaton", "city"),
            ("d", "Deltaburg", "city"),
            ("t1", "Twinford", "city"),
            ("t2", "Twinford town", "town"),
            ("o", "Oldport", "city"),
        ],
    )
    cur.execute("create temp view tmp_stg_uscm__mayor as " + _render("models/staging/stg_uscm__mayor.sql"))
    cur.execute("select jurisdiction_id, full_name, title from (" + _render("models/intermediate/int_uscm__mayor.sql") + ") m")
    assert cur.fetchall() == [("a", "Ada Example", "Mayor")]


@pytest.mark.db
@pytest.mark.parametrize(
    ("title", "is_mayor"),
    [
        ("Mayor", True),
        ("Mayor, At Large", True),
        ("mayor", True),
        ("Vice Mayor", False),
        ("Mayor Pro Tem", False),
        ("Mayor Pro-Tempore", False),
        ("Deputy Mayor", False),
        ("Chief of Staff to the Mayor", False),
        ("Council Member", False),
    ],
)
def test_the_mayors_own_seat(cur, title: str, is_mayor: bool) -> None:
    cur.execute("select " + _render("{{ is_mayor_title('t') }}") + " from (select %s::text as t) x", (title,))
    assert cur.fetchone()[0] is is_mayor
