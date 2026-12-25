"""Real-Postgres tests for #5243: the policy map count, the served causes list, bill status and out-of-state headlines."""
from __future__ import annotations

import asyncio
import re
from contextlib import contextmanager
from pathlib import Path

import asyncpg
import psycopg2
import pytest

from api.routes import bills_neon, trending

ROOT = Path(__file__).resolve().parents[2]
MARTS = ROOT / "dbt_project/models/marts"


@pytest.fixture
def own_db(seeded_db: str):
    """A database of this file's own, so its public tables can't meet another test's."""
    base, sep, query = seeded_db.partition("?")
    dsn = f"{base.rsplit('/', 1)[0]}/layout_5243{sep}{query}"
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute("DROP DATABASE IF EXISTS layout_5243")
        cur.execute("CREATE DATABASE layout_5243")
    yield dsn
    with admin.cursor() as cur:
        cur.execute("DROP DATABASE layout_5243 WITH (FORCE)")
    admin.close()


def _run(dsn: str, sql: str) -> None:
    conn = psycopg2.connect(dsn)
    with conn, conn.cursor() as cur:
        cur.execute(sql)
    conn.close()


@pytest.mark.db
def test_policy_map_counts_equal_the_lists_total(own_db: str, monkeypatch) -> None:
    # The served columns only: no classification, no type, no status (publish_public_serving.sql).
    _run(own_db, """
        CREATE TABLE bills (bill_uid text, ocd_bill_id text, identifier text, title text, session_identifier text,
            session_name text, ocd_jurisdiction_id text, state_code text, jurisdiction_id text,
            latest_action_date date, latest_action_description text, year integer);
        CREATE TABLE jurisdictions (jurisdiction_id text, name text);
        INSERT INTO bills (bill_uid, identifier, title, session_identifier, state_code, year) VALUES
            ('1','HB 1','Dental licensing','2025','AL',2025), ('2','HB 2','Dental care for children','2026','AL',2026),
            ('3','SB 3','Roads','2026','AL',2026), ('4','HB 9','A dental board','2026','GA',2026),
            ('5','HR 1','Dental month','119',NULL,2026);
    """)

    async def go():
        pool = await asyncpg.create_pool(own_db, min_size=1, max_size=2)

        async def get():
            return pool

        monkeypatch.setattr(bills_neon, "get_pool", get)
        monkeypatch.setattr(bills_neon, "_map_cache", {})
        monkeypatch.setattr(bills_neon, "_map_cache_time", None)
        try:
            whole = await bills_neon.fetch_map_data_from_neon(topic="dental")
            one = await bills_neon.fetch_map_data_from_neon(topic="dental", session="2026")
            lists = {s: await bills_neon.fetch_bills_from_db(s, topic="dental") for s in ("AL", "GA")}
            return whole, one, lists
        finally:
            await pool.close()

    whole, one, lists = asyncio.run(go())
    assert {k: v["total_bills"] for k, v in whole["states"].items()} == {"AL": 2, "GA": 1}
    assert {k: v["total"] for k, v in lists.items()} == {"AL": 2, "GA": 1}
    assert one["states"]["AL"]["total_bills"] == 1
    assert whole["states"]["AL"]["status_counts"] is None


@pytest.mark.db
def test_causes_come_from_the_served_tables_without_bronze_or_gold(own_db: str, monkeypatch) -> None:
    _run(own_db, """
        CREATE TABLE tag (vocabulary text, source_code text, label text, description text, icon text, category text,
            popularity_rank integer);
        CREATE TABLE browse_transcript_count (entity_type text, entity_id text, transcript_count integer);
        CREATE TABLE browse_entity_state_transcript_count (entity_type text, entity_id text, state_code text,
            transcript_count integer);
        CREATE TABLE browse_entity_place_transcript_count (entity_type text, entity_id text, state_code text,
            jurisdiction_name text, transcript_count integer);
        INSERT INTO tag VALUES ('everyorg','climate','Climate','','','',1), ('everyorg','housing','Housing','','','',2),
            ('ntee','A','Arts','','','',NULL);
        INSERT INTO browse_transcript_count VALUES ('cause','housing',40), ('topic','climate',999);
        -- #5304: the warehouse state/place count marts carry no cause rows, only topic/place/question rows.
        INSERT INTO browse_entity_state_transcript_count VALUES ('topic','climate','AL',4), ('topic','climate','GA',9);
        INSERT INTO browse_entity_place_transcript_count VALUES ('topic','climate','AL','Tuscaloosa',3);
    """)

    @contextmanager
    def cursor():
        conn = psycopg2.connect(own_db)
        try:
            with conn.cursor() as cur:
                yield cur
        finally:
            conn.close()

    monkeypatch.setattr(trending, "_cursor", cursor)

    def got(**scope):
        return [(c.cause_id, c.meeting_count) for c in trending.get_everyorg_causes(limit=10, **scope)]

    assert got() == [("housing", 40), ("climate", 0)]
    assert got(state="AL") == []
    assert got(state="AL", city="tuscaloosa") == []
    assert got(state="GA", city="Tuscaloosa") == []


@pytest.mark.db
def test_a_bill_whose_last_action_is_enacted_is_enacted(seeded_db: str) -> None:
    text = (MARTS / "topic_legislation_bill.sql").read_text()
    rule = re.search(r"or \((coalesce\(c\.latest_action_description, ''\) ~\* '\\menacted.*?)\)\n\s+then 'enacted'", text, re.S)
    assert rule
    conn = psycopg2.connect(seeded_db)
    with conn, conn.cursor() as cur:
        for action, want in [
            ("Enacted", True), ("Enacted without the governor's signature", True), ("ENACTED 07/01/2026", True),
            ("Not enacted", False), ("Failed to be enacted", False), ("Enacting clause stricken", False),
            ("Passed House; ordered to be enacted", False), ("Passed Senate", False),
        ]:
            cur.execute(f"SELECT {rule.group(1)} FROM (SELECT %s::text AS latest_action_description) c", (action,))
            assert cur.fetchone()[0] is want, action
    conn.close()


@pytest.mark.db
def test_a_headline_naming_another_state_is_not_the_outlets_town(own_db: str) -> None:
    macro = (ROOT / "dbt_project/macros/headline_names_other_state.sql").read_text()
    body = re.search(r"\{% macro .*?-%\}(.*)\{%- endmacro", macro, re.S).group(1)
    sql = (body.replace("{{ ref('jurisdictions') }}", "jurisdictions").replace("{{ title }}", "h.title")
           .replace("{{ home_state_code }}", "h.home"))
    _run(own_db, """
        CREATE TABLE jurisdictions (jurisdiction_type text, state_code text, state_name text);
        INSERT INTO jurisdictions VALUES ('state','GA','Georgia'), ('state','FL','Florida'), ('state','VA','Virginia'),
            ('state','WV','West Virginia'), ('state','WA','Washington'), ('city','FL','Florida');
    """)
    conn = psycopg2.connect(own_db)
    with conn, conn.cursor() as cur:
        for title, home, want in [
            ("Florida deputies arrest two after shooting", "GA", True),
            ("Man wanted in Florida is found", "GA", True),
            ("Atlanta council approves budget", "GA", False),
            ("Georgia lawmakers meet", "GA", False),
            ("West Virginia council votes", "WV", False),
            ("Crash closes Florida Avenue", "GA", False),
            ("Virginia-Highland neighbors meet on zoning", "GA", False),
            ("Washington Park pool reopens", "GA", False),
            (None, "GA", False),
        ]:
            cur.execute(f"SELECT {sql} FROM (SELECT %s::text AS title, %s::text AS home) h", (title, home))
            assert cur.fetchone()[0] is want, title
    conn.close()
    for model in ("news_item_jurisdiction.sql", "place_local_news.sql"):
        assert "headline_names_other_state(" in (MARTS / model).read_text()
