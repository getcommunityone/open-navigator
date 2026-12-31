"""#5906, #5913: which mayors from the US Conference of Mayors may show, run on the real model SQL with made-up people."""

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
    for macro in ("normalize_jurisdiction_label_for_match", "city_match_key", "is_mayor_title"):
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
            "create temp table tmp_bronze_uscm_mayor_election (state_code text, municipality_name text, election_date date,"
            " current_mayor_raw text, winner_raw text, source_url text, copied_at timestamptz)"
        )
        c.execute(
            "create temp table tmp_jurisdictions (jurisdiction_id text, name text, state_code text, state_name text,"
            " website_url text, is_government boolean, jurisdiction_type text, population integer)"
        )
        yield c
    conn.close()


def _mayors(cur) -> list[tuple[str, str, str]]:
    for model in ("stg_uscm__mayor", "stg_uscm__mayor_election"):
        cur.execute(f"create temp view tmp_{model} as " + _render(f"models/staging/{model}.sql"))
    cur.execute("select jurisdiction_id, full_name, title from (" + _render("models/intermediate/int_uscm__mayor.sql") + ") m order by 1")
    return cur.fetchall()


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
        "insert into tmp_jurisdictions values (%s, %s, 'AL', 'Alabama', null, true, %s, null)",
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
    assert _mayors(cur) == [("a", "Ada Example", "Mayor")]


@pytest.mark.db
def test_a_large_city_matches_beside_a_small_place_of_the_same_name(cur) -> None:
    cur.execute("select to_char(current_date + 200, 'MM/DD/YYYY')")
    later = cur.fetchone()[0]
    cur.executemany(
        "insert into tmp_bronze_jurisdictions_municipalities_uscm values ('AL', %s, %s, %s, 'https://example.org', now())",
        [("Bigford", "Ada Example", later), ("Evenford", "Ben Example", later), ("Unknownford", "Cy Example", later)],
    )
    cur.executemany(
        "insert into tmp_jurisdictions values (%s, %s, 'AL', 'Alabama', null, true, %s, %s)",
        [
            ("big", "Bigford", "city", 170000),
            ("small", "Bigford town", "town", 300),
            ("even1", "Evenford", "city", 40000),
            ("even2", "Evenford town", "town", 9000),
            # A place whose size we don't know may be large, so neither one is matched.
            ("known", "Unknownford", "city", 40000),
            ("unknown", "Unknownford town", "town", None),
        ],
    )
    assert _mayors(cur) == [("big", "Ada Example", "Mayor")]


@pytest.mark.db
def test_a_winner_comes_before_the_list_and_a_note_names_no_one(cur) -> None:
    cur.execute("select to_char(current_date + 200, 'MM/DD/YYYY'), 'Mayor, elected ' || to_char(current_date - 40, 'FMMonth YYYY')")
    later, elected = cur.fetchone()
    cur.executemany(
        "insert into tmp_bronze_uscm_mayor_election values ('AL', %s, current_date - %s, %s, %s, 'https://example.org', now())",
        [
            ("Alphaville", 40, "Ada Example", "Ben V. Example"),
            ("Betatown", 40, "Cy Example", "Mayor Cy Example"),
            ("Gammaton", 40, "Dee Example", "Runoff: Dee Example vs. Eli Example 12/1"),
            ("Deltaburg", 40, "Flo Example", None),
            ("Epsilon", 500, "Gus Example", "Hal Example"),
            ("Zetaville", -30, "Ida Example", "Jo Example"),
            ("Etaburg", 400, "Kit Example", "Lou Example"),
            ("Etaburg", 40, "Lou Example", "Appointed by council"),
        ],
    )
    cur.execute(
        "insert into tmp_bronze_jurisdictions_municipalities_uscm values"
        " ('AL', 'Alphaville', 'Ada Example', %s, 'https://example.org', now())",
        (later,),
    )
    names = ["Alphaville", "Betatown", "Gammaton", "Deltaburg", "Epsilon", "Zetaville", "Etaburg"]
    cur.executemany("insert into tmp_jurisdictions values (%s, %s, 'AL', 'Alabama', null, true, 'city', null)", [(n, n) for n in names])
    assert _mayors(cur) == [("Alphaville", "Ben V. Example", elected), ("Betatown", "Cy Example", "Mayor")]


@pytest.mark.db
@pytest.mark.parametrize(
    ("title", "is_mayor"),
    [
        ("Mayor", True),
        ("Mayor, At Large", True),
        ("Mayor, elected November 2026", True),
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


def _columns(cur, table: str) -> list[tuple[str, str, str]]:
    cur.execute(
        "select column_name, data_type, is_nullable from information_schema.columns"
        " where table_schema = 'bronze' and table_name = %s order by ordinal_position",
        (table,),
    )
    return cur.fetchall()


@pytest.mark.db
def test_the_empty_tables_match_what_the_loaders_make(cur) -> None:
    """contact_official reads both tables, so a build creates them empty; the loaders must find the same columns."""
    from ingestion.uscm import mayors
    from scrapers.uscm import election_winners

    env = jinja2.Environment()
    macro = env.from_string((DBT / "macros/ensure_uscm_tables.sql").read_text(encoding="utf-8")).make_module({})
    tables = ("bronze_jurisdictions_municipalities_uscm", "bronze_uscm_mayor_election")
    for table in tables:
        cur.execute(f"alter table if exists bronze.{table} rename to {table}_seeded")
    cur.execute(str(macro.ensure_uscm_tables()))
    from_macro = [_columns(cur, t) for t in tables]
    for table in tables:
        cur.execute(f"alter table bronze.{table} rename to {table}_macro")
    cur.execute(str(mayors._CREATE_SQL))
    cur.execute(election_winners.CREATE_TABLE_SQL)
    assert [_columns(cur, t) for t in tables] == from_macro
    assert all(from_macro)
