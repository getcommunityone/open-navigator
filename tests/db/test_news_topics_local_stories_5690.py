"""#5690: GET /api/news?topics=… returns no local story that isn't about one of the asked topics.

Runs the route's own SQL (``build_local_news_query``) with asyncpg over TEMP tables. Places and headlines are made up.
"""

from __future__ import annotations

import asyncio

import asyncpg
import pytest

from api.routes.news import build_local_news_query, county_of_place

PLACE = "testville_0100000"

SETUP = f"""
CREATE TEMP TABLE jurisdictions (jurisdiction_id text, name text);
INSERT INTO jurisdictions VALUES ('{PLACE}', 'Testville'), ('otherton_0100001', 'Otherton');
CREATE TEMP TABLE news_story (news_story_id text, news_item_id text, topic_slug text);
CREATE TEMP TABLE place_local_news (
    place_local_news_id text, news_item_id text, title text, match_text text, url text, archive_url text, site_key text,
    publisher text, author text, story_at timestamptz, story_at_precision text, state_code text, jurisdiction_id text
);
INSERT INTO place_local_news
SELECT id, item, title, 'council', 'https://example.org/' || id, NULL, 'testville_news', 'Testville News', NULL,
       now() - interval '1 day', 'day', 'AL', place
FROM (VALUES
    ('safety', 'i1', 'Council votes on police radios', '{PLACE}'),
    ('zoning', 'i2', 'Council votes on zoning map', '{PLACE}'),
    ('unknown', 'i3', 'Council sets meeting dates', '{PLACE}'),
    ('no_item', NULL, 'Council thanks volunteers', '{PLACE}'),
    ('elsewhere', 'i4', 'Council buys fire engine', 'otherton_0100001')
) AS v (id, item, title, place);
INSERT INTO news_story VALUES
    ('s1', 'i1', 'public-safety'), ('s1b', 'i1', 'budget'), ('s2', 'i2', 'zoning'), ('s4', 'i4', 'public-safety'),
    ('s5', NULL, 'public-safety');
"""


def _served(dsn: str, topics: list[str] | None) -> set[str]:
    async def go() -> set[str]:
        conn = await asyncpg.connect(dsn)
        try:
            await conn.execute(SETUP)
            sql, params = build_local_news_query("AL", None, PLACE, topics)
            rows = await conn.fetch(sql, *params)
            assert len(rows) == len({r["news_story_id"] for r in rows})  # two topics never list a story twice
            return {r["news_story_id"] for r in rows}
        finally:
            await conn.close()

    return asyncio.run(go())


@pytest.mark.parametrize(
    ("topics", "served"),
    [
        (["public-safety"], {"safety"}),
        (["budget", "public-safety"], {"safety"}),
        (["public-safety", "zoning"], {"safety", "zoning"}),
        (["parks"], set()),
        (None, {"safety", "zoning", "unknown", "no_item"}),
    ],
)
def test_local_stories_keep_to_the_asked_topics(seeded_db: str, topics, served) -> None:
    assert _served(seeded_db, topics) == served


def test_a_towns_county_is_found_and_its_stories_come_too_5937(seeded_db: str) -> None:
    async def go() -> tuple:
        conn = await asyncpg.connect(seeded_db)
        try:
            await conn.execute(SETUP + f"""
                ALTER TABLE jurisdictions ADD COLUMN geoid text, ADD COLUMN jurisdiction_type text;
                UPDATE jurisdictions SET geoid = '01001', jurisdiction_type = 'county' WHERE name = 'Otherton';
                CREATE TEMP TABLE jurisdiction_county (jurisdiction_id text, county_geoid text);
                INSERT INTO jurisdiction_county VALUES ('{PLACE}', '01001'), ('otherton_0100001', '01001');
            """)
            county = await county_of_place(conn, PLACE)
            sql, params = build_local_news_query("AL", None, PLACE, None, county)
            return county, await county_of_place(conn, county), {r["news_story_id"] for r in await conn.fetch(sql, *params)}
        finally:
            await conn.close()

    # A county has no county of its own, so its page stays as it was.
    assert asyncio.run(go()) == ("otherton_0100001", None, {"safety", "zoning", "unknown", "no_item", "elsewhere"})
