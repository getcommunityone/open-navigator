"""#4557: Discover searches special districts, in a final pass after every state's other types."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scrapers.youtube import discover_progress as dp
from scrapers.youtube import load_missing_county_channels as mod

SPECIAL = "bronze.bronze_jurisdictions_special_districts_scraped"


@pytest.fixture(autouse=True)
def _tables_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    """The table check runs DDL on a real connection; these tests use fakes."""
    monkeypatch.setattr(dp, "ensure_scraped_tables", lambda conn: None)


def _conn(rowcount: int = 1):
    conn = MagicMock()
    cur = MagicMock()
    cur.rowcount = rowcount
    conn.cursor.return_value = cur
    return conn, cur


def test_special_districts_are_a_default_entity_listed_last() -> None:
    assert mod.DEFAULT_ENTITIES[-1] == "special_districts"
    assert mod.parse_entities("special_districts") == ("special_districts",)
    assert mod._ENTITY_SPEC["special_districts"] == ("special_district", SPECIAL)


def test_school_then_special_districts_follow_every_state_s_other_types() -> None:
    # Cities and towns in every state, then school districts in every state (#4937), then special districts.
    passes = mod.plan_passes(["AL", "GA"], mod.DEFAULT_ENTITIES)
    first = ("counties", "cities", "townships")
    assert passes == [
        (None, "AL", first),
        (None, "GA", first),
        (None, "AL", ("school_districts",)),
        (None, "GA", ("school_districts",)),
        (None, "AL", ("special_districts",)),
        (None, "GA", ("special_districts",)),
    ]


def test_launch_first_still_ends_with_school_then_special_districts() -> None:
    passes = mod.plan_passes(["AL", "GA"], mod.DEFAULT_ENTITIES, order="launch-first")
    assert [(launch, st) for launch, st, _ in passes] == [
        ("only", "AL"), ("only", "GA"), ("exclude", "AL"), ("exclude", "GA"),
        (None, "AL"), (None, "GA"), (None, "AL"), (None, "GA"),
    ]
    assert [ents for _, _, ents in passes[-4:]] == [("school_districts",)] * 2 + [("special_districts",)] * 2


def test_launch_only_leaves_special_districts_out() -> None:
    passes = mod.plan_passes(["AL"], mod.DEFAULT_ENTITIES, launch_only=True)
    assert all("special_districts" not in ents for _, _, ents in passes)
    assert all("school_districts" not in ents for _, _, ents in passes)  # the launch set is counties and cities


def test_no_school_district_before_every_states_cities_and_towns_4937() -> None:
    passes = mod.plan_passes(["AK", "AL", "WY"], ("cities", "townships", "school_districts"))
    first_school = next(i for i, (_, _, ents) in enumerate(passes) if "school_districts" in ents)
    assert all("school_districts" not in ents for _, _, ents in passes[:first_school])
    assert [st for _, st, ents in passes[:first_school]] == ["AK", "AL", "WY"]
    assert [st for _, st, _ in passes[first_school:]] == ["AK", "AL", "WY"]


def test_school_districts_alone_need_no_first_pass_4937() -> None:
    assert mod.plan_passes(["AL"], ("school_districts",)) == [(None, "AL", ("school_districts",))]


def test_special_districts_alone_need_no_first_pass() -> None:
    assert mod.plan_passes(["AL"], ("special_districts",)) == [(None, "AL", ("special_districts",))]


def test_special_district_search_list_reads_public_special_districts() -> None:
    sql = mod.missing_jurisdictions_sql(entity="special_districts", with_cohort=False, recheck_after_days=60)
    assert "FROM public.special_districts sd" in sql
    assert SPECIAL in sql and "s.geoid = sd.census_gov_id" in sql
    assert "intermediate.int_events_channels" in sql
    assert "channel_checked_at < NOW() - make_interval" in sql
    assert "int_jurisdictions" not in sql
    # Never checked first, those with a website first among them, then the most full-time staff (#4586).
    assert sql.rstrip().endswith(
        "ORDER BY (s.channel_checked_at IS NOT NULL), (NULLIF(sd.website_url, '') IS NULL),"
        " sd.full_time_employees DESC NULLS LAST, s.channel_checked_at ASC NULLS FIRST, sd.name"
    )


def test_special_district_search_list_honours_cohort_and_launch() -> None:
    sql = mod.missing_jurisdictions_sql(
        entity="special_districts", with_cohort=True, recheck_after_days=0, launch="only"
    )
    assert "sd.jurisdiction_id = ANY(%(jids)s)" in sql
    assert "AND false" in sql
    assert "make_interval" not in sql
    with pytest.raises(ValueError, match="Unknown launch filter"):
        mod.special_districts_sql(with_cohort=False, recheck_after_days=0, launch="sometimes")


def test_stamp_inserts_a_special_district_row_with_its_id() -> None:
    conn, cur = _conn(rowcount=0)
    assert dp.stamp_channel_checked(conn, state_code="ca", geoid="05403101900000", entity="special_districts")
    insert = cur.execute.call_args_list[-1]
    assert f"INSERT INTO {SPECIAL}" in insert.args[0]
    assert insert.args[1] == ("CA", "05403101900000", "special_district_05403101900000")


def test_site_stamp_inserts_a_special_district_row_too() -> None:
    conn, cur = _conn(rowcount=0)
    assert dp.stamp_site_checked(conn, state_code="CA", geoid="05403101900000", entity="special_district")
    insert = cur.execute.call_args_list[-1]
    assert f"INSERT INTO {SPECIAL}" in insert.args[0] and "site_checked_at" in insert.args[0]


def test_township_insert_still_carries_no_id() -> None:
    conn, cur = _conn(rowcount=0)
    assert dp.stamp_channel_checked(conn, state_code="NJ", geoid="3400100000", entity="townships")
    insert = cur.execute.call_args_list[-1]
    # The column is left out rather than sent as NULL (#4735).
    assert insert.args[1] == ("NJ", "3400100000")
    assert "jurisdiction_id" not in insert.args[0]


def test_a_loaded_special_district_is_stamped_by_its_census_id() -> None:
    """The loader stamps by jurisdiction_id; a special district is not in int_jurisdictions (#4557)."""
    conn, cur = _conn(rowcount=1)
    assert dp.stamp_channel_checked_for_jurisdiction(conn, "special_district_05403101900000") == 1
    sql, params = cur.execute.call_args_list[-1].args
    assert f"UPDATE {SPECIAL}" in sql and "int_jurisdictions" not in sql
    assert params == ("special_district_05403101900000", "05403101900000")
    conn.commit.assert_called()


def test_a_fire_district_s_own_name_is_not_another_body() -> None:
    """A fire, library or hospital district names itself with the word the other-body rule refuses (#4557)."""
    name = "North Tahoe Fire Protection District"
    assert not mod._names_another_body("North Tahoe Fire Protection District", name, "special_district")
    assert mod._names_another_body("North Tahoe Fire Protection District", name, "municipality")
    assert mod._names_another_body("North Tahoe Fire Department", "North Tahoe Public Utility District", "special_district")
    assert mod._names_another_body("Leominster High School", "Leominster Housing Authority", "special_district")
