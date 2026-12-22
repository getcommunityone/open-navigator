"""Discover's county selection skips counties already done or recently searched (#1591)."""

from __future__ import annotations

from typing import Any

import pytest

from scrapers.youtube import load_missing_county_channels as mod


def test_done_filter_does_not_depend_on_jurisdiction_id_prefix() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    # Ids are <slug>_<geoid>; the old LIKE 'county_%' filter matched nothing.
    assert "LIKE 'county_" not in sql
    assert "c.jurisdiction_id = j.jurisdiction_id" in sql
    # Same "done" as the dashboard: a channel on the scraped bronze row.
    assert "NULLIF(s.youtube_channel_id, '')" in sql
    assert "NULLIF(s.youtube_channel_url, '')" in sql


def test_cooldown_and_resume_order() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    assert "s.channel_checked_at < NOW() - make_interval(days => %(recheck_days)s)" in sql
    # Best first (#4586): never-checked first, then the most people, then the oldest check.
    assert "ORDER BY (s.channel_checked_at IS NOT NULL), p.population DESC NULLS LAST, s.channel_checked_at ASC NULLS FIRST, j.name" in sql
    # A recorded website check does not drop the place from the YouTube queue (#3693).
    assert "s.site_checked_at" in sql
    where = sql.split("WHERE", 1)[1]
    assert "site_checked_at" not in where


def test_zero_days_disables_cooldown() -> None:
    sql = mod.missing_counties_sql(with_cohort=False, recheck_after_days=0)
    assert "make_interval" not in sql


def test_cohort_filter_only_when_given() -> None:
    assert "%(jids)s" not in mod.missing_counties_sql(with_cohort=False, recheck_after_days=7)
    assert "j.jurisdiction_id = ANY(%(jids)s)" in mod.missing_counties_sql(
        with_cohort=True, recheck_after_days=7
    )


class _Cur:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def __enter__(self) -> "_Cur":
        return self

    def __exit__(self, *a: Any) -> None:
        return None

    def execute(self, sql: str, params: dict[str, Any]) -> None:
        self.sink["sql"], self.sink["params"] = sql, params

    def fetchall(self) -> list[tuple[Any, ...]]:
        return [("coffee_01031", "01031", "Coffee County", "", [], None, None, None, 15_000, None)]


class _Conn:
    def __init__(self, sink: dict[str, Any]) -> None:
        self.sink = sink

    def __enter__(self) -> "_Conn":
        return self

    def __exit__(self, *a: Any) -> None:
        return None

    def cursor(self) -> _Cur:
        return _Cur(self.sink)


@pytest.mark.parametrize("days,expected", [(7, 7), (-3, 0)])
def test_fetch_passes_params(monkeypatch: pytest.MonkeyPatch, days: int, expected: int) -> None:
    sink: dict[str, Any] = {}
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: _Conn(sink))
    monkeypatch.setattr(mod, "ensure_channel_checked_column", lambda _conn: None)
    monkeypatch.setattr(mod, "ensure_site_checked_column", lambda _conn: None)
    rows = mod.fetch_missing_counties(
        "postgresql://x", "AL", data_center_jids=frozenset({"coffee_01031"}), recheck_after_days=days
    )
    assert sink["params"]["state"] == "AL"
    assert sink["params"]["recheck_days"] == expected
    assert sink["params"]["jids"] == ["coffee_01031"]
    assert rows[0]["jurisdiction_id"] == "coffee_01031"
    assert rows[0]["website_url"] == ""
    assert rows[0]["entity"] == "counties"
    assert rows[0]["jurisdiction_type"] == "county"
    assert rows[0]["site_checked_at"] is None
    assert rows[0]["population"] == 15_000 and rows[0]["channel_checked_at"] is None


def test_parse_entities_defaults_dedupes_and_rejects_unknown() -> None:
    """#1593, #3072, #4557: --entities defaults to the four types, then special_districts."""
    assert mod.parse_entities(None) == ("counties", "cities", "townships", "school_districts", "special_districts")
    assert mod.parse_entities("counties,municipalities") == ("counties", "municipalities")
    assert mod.parse_entities("municipalities, counties, municipalities") == ("municipalities", "counties")
    assert mod.parse_entities("municipalities") == ("municipalities",)
    assert mod.parse_entities("townships,school_districts") == ("townships", "school_districts")
    with pytest.raises(ValueError, match="Unknown entity"):
        mod.parse_entities("counties,planets")
    with pytest.raises(ValueError, match="at least one"):
        mod.parse_entities(" , ")


def test_township_and_school_district_selection_sql_filters_to_governments() -> None:
    """#3072: townships and school_districts join public.jurisdictions and require is_government or website_url."""
    for entity, jtype, table in (
        ("townships", "township", "bronze.bronze_jurisdictions_townships_scraped"),
        ("school_districts", "school_district", "bronze.bronze_jurisdictions_school_districts_scraped"),
    ):
        sql = mod.missing_jurisdictions_sql(entity=entity, with_cohort=False, recheck_after_days=60)
        assert f"{table} s" in sql
        assert f"j.jurisdiction_type = '{jtype}'" in sql
        assert "LEFT JOIN public.jurisdictions p ON p.jurisdiction_id = j.jurisdiction_id" in sql
        assert "COALESCE(p.is_government, false) OR NULLIF(p.website_url, '') IS NOT NULL" in sql


def test_municipality_selection_sql_uses_municipalities_table_and_same_rules() -> None:
    """#1593: municipality selection shares the exact done / cooldown / resume / cohort rules."""
    sql = mod.missing_jurisdictions_sql(entity="municipalities", with_cohort=True, recheck_after_days=7)
    assert "bronze.bronze_jurisdictions_municipalities_scraped s" in sql
    assert "bronze.bronze_jurisdictions_counties_scraped" not in sql
    assert "j.jurisdiction_type = 'municipality'" in sql
    assert "NULLIF(s.youtube_channel_id, '')" in sql
    assert "NULLIF(s.youtube_channel_url, '')" in sql
    assert "c.jurisdiction_id = j.jurisdiction_id" in sql
    assert "s.channel_checked_at < NOW() - make_interval(days => %(recheck_days)s)" in sql
    assert "j.jurisdiction_id = ANY(%(jids)s)" in sql
    assert "ORDER BY (s.channel_checked_at IS NOT NULL), p.population DESC NULLS LAST, s.channel_checked_at ASC NULLS FIRST, j.name" in sql


def test_discover_channels_uses_city_name_for_municipalities_and_county_name_for_counties(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """#1593: municipalities pass city_name (county_name=None) to YouTubeChannelDiscovery."""
    import asyncio

    seen_calls: list[dict[str, Any]] = []

    class FakeDiscovery:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def discover_channels(self, **kw):
            seen_calls.append(kw)
            name = kw["city_name"] or kw["county_name"]
            return [
                {
                    "channel_id": f"UC_{name[:4]}",
                    "channel_url": f"https://www.youtube.com/channel/UC_{name[:4]}",
                    "channel_title": name,
                    "discovery_method": "youtube_api",
                }
            ]

    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    rows = [
        {
            "jurisdiction_id": "coffee_01031",
            "geoid": "01031",
            "county_name": "Coffee County",
            "entity": "counties",
            "jurisdiction_type": "county",
        },
        {
            "jurisdiction_id": "tuscaloosa_0177256",
            "geoid": "0177256",
            "county_name": "Tuscaloosa",
            "entity": "municipalities",
            "jurisdiction_type": "municipality",
        },
    ]
    out = asyncio.run(mod.discover_channels(rows, "AL", skip_homepage_scrape=True))
    # Every call also gets the pool's website read (none here) and the own-channel check (#4586).
    assert all(c.pop("site") is None and callable(c.pop("is_own_channel")) for c in seen_calls)
    assert seen_calls == [
        {
            "city_name": None,
            "county_name": "Coffee County",
            "state_code": "AL",
            "homepage_url": None,
            "skip_website_scrape": False,
            "skip_handle_patterns": True,  # no website to check a guess against (#4108)
        },
        {
            "city_name": "Tuscaloosa",
            "county_name": None,
            "state_code": "AL",
            "homepage_url": None,
            "skip_website_scrape": False,
            "skip_handle_patterns": True,  # no website to check a guess against (#4108)
        },
    ]
    assert [(r["jurisdiction_id"], r["jurisdiction_type"]) for r in out] == [
        ("coffee_01031", "county"),
        ("tuscaloosa_0177256", "municipality"),
    ]


def test_discover_one_state_stamps_entity_and_catalog_load_uses_per_row_type(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """#1593: discover_one_state stamps each entity's table and writes jurisdiction_type for catalog load."""
    import csv
    import sys

    from scrapers.youtube import load_channel_candidates_to_catalog as catalog

    fetched_entities: list[str] = []

    def fake_fetch(_db_url, _state, *, entity="counties", **_kw):
        fetched_entities.append(entity)
        if entity == "counties":
            return [
                {
                    "jurisdiction_id": "coffee_01031",
                    "geoid": "01031",
                    "county_name": "Coffee County",
                    "entity": "counties",
                    "jurisdiction_type": "county",
                    "website_url": "",
                    "scraped_youtube_channels": [],
                    "scraped_homepage_url": "",
                    "scraped_discovered_at": "",
                }
            ]
        return [
            {
                "jurisdiction_id": "tuscaloosa_0177256",
                "geoid": "0177256",
                "county_name": "Tuscaloosa",
                "entity": "municipalities",
                "jurisdiction_type": "municipality",
                "website_url": "",
                "scraped_youtube_channels": [],
                "scraped_homepage_url": "",
                "scraped_discovered_at": "",
            }
        ]

    class FakeDiscovery:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return None

        async def discover_channels(self, **kw):
            name = kw["city_name"] or kw["county_name"]
            return [
                {
                    "channel_id": f"UC_{name[:4]}",
                    "channel_url": f"https://www.youtube.com/channel/UC_{name[:4]}",
                    "channel_title": f"City of {name}, AL" if kw["city_name"] else f"{name}, AL",
                    "discovery_method": "youtube_api",
                }
            ]

    stamped: list[tuple[str, str, str]] = []

    class FakeProgressConn:
        def close(self) -> None:
            return None

    load_calls: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "fetch_missing_jurisdictions", fake_fetch)
    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: FakeProgressConn())
    monkeypatch.setattr(
        mod,
        "stamp_channel_checked",
        lambda _conn, *, state_code, geoid, entity="counties": stamped.append((state_code, geoid, entity)) or True,
    )
    monkeypatch.setattr(
        mod,
        "load_candidates_for_state",
        lambda csv_path, state_code, **kw: load_calls.append({"csv": csv_path, "state": state_code, **kw}) or 0,
    )

    out_csv = tmp_path / "al_candidates.csv"
    found = mod.discover_one_state(
        "AL",
        "postgresql://postgres@localhost:5433/open_navigator",
        output=str(out_csv),
        multi=False,
        skip_homepage_scrape=True,
        load=True,
        entities=("counties", "municipalities"),
    )
    assert found == 2
    assert fetched_entities == ["counties", "municipalities"]
    assert stamped == [("AL", "01031", "counties"), ("AL", "0177256", "municipalities")]
    # Found channels load in one batch, by one loader process that reports the ids it loaded (#4586).
    assert len(load_calls) == 1 and load_calls[0]["results_path"] is not None

    # Verify CSV carries jurisdiction_type and load_channel_candidates_to_catalog passes it per row.
    with out_csv.open("r", encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))
    assert [(r["jurisdiction_id"], r["jurisdiction_type"]) for r in csv_rows] == [
        ("coffee_01031", "county"),
        ("tuscaloosa_0177256", "municipality"),
    ]

    catalog_cmds: list[list[str]] = []

    class _Proc:
        returncode = 0

    monkeypatch.setattr(catalog.subprocess, "run", lambda cmd: catalog_cmds.append(cmd) or _Proc())
    monkeypatch.setattr(
        sys,
        "argv",
        ["load_channel_candidates_to_catalog.py", "--input", str(out_csv), "--state", "AL"],
    )
    assert catalog.main() == 0
    jtypes = [cmd[cmd.index("--jurisdiction-type") + 1] for cmd in catalog_cmds]
    assert jtypes == ["county", "municipality"]


def test_discover_one_state_municipalities_only_forwards_default_jurisdiction_type(
    monkeypatch, tmp_path: Path
) -> None:
    """Single-entity municipalities mode passes jurisdiction_type='municipality' to load_candidates_for_state."""

    def fake_fetch(_db_url: str, _state_code: str, *, entity: str = "counties", **_kw: Any) -> list[dict[str, Any]]:
        assert entity == "municipalities"
        return [
            {
                "jurisdiction_id": "tuscaloosa_0177256",
                "geoid": "0177256",
                "county_name": "Tuscaloosa",
                "website_url": "https://tuscaloosa.com",
                "entity": "municipalities",
                "jurisdiction_type": "municipality",
            }
        ]

    class FakeDiscovery:
        async def __aenter__(self) -> "FakeDiscovery":
            return self

        async def __aexit__(self, *_exc: object) -> None:
            return None

        async def discover_channels(self, **_kw: Any) -> list[dict[str, Any]]:
            return [{"channel_id": "UCmuni000000000000000002", "channel_url": "https://www.youtube.com/channel/UCmuni000000000000000002", "channel_title": "City of Tuscaloosa, AL", "discovery_method": "homepage_link"}]

    class FakeProgressConn:
        def close(self) -> None:
            return None

    load_calls: list[dict[str, Any]] = []
    monkeypatch.setattr(mod, "fetch_missing_jurisdictions", fake_fetch)
    monkeypatch.setattr(mod, "YouTubeChannelDiscovery", FakeDiscovery)
    monkeypatch.setattr(mod.psycopg2, "connect", lambda _url: FakeProgressConn())
    monkeypatch.setattr(mod, "stamp_channel_checked", lambda *_a, **_kw: True)
    monkeypatch.setattr(
        mod,
        "load_candidates_for_state",
        lambda csv_path, state_code, **kw: load_calls.append({"csv": csv_path, "state": state_code, **kw}) or 0,
    )

    out_csv = tmp_path / "al_muni.csv"
    found = mod.discover_one_state(
        "AL",
        "postgresql://postgres@localhost:5433/open_navigator",
        output=str(out_csv),
        multi=False,
        skip_homepage_scrape=True,
        load=True,
        entities=("municipalities",),
    )
    assert found == 1
    assert len(load_calls) == 1
    assert load_calls[0]["jurisdiction_type"] == "municipality"


def test_load_channel_candidates_to_catalog_falls_back_on_missing_or_blank_jtype(
    monkeypatch, tmp_path: Path
) -> None:
    """Legacy CSVs without jurisdiction_type (or blank whitespace cells) fall back to --jurisdiction-type."""
    import sys

    from scrapers.youtube import load_channel_candidates_to_catalog as catalog

    for name, body in [
        (
            "blank.csv",
            "jurisdiction_id,county_name,jurisdiction_type,channel_id\n"
            "tuscaloosa_0177256,Tuscaloosa,   ,UCmuni000000000000000003\n",
        ),
        (
            "missing_col.csv",
            "jurisdiction_id,county_name,channel_id\n"
            "tuscaloosa_0177256,Tuscaloosa,UCmuni000000000000000004\n",
        ),
    ]:
        csv_path = tmp_path / name
        csv_path.write_text(body, encoding="utf-8")
        cmds: list[list[str]] = []

        class _Proc:
            returncode = 0

        monkeypatch.setattr(catalog.subprocess, "run", lambda cmd: cmds.append(cmd) or _Proc())
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "load_channel_candidates_to_catalog.py",
                "--input",
                str(csv_path),
                "--state",
                "AL",
                "--jurisdiction-type",
                "municipality",
            ],
        )
        assert catalog.main() == 0
        assert len(cmds) == 1
        assert cmds[0][cmds[0].index("--jurisdiction-type") + 1] == "municipality"
