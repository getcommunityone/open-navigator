"""The two lists of a topic's meetings read only columns their tables have (#5585).

Both lists named ``topic_meeting_lean.event_title`` after the dbt model dropped it, so every request failed while the
fake-pool tests passed. Here each ``alias.column`` in the SQL is looked up in the dbt schema files. No warehouse.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import pytest
import yaml

from api.routes import topic_counted_meetings as tcm
from api.routes import topic_reading_meetings as trm
from api.routes.topic_caption_facts import DATA_CENTERS_TOPIC_ID
from api.topic_readings import TopicSide

MODELS = Path(__file__).resolve().parents[1] / "dbt_project" / "models"
READINGS = ["against", "for", "split", "silent"]


@cache
def columns_of(model: str) -> frozenset[str]:
    for path in sorted(MODELS.rglob("*.yml")):
        text = path.read_text()
        if f"name: {model}\n" not in text:
            continue
        for m in (yaml.safe_load(text) or {}).get("models") or []:
            if m.get("name") == model and m.get("columns"):
                return frozenset(c["name"] for c in m["columns"])
    raise AssertionError(f"no dbt schema lists the columns of {model}")


def unknown_columns(sql: str) -> list[str]:
    """``table.column`` for each aliased column its table doesn't have. A CTE's own columns aren't checked."""
    ctes = set(re.findall(r"(\w+)\s+AS\s+(?:MATERIALIZED\s+|NOT\s+MATERIALIZED\s+)?\(\s*(?:SELECT|WITH)", sql, re.IGNORECASE))
    bad = []
    for table, alias in re.findall(r"\b(?:FROM|JOIN)\s+(\w+)\s+(?:AS\s+)?(\w+)", sql, re.IGNORECASE):
        if table in ctes or table.upper() == "LATERAL":
            continue
        used = set(re.findall(rf"\b{alias}\.(\w+)", sql))
        bad += [f"{table}.{c}" for c in sorted(used - columns_of(table))]
    return bad


def test_the_check_catches_the_column_that_broke_the_lists() -> None:
    broken = "SELECT l.video_id, l.event_title FROM topic_meeting_lean l WHERE l.topic_id = $1"
    assert unknown_columns(broken) == ["topic_meeting_lean.event_title"]


@pytest.mark.parametrize(
    "sql",
    [
        tcm.COUNT_SQL,
        tcm.LIST_SQL,
        tcm.LIST_NO_TITLE_SQL,
        tcm.PLACES_COUNT_SQL,
        tcm.PLACES_LIST_SQL,
        tcm.PLACES_LIST_NO_TITLE_SQL,
        # The names' own read; the government match after it is the map's (test_api_topic_counted_meetings_1292.py).
        tcm._place_names_sql(True).split("),")[0],
    ],
)
def test_counted_meetings_reads_real_columns(sql: str) -> None:
    assert unknown_columns(sql) == []


@pytest.mark.parametrize("reading", READINGS)
@pytest.mark.parametrize("topic_id", [7, DATA_CENTERS_TOPIC_ID])
def test_the_first_reading_lists_read_real_columns(reading: str, topic_id: int) -> None:
    for sql in trm.build_v1_sql(topic_id, reading, "ZZ", "testville%", 25, 0)[:2]:
        assert unknown_columns(sql) == []


@pytest.mark.parametrize("side", list(TopicSide))
def test_the_proposition_lists_read_real_columns(side: TopicSide) -> None:
    for sql in trm.build_v4_sql(7, "for", side, "t.p1", "ZZ", "testville%", 25, 0)[:2]:
        assert unknown_columns(sql) == []


def test_every_list_can_name_its_meetings() -> None:
    lists = [
        tcm.LIST_SQL,
        trm.build_v1_sql(7, "for", None, None, 25, 0)[0],
        trm.build_v1_sql(DATA_CENTERS_TOPIC_ID, "for", None, None, 25, 0)[0],
        trm.build_v4_sql(7, "for", TopicSide.public, "t.p1", None, None, 25, 0)[0],
    ]
    for sql in lists:
        assert "FROM topic_transcript_link x WHERE x.video_id = " in sql and ") AS title" in sql
