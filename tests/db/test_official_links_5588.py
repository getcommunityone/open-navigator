"""public_service_link's found links (#5588): the rendered dbt models on a real Postgres (tests/db/conftest.py).

Every place, host and link here is a test-only stand-in on a reserved or made-up name.
"""

from __future__ import annotations

import csv
from datetime import UTC, date, datetime
from pathlib import Path

import jinja2
import psycopg2
import pytest

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MODELS = {
    "stg_jurisdiction_page_link": "staging",
    "int_public_service_link__found": "intermediate",
    "public_service_link": "marts",
}
READ_ON = date(2026, 12, 16)
SITE = "https://www.testville.gov/"
MUNICODE = "https://library.municode.com/zz/testville/codes/code_of_ordinances"


def _model(name: str) -> str:
    """The model's SELECT, with the new models inside it and every other table as a temporary one."""
    env = jinja2.Environment()

    def ref(other: str) -> str:
        return f"({_model(other)})" if other in MODELS else f"tmp_{other}"

    context = {"config": lambda **_k: "", "ref": ref, "source": lambda _schema, table: f"tmp_{table}"}
    for macro in ("official_link_rules.sql", "state_code_to_name.sql"):
        module = env.from_string((DBT / "macros" / macro).read_text(encoding="utf-8")).make_module(context)
        context.update({k: v for k, v in vars(module).items() if not k.startswith("_")})
    return env.from_string((DBT / f"models/{MODELS[name]}/{name}.sql").read_text(encoding="utf-8")).render(**context)


PLACES = [  # id, name, type, state, website
    ("testville_1", "Testville", "city", "ZZ", SITE),
    ("other_1", "Otherburg", "city", "ZZ", "https://otherburg.gov/"),
    ("testville_county_1", "Testville County", "county", "ZZ", "https://testvillecounty.gov/"),
]


@pytest.fixture
def cur(seeded_db: str):
    conn = psycopg2.connect(seeded_db)
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TEMP TABLE tmp_jurisdictions (jurisdiction_id text, name text, jurisdiction_type text,
                    state_code text, website_url text, is_government boolean default true);
                CREATE TEMP TABLE tmp_bronze_jurisdiction_page_link (jurisdiction_id text, kind text, url text,
                    link_text text, found_on text, surveyed_at timestamptz);
                CREATE TEMP TABLE tmp_public_service_link_curated (state_code text, jurisdiction_id text, service text,
                    service_name text, portal_url text, source_url text, steps text, documents text, fees_text text,
                    phone text, checked_date date, notes text);
                """
            )
            _places(cursor, *PLACES)
            yield cursor
    finally:
        conn.close()


def _places(cur, *rows) -> None:
    cur.executemany(
        "INSERT INTO tmp_jurisdictions (jurisdiction_id, name, jurisdiction_type, state_code, website_url) "
        "VALUES (%s,%s,%s,%s,%s)", rows)


def _link(cur, url: str, text: str = "Municipal Code", jid: str = "testville_1", kind: str = "code", on: str = SITE):
    cur.execute("INSERT INTO tmp_bronze_jurisdiction_page_link VALUES (%s,%s,%s,%s,%s,%s)",
                (jid, kind, url, text, on, datetime(2026, 12, 16, 12, tzinfo=UTC)))


def _curated(cur, jid: str | None, service: str, name: str) -> None:
    cur.execute(
        "INSERT INTO tmp_public_service_link_curated VALUES ('ZZ',%s,%s,%s,%s,%s,'One. | Two.',null,null,null,%s,null)",
        (jid, service, name, SITE + "hand", SITE + "hand", date(2026, 12, 29)))


def _row(cur) -> tuple[str | None, str, str]:
    cur.execute(f"SELECT service_name, portal_url, source_url FROM ({_model('int_public_service_link__found')}) AS m")
    (row,) = cur.fetchall()
    return row


def _found(cur) -> dict[tuple[str, str], str]:
    cur.execute(f"SELECT jurisdiction_id, service, portal_url FROM ({_model('int_public_service_link__found')}) AS m")
    return {(jid, service): url for jid, service, url in cur.fetchall()}


@pytest.mark.db
@pytest.mark.parametrize("url", [
    MUNICODE,
    "https://codelibrary.amlegal.com/codes/testville/latest/overview",
    "https://www.codepublishing.com/ZZ/Testville",
    "https://ecode360.com/TE1234",
    "https://testville.municipal.codes/",
    "https://testville.municipalcodeonline.com/book?type=ordinances",
    SITE + "city-clerk/municipal-code",
])
def test_a_code_publisher_or_the_governments_own_site_is_kept(cur, url):
    _link(cur, url)
    assert _found(cur) == {("testville_1", "local_code"): url}


@pytest.mark.db
@pytest.mark.parametrize("url", [
    "https://library.municode.com.example.net/zz/testville/codes/code_of_ordinances",
    "https://notecode360.com/TE1234",
    "https://library.municode.com@example.net/zz/testville/codes/code_of_ordinances",
    "https://www.testville.gov.example.net/municipal-code",
    "https://example.net/library.municode.com/zz/testville",
    "ftp://ecode360.com/TE1234",
])
def test_a_look_alike_host_is_not_kept(cur, url):
    _link(cur, url)
    assert _found(cur) == {}


@pytest.mark.db
@pytest.mark.parametrize("url,text", [
    ("https://library.municode.com/zz/otherburg/codes/code_of_ordinances", "Municipal Code"),  # another place
    ("https://library.municode.com/yy/testville/codes/code_of_ordinances", "Municipal Code"),  # another state
    ("https://library.municode.com/zz/testville_county/codes/code_of_ordinances", "Municipal Code"),  # its county
    ("https://ecode360.com/OT1234", "Municipal Code"),
    (SITE + "code", "Code"),  # often code enforcement
    (SITE + "code-enforcement/code", "Municipal Code"),
    (SITE + "2026/03/04/municipal-code", "Municipal Code"),
])
def test_another_places_code_or_an_unclear_page_is_not_kept(cur, url, text):
    _link(cur, url, text)
    assert _found(cur) == {}


@pytest.mark.db
def test_a_link_from_a_page_that_is_not_the_governments_is_not_kept(cur):
    _link(cur, "https://ecode360.com/TE1234", on="https://chamber.example.net/")
    assert _found(cur) == {}


@pytest.mark.db
@pytest.mark.parametrize("url", [
    "https://library.municode.com/zz/testville/munidocs/munidocs?nodeId=agendas",  # meeting papers
    "https://library.municode.com/zz/testville/ordinances/code_of_ordinances",  # laws not yet in the code
    "https://library.municode.com/zz/testville/codes/zoning,_partition_and_subdivision_ordinance",
    "https://library.municode.com/zz/testville/codes/unified_development_code",
    "https://library.municode.com/zz/testville/codes/charter",
    "https://ecode360.com/TE1234/laws",
])
def test_another_book_at_the_publisher_is_not_the_code(cur, url):
    _link(cur, url, "City Ordinances")
    assert _found(cur) == {}


@pytest.mark.db
def test_a_place_with_land_in_its_name_keeps_its_code(cur):
    """"land_" once meant a land development code, and Highland Park lost its own."""
    _places(cur, ("highland_park_1", "Highland Park", "city", "ZZ", "https://highlandpark.gov/"))
    url = "https://library.municode.com/zz/highland_park/codes/code_of_ordinances"
    _link(cur, url, "here", jid="highland_park_1", on="https://highlandpark.gov/")
    assert _found(cur) == {("highland_park_1", "local_code"): url}


@pytest.mark.db
def test_a_municode_link_to_a_chapter_opens_at_the_front_of_the_code(cur):
    _link(cur, MUNICODE + "?nodeId=COOR_CH6AN", "Municipal Code")
    assert _row(cur) == ("Municipal Code", MUNICODE, SITE)


@pytest.mark.db
def test_a_link_to_one_law_is_not_the_code(cur):
    _link(cur, MUNICODE + "?nodeId=CH2AD_DIV16", "read the ordinance")
    _link(cur, MUNICODE + "?nodeId=CH9NOISE", "Noise rules")
    assert _found(cur) == {}


@pytest.mark.db
def test_the_front_page_wins_over_a_section(cur):
    section = "https://ecode360.com/12345678"
    _link(cur, section, "Code of Ordinances")
    assert _found(cur)["testville_1", "local_code"] == section  # still the place's own code, when it is all we have
    _link(cur, "https://ecode360.com/TE1234", "here")
    assert _found(cur)["testville_1", "local_code"] == "https://ecode360.com/TE1234"


@pytest.mark.db
@pytest.mark.parametrize("read,served", [
    # a mailing's code for one inbox ("clerk@example.gov"), a contact number, a session, an ad click, a bot check
    ("https://ecode360.com/TE1234?_cldee=Y2xlcmtAZXhhbXBsZS5nb3Y%3d&recipientid=contact-1&esid=2", "https://ecode360.com/TE1234"),
    ("https://ecode360.com/TE1234?needHash=true&CFID=1&CFTOKEN=2-A&jsessionid=3", "https://ecode360.com/TE1234?needHash=true"),
    ("https://ecode360.com/TE1234?fbclid=IwY2xj_aem", "https://ecode360.com/TE1234"),
    ("https://ecode360.com/TE1234?__cf_chl_rt_tk=a.b-1", "https://ecode360.com/TE1234"),
    (SITE + "index.asp?utm_source=x&SEC=7&utm_medium=y&DE=8", SITE + "index.asp?SEC=7&DE=8"),
    ("https://www.info@www.testville.gov/municipal-code", SITE + "municipal-code"),
    (SITE + "one.aspx?portalId=1&pageId=2", SITE + "one.aspx?portalId=1&pageId=2"),  # the page's own numbers stay
])
def test_what_follows_a_person_or_a_visit_is_cut_from_the_address(cur, read, served):
    _link(cur, read, on=SITE + "?fbclid=abc")
    assert _row(cur) == ("Municipal Code", served, SITE)


@pytest.mark.db
def test_a_page_that_passes_the_reader_on_elsewhere_is_not_kept(cur):
    _link(cur, SITE + "intermediate.asp?link=https://example.net/testville/code")
    assert _found(cur) == {}


@pytest.mark.db
def test_an_address_our_survey_put_together_wrong_is_not_kept(cur):
    _link(cur, SITE + "hall/clerk/hall/clerk/city_code.php", on=SITE + "hall/clerk/agendas.php")
    assert _found(cur) == {}
    _link(cur, SITE + "codes/codes", on=SITE)  # a page may have its folder's name
    assert _found(cur)["testville_1", "local_code"] == SITE + "codes/codes"


@pytest.mark.db
@pytest.mark.parametrize("path,text,kept", [
    ("2001/City-Charter-Code-of-Ordinances", "City Charter & Code of Ordinances", True),  # a page number, not a year
    ("147/Code-of-Ordinances", "Ordinances", True),  # the address says it is the code
    ("147/Ordinances", "Ordinances", False),  # may be a list of new laws
    ("code-enforcement/city-code", "Ordinances", False),
])
def test_an_own_page_counts_when_its_label_or_its_address_says_it_is_the_code(cur, path, text, kept):
    _link(cur, SITE + path, text)
    assert (_found(cur) == {("testville_1", "local_code"): SITE + path}) is kept


@pytest.mark.db
@pytest.mark.parametrize("text,name", [
    ("Municipal Code (opens in a new tab)", "Municipal Code"),
    ("\u00a7 Village Code \u2192", "Village Code"),
    ("Code of Ordinances (Municode)", "Code of Ordinances (Municode)"),
    ("Municipal Code open_in_new", "Municipal Code"),
    ("Charter/Muni Code", "Charter/Muni Code"),
    ("here", None),
])
def test_the_name_is_the_links_own_words_without_arrows(cur, text, name):
    _link(cur, MUNICODE, text)
    assert _row(cur)[0] == name


@pytest.mark.db
def test_two_cities_with_one_address_both_lose_it_and_a_city_keeps_it_over_its_county(cur):
    _places(cur, ("testville_2", "Testville", "city", "ZZ", "https://testville2.gov/"))
    _link(cur, MUNICODE)
    _link(cur, MUNICODE, jid="testville_county_1", on="https://testvillecounty.gov/")
    assert _found(cur) == {("testville_1", "local_code"): MUNICODE}
    _link(cur, MUNICODE, jid="testville_2", on="https://testville2.gov/")
    assert _found(cur) == {}


@pytest.mark.db
def test_the_most_general_service_page_on_the_own_site_wins(cur):
    _link(cur, SITE + "building", "Residential Building Permits", kind="permits")
    _link(cur, SITE + "development/permits", "Permits", kind="permits")
    _link(cur, "https://permits.example.net/", "Permits", kind="permits")
    assert _found(cur) == {("testville_1", "permits"): SITE + "development/permits"}


@pytest.mark.db
def test_a_found_row_has_its_source_and_day_and_nothing_made_up(cur):
    _link(cur, MUNICODE, "Municipal Code", on=SITE + "city-clerk")
    cur.execute(f"SELECT service, service_name, scope, portal_url, source_url, checked_date, steps, documents, fees_text, "
                f"phone, notes, state_code FROM ({_model('public_service_link')}) AS m")
    assert cur.fetchall() == [("local_code", "Municipal Code", "local", MUNICODE, SITE + "city-clerk", READ_ON,
                               None, None, None, None, None, "ZZ")]


@pytest.mark.db
def test_a_hand_checked_row_always_wins_over_a_found_one(cur):
    _link(cur, MUNICODE)
    _link(cur, "https://library.municode.com/zz/otherburg/codes/code_of_ordinances", jid="other_1",
          on="https://otherburg.gov/")
    names = f"SELECT jurisdiction_id, service_name, count(*) OVER () FROM ({_model('public_service_link')}) AS m ORDER BY 1"
    cur.execute(names)
    assert cur.fetchall() == [("other_1", "Municipal Code", 2), ("testville_1", "Municipal Code", 2)]
    _curated(cur, "testville_1", "local_code", "Read by hand")
    cur.execute(names)
    assert cur.fetchall() == [("other_1", "Municipal Code", 2), ("testville_1", "Read by hand", 2)]
    # a hand-read state row wins over a found one too, and the place's own hand-read row over the state's
    _curated(cur, None, "local_code", "Read by hand, state")
    cur.execute(names)
    assert cur.fetchall() == [("other_1", "Read by hand, state", 3), ("testville_1", "Read by hand", 3),
                              ("testville_county_1", "Read by hand, state", 3)]


@pytest.mark.db
def test_a_service_without_a_passed_check_serves_no_found_row(cur):
    """permits links are found by the rules, but none is served until 100 were checked by hand."""
    _link(cur, SITE + "permits", "Permits", kind="permits")
    assert ("testville_1", "permits") in _found(cur)
    cur.execute(f"SELECT count(*) FROM ({_model('public_service_link')}) AS m")
    assert cur.fetchone() == (0,)


@pytest.mark.db
def test_a_links_only_read_keeps_a_governments_other_links(seeded_db):
    from scrapers.discovery.survey_meeting_sources import LINK_TABLE, PgWarehouse

    then, now = datetime(2026, 12, 10, tzinfo=UTC), datetime(2026, 12, 29, tzinfo=UTC)

    def row(jid, kind, path, when):
        return {"jurisdiction_id": jid, "jurisdiction_type": "municipality", "state_code": "ZZ", "kind": kind,
                "url": SITE + path, "link_text": path, "found_on": SITE, "surveyed_at": when}

    wh = PgWarehouse(seeded_db)
    try:
        wh.write_rows([], [row("t5588_a", "code", "code", then), row("t5588_a", "permits", "old-permits", then),
                           row("t5588_b", "trash", "trash", then), row("t5588_b", "officials", "council", then),
                           row("t5588_c", "permits", "permits", then)])
        # a: a new permits page; b: refused us this time; c: not in this read
        assert wh.write_service_links(["t5588_a", "t5588_b"], [row("t5588_a", "permits", "permits", now)]) == 1
        left = wh._all(f"SELECT jurisdiction_id, kind, url, surveyed_at FROM {LINK_TABLE} "
                       "WHERE jurisdiction_id LIKE 't5588%%' ORDER BY 1, 2")
        assert [(r["jurisdiction_id"], r["kind"], r["url"].removeprefix(SITE), r["surveyed_at"]) for r in left] == [
            ("t5588_a", "code", "code", then), ("t5588_a", "permits", "permits", now),
            ("t5588_b", "officials", "council", then), ("t5588_c", "permits", "permits", then)]
    finally:
        wh._conn.close()


def test_the_hand_read_rows_name_their_page_and_day():
    with open(DBT / "seeds/public_service_link_curated.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = [(r["state_code"], r["jurisdiction_id"], r["service"]) for r in rows]
    assert len(keys) == len(set(keys))
    assert all(r["source_url"].startswith("https://") and date.fromisoformat(r["checked_date"]) for r in rows)
    have = {(r["jurisdiction_id"], r["service"]) for r in rows}
    for place in ("tuscaloosa_0177256", "auburn_0103076"):
        assert {(place, s) for s in ("permits", "business_license", "trash", "short_term_rental")} <= have
    assert {(p, "permits") for p in ("phenix_city_0159472", "birmingham_0107000", "stillwater_4070300")} <= have
