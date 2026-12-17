"""Every served table is on a publish list, and a newly published table gets its keys and indexes (#4337)."""

import re
from pathlib import Path

import pytest
from hosting.neon import sync_public_to_neon as sync

MACRO = Path(__file__).resolve().parents[3] / "dbt_project/macros/publish_public_serving.sql"
LISTS = (sync.CIVIC_SERVING, sync.LAKEBASE_SERVING, sync.RUNTIME_OWNED, sync.NON_SERVING, sync.DEDICATED_LOADER)


def macro_served() -> set[str]:
    block = re.search(r"\{%- set served = \[(.*?)\] -%\}", MACRO.read_text(), re.DOTALL)
    assert block, "publish_public_serving.sql no longer has a `served` list"
    return set(re.findall(r"'([a-z0-9_]+)'", re.sub(r"\{#.*?#\}", "", block[1], flags=re.DOTALL)))


def test_every_relation_the_macro_publishes_is_on_a_list():
    served = macro_served()
    assert len(served) > 100
    assert served <= set().union(*LISTS), sorted(served - set().union(*LISTS))


def test_the_meetings_list_gets_the_table_it_reads():
    assert "meeting_body_type" in sync.serving_set("lakebase")
    assert "meeting_body_type" not in sync.serving_set("prod")


@pytest.mark.parametrize("table", ["topic_place_reason", "topic_place_reason_person", "topic_question_reason"])
def test_tables_built_from_the_claude_reads_are_held_back(table):
    assert table in sync.NON_SERVING


@pytest.mark.parametrize("table", ["community_site_takedown", "obituary_removal_request"])
def test_requests_people_send_are_never_copied(table):
    assert table in sync.RUNTIME_OWNED


GOLD = [
    'CREATE INDEX "8bb951be" ON gold.meeting_body_type USING btree (jurisdiction_id, body_type)',
    "CREATE UNIQUE INDEX mbt_x ON gold.meeting_body_type USING btree (video_id) WHERE (video_id IS NOT NULL)",
]


def test_a_new_table_gets_the_primary_key_then_the_indexes():
    stmts = sync.warehouse_key_statements("meeting_body_type", "PRIMARY KEY (video_id)", GOLD, False, [])
    assert stmts[0] == 'ALTER TABLE public."meeting_body_type" ADD PRIMARY KEY (video_id)'
    assert re.fullmatch(
        r'CREATE INDEX IF NOT EXISTS "meeting_body_type_[0-9a-f]{10}_idx" ON public\."meeting_body_type" '
        r"USING btree \(jurisdiction_id, body_type\)",
        stmts[1],
    )
    assert stmts[2].startswith("CREATE UNIQUE INDEX IF NOT EXISTS ")
    assert stmts[2].endswith("USING btree (video_id) WHERE (video_id IS NOT NULL)")


def test_keys_the_target_kept_are_not_built_again():
    kept = ["CREATE INDEX old_name ON public.meeting_body_type USING btree (jurisdiction_id, body_type)"]
    stmts = sync.warehouse_key_statements("meeting_body_type", "PRIMARY KEY (video_id)", GOLD, True, kept)
    assert len(stmts) == 1
    assert "UNIQUE" in stmts[0]
    # the second publish finds what the first one built
    assert sync.warehouse_key_statements("meeting_body_type", None, GOLD, True, kept + stmts_as_defs(stmts)) == []


def stmts_as_defs(stmts: list[str]) -> list[str]:
    return [s.replace("IF NOT EXISTS ", "").replace('public."meeting_body_type"', "public.meeting_body_type") for s in stmts]


def test_index_names_fit_postgres():
    name = "t" * 60
    (stmt,) = sync.warehouse_key_statements(name, None, [f"CREATE INDEX a ON gold.{name} USING btree (x)"], True, [])
    assert len(re.search(r'EXISTS "([^"]+)"', stmt)[1]) <= 63
