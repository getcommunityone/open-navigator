"""#5673 on a real Postgres: a feed is read on two nights, lands in bronze and goes through the dbt models' own SQL
to the town page's table. A headline with a private name, an unsafe one and a football one are left out. Outlet,
headlines and names are test fixtures, not records."""

from __future__ import annotations

from pathlib import Path

import httpx
import jinja2
import psycopg2
import pytest
from ingestion.data_centers.community_events import PoliteFetcher
from ingestion.data_centers.news_feeds import LocalNewsFeed
from ingestion.news import outlet_feeds as of

DBT = Path(__file__).resolve().parents[2] / "dbt_project"
MACROS = ("news_gate", "headline_names_other_state", "local_government_headline",
          "local_public_service_headline", "not_for_a_general_audience")

FEED = LocalNewsFeed(feed_id="thread", outlet="Example Thread", state_code="AL", robots_allowed=True,
                     outlet_key="example-thread", feed_url="https://thread.example.org/feed/")

COUNCIL = "City Council approves rezoning for new homes"
BUDGET = "County approves budget for roads"
HOLIDAY = "City Council approves closing City Hall on New Year's Eve"  # Eve is no person here (#5928)
LEFT_OUT = (
    "City Council votes to name street for football coach",
    "City Council approves Mary Jones rezoning request",  # a private name
    "City Council approves Eve Jones rezoning request",
    "City Council approves zoning for porn shop",  # not for a general audience
)

SERVED_INPUTS = """
    CREATE TABLE stg_jev__news_headline_screen (news_item_id text, is_local_government_action boolean);
    CREATE TABLE int_ia_local_news_site__place (site_key text, jurisdiction_id text);
    CREATE TABLE stg_ia_local_news__site (site_key text, home_site_name text, home_fetched_at timestamptz,
        home_capture_at timestamptz);
    CREATE TABLE news_outlet (website_url text, outlet_name text, outlet_key text);
    CREATE TABLE jurisdictions (jurisdiction_id text, state_code text, state_name text, name text,
        jurisdiction_type text);
    CREATE TABLE news_given_names (name text);
    CREATE TABLE news_given_name_ordinary_words (name text);
    CREATE TABLE news_non_person_names (phrase text);
    CREATE TABLE news_withhold_terms (term text, case_sensitive boolean);
    CREATE TABLE person_government (full_name text, state_code text, is_current boolean);
    CREATE TABLE trending_term_public_figure (term text);

    INSERT INTO int_ia_local_news_site__place VALUES ('thread.example.org', 'town_1');
    INSERT INTO news_outlet VALUES ('https://www.thread.example.org', 'Example Thread', 'example-thread');
    INSERT INTO jurisdictions VALUES ('town_1', 'AL', 'Alabama', 'Exampleville', 'city'),
        ('state_al', 'AL', 'Alabama', 'Alabama', 'state');
    INSERT INTO news_given_names VALUES ('mary'), ('eve');
    INSERT INTO news_given_name_ordinary_words VALUES ('grace');
    INSERT INTO news_non_person_names VALUES ('rural king'), ('new year s eve');
    INSERT INTO news_withhold_terms VALUES ('arrested', false), ('DUI', true);
    INSERT INTO trending_term_public_figure VALUES ('nobody listed');
"""


def _model_sql(path: str) -> str:
    """The dbt model's own SQL with its macros, each ``ref`` a table of the same name."""
    macros = "".join((DBT / "macros" / f"{name}.sql").read_text(encoding="utf-8") for name in MACROS)
    template = jinja2.Environment().from_string(macros + (DBT / "models" / path).read_text(encoding="utf-8"))
    return template.render(ref=lambda name: name, source=lambda schema, name: f"{schema}.{name}",
                           config=lambda **_: "")


@pytest.fixture
def own_db(seeded_db: str):
    """A database of this file's own, so its tables can't meet another test's."""
    base, sep, query = seeded_db.partition("?")
    dsn = f"{base.rsplit('/', 1)[0]}/local_news_5673{sep}{query}"
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("DROP DATABASE IF EXISTS local_news_5673")
        cur.execute("CREATE DATABASE local_news_5673")
    yield dsn
    with admin.cursor() as cur:
        cur.execute("DROP DATABASE local_news_5673 WITH (FORCE)")
    admin.close()


def _rows(dsn: str, sql: str) -> list[tuple]:
    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall() if cur.description else []
    finally:
        conn.close()


def _night(dsn: str, monkeypatch, titles: list[str]) -> of.RunSummary:
    """One night's read of the feed listing ``titles``, through the real fetcher and loader."""
    items = "".join(
        f"<item><title>{t}</title><link>https://thread.example.org/{abs(hash(t))}</link>"
        "<pubDate>Tue, 29 Dec 2026 15:00:00 +0000</pubDate></item>"
        for t in titles
    )

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/feed/":
            return httpx.Response(200, text=f'<rss version="2.0"><channel>{items}</channel></rss>')
        return httpx.Response(404)

    real = httpx.Client
    with monkeypatch.context() as patched:
        patched.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(answer), **kw))
        fetcher = PoliteFetcher(min_interval=0, sleep=lambda _: None)
    return of.run(feeds=[FEED], fetcher=fetcher, dsn=dsn)


@pytest.mark.db
def test_a_feed_story_reaches_the_town_page_and_unsafe_or_private_ones_do_not(own_db: str, monkeypatch) -> None:
    first = _night(own_db, monkeypatch, [COUNCIL, HOLIDAY, *LEFT_OUT])
    assert (first.stories, first.new) == (6, 6)
    seen = _rows(own_db, "SELECT max(last_seen_at) FROM bronze.bronze_news_item")[0][0]

    second = _night(own_db, monkeypatch, [BUDGET, COUNCIL, HOLIDAY, *LEFT_OUT])
    assert (second.stories, second.new) == (7, 1)  # only the budget story is new
    assert _rows(own_db, "SELECT count(*) FROM bronze.bronze_news_item")[0][0] == 7  # bronze keeps every headline

    _rows(own_db, SERVED_INPUTS)
    _rows(own_db, f"CREATE VIEW stg_news_item AS {_model_sql('staging/stg_news_item.sql')}")
    _rows(own_db, f"CREATE VIEW stg_news_item__place_pick AS {_model_sql('staging/stg_news_item__place_pick.sql')}")
    for name in ("news_item", "place_local_news", "place_local_news_check"):
        _rows(own_db, f"CREATE TABLE {name} AS {_model_sql(f'marts/{name}.sql')}")

    served = _rows(own_db, "SELECT title, publisher, jurisdiction_id, archive_url, story_at_precision "
                           "FROM place_local_news ORDER BY title")
    assert served == [
        (HOLIDAY, "Example Thread", "town_1", None, "exact"),
        (COUNCIL, "Example Thread", "town_1", None, "exact"),
        (BUDGET, "Example Thread", "town_1", None, "exact"),
    ]
    [(place, checked_at, state_code, state)] = _rows(own_db, "SELECT * FROM place_local_news_check")
    assert (place, state_code, state) == ("town_1", "AL", "Alabama")
    assert checked_at > seen  # the second night's read


@pytest.mark.db
def test_a_link_two_sources_found_is_one_story_with_the_first_ones_id_5693(own_db: str, monkeypatch) -> None:
    _night(own_db, monkeypatch, [COUNCIL])
    [(link, first)] = _rows(own_db, "SELECT url, news_item_id FROM bronze.bronze_news_item")
    # Another source finds the same link later, with its own title and topic, and an id that sorts before the first one.
    _rows(own_db, f"""
        INSERT INTO bronze.bronze_news_item (news_item_id, source, media_type, url, title, raw, first_seen_at, last_seen_at)
        VALUES ('0', 'other_source', 'article', '{link}', 'Another title', '{{"topic_query_ids": ["7"]}}',
                now() + interval '1 day', now() + interval '2 days')""")
    _rows(own_db, f"CREATE VIEW stg_news_item AS {_model_sql('staging/stg_news_item.sql')}")
    _rows(own_db, f"CREATE TABLE news_item AS {_model_sql('marts/news_item.sql')}")
    assert _rows(own_db, "SELECT news_item_id, title, source, sources, topic_query_ids, last_seen_at > now() FROM news_item") == [
        (first, COUNCIL, "outlet_rss", ["other_source", "outlet_rss"], ["7"], True),
    ]
