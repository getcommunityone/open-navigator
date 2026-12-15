"""The story caption and the Positions screen count the same confident-against meetings (#2162).

The caption reads ``topic_caption_facts.build_lean_sql`` (caption-facts), and the Positions screen reads
``data_centers.build_scope_lean_totals_query`` (positions ``scope_lean_totals``). Both run here on Postgres over one set
of synthetic ``data_center_meeting_lean`` rows, at national, state and city level. The rows hold the awkward cases: the
city's three name forms beside its county and school district, a same-named city in another state, a meeting with no
state, a low-confidence opposed lean and an excluded no-item meeting. All rows are synthetic.
"""

from __future__ import annotations

import asyncio
from typing import Any

import asyncpg
import pytest

from api.routes import data_centers, topic_caption_facts, topics

pytestmark = pytest.mark.db

LEAN_TABLE = """
CREATE TEMP TABLE data_center_meeting_lean (
    video_id text PRIMARY KEY,
    state_code text,
    jurisdiction_name text,
    public_against boolean NOT NULL DEFAULT false,
    public_lean text,
    public_lean_p double precision,
    official_lean text,
    official_lean_p double precision,
    officials_sided_against_public boolean NOT NULL DEFAULT false,
    dc_outcome text,
    excluded_no_item boolean NOT NULL DEFAULT false,
    official_action text
)
"""

# (video_id, state_code, jurisdiction_name, public_against, public_lean, public_lean_p, excluded_no_item)
ROWS: list[tuple[Any, ...]] = [
    ("syn-l1", "AL", "Tuscaloosa", True, "mostly_opposed", 0.9, False),
    ("syn-l2", "AL", "City of Tuscaloosa", True, "mostly_opposed", 0.8, False),
    ("syn-l3", "AL", "Tuscaloosa city", False, "mostly_opposed", 0.5, False),  # opposed, not confident
    ("syn-l4", "AL", "Tuscaloosa city", False, "mostly_supported", 0.9, False),
    ("syn-l5", "AL", "Tuscaloosa County", True, "mostly_opposed", 0.95, False),
    ("syn-l6", "AL", "Tuscaloosa City School District", True, "mostly_opposed", 0.9, False),
    ("syn-l7", "AL", "Northport", False, "mixed", 0.9, False),
    ("syn-l8", "AL", "Northport", False, "mostly_supported", 0.9, True),  # excluded no-item meeting
    ("syn-l9", "GA", "Tuscaloosa", True, "mostly_opposed", 0.9, False),  # same name, other state
    ("syn-l10", None, "Tuscaloosa", True, "mostly_opposed", 0.9, False),  # no state: on no map
]

SCOPES = [
    ("national", None, None),
    ("state", "AL", None),
    ("city", "AL", "Tuscaloosa"),
    ("city", "AL", "City of Tuscaloosa"),
    ("city", "AL", "Tuscaloosa County"),
    ("state", "GA", None),
]


def _counts(dsn: str, level: str, state_code: str | None, city: str | None) -> tuple[dict, dict]:
    caption_sql, caption_params = topic_caption_facts.build_lean_sql(
        topic_caption_facts.DATA_CENTERS_TOPIC_ID, state_code, topics._city_param(city) if city else None
    )
    scope = data_centers.JobClaimScope(level=level, state_code=state_code, city=city)
    positions_sql, positions_params = data_centers.build_scope_lean_totals_query(scope)

    async def go() -> tuple[dict, dict]:
        conn = await asyncpg.connect(dsn)
        try:
            async with conn.transaction():
                await conn.execute(LEAN_TABLE)
                await conn.executemany(
                    "INSERT INTO data_center_meeting_lean "
                    "(video_id, state_code, jurisdiction_name, public_against, public_lean, public_lean_p, excluded_no_item) "
                    "VALUES ($1, $2, $3, $4, $5, $6, $7)",
                    ROWS,
                )
                caption = dict((await conn.fetch(caption_sql, *caption_params))[0])
                positions = dict((await conn.fetch(positions_sql, *positions_params))[0])
                return caption, positions
        finally:
            await conn.close()

    return asyncio.run(go())


@pytest.mark.parametrize("level, state_code, city", SCOPES)
def test_caption_facts_and_positions_count_the_same_against_meetings(seeded_db, level, state_code, city):
    caption, positions = _counts(seeded_db, level, state_code, city)
    assert caption["public_against_meetings"] == positions["public_against_meetings"]
    assert caption["public_against_states"] == positions["public_against_states"]


@pytest.mark.parametrize(
    "level, state_code, city, expected",
    [
        ("national", None, None, 5),  # not the meeting with no state, not the unconfident one
        ("state", "AL", None, 4),
        ("city", "AL", "Tuscaloosa", 2),  # the city's forms, not its county or school district
        ("city", "AL", "Tuscaloosa County", 1),
        ("state", "GA", None, 1),
    ],
)
def test_the_shared_count_is_the_confident_against_meetings_in_scope(seeded_db, level, state_code, city, expected):
    caption, positions = _counts(seeded_db, level, state_code, city)
    assert caption["public_against_meetings"] == expected
    assert positions["public_against_meetings"] == expected
