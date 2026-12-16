"""#2749: the per-place catalog falls back to stored channels when the scraped table has none. No database."""

from __future__ import annotations

import pytest
from scrapers.youtube import catalog_channels
from scrapers.youtube.load_youtube_events_to_postgres import YouTubeEventsLoader

STORED = [{"jurisdiction_id": "tuscaloosa_0177256", "jurisdiction_name": "Tuscaloosa", "state_code": "AL",
           "state": "Alabama", "jurisdiction_type": "municipality", "youtube_channel_count": 1,
           "youtube_channels": [{"channel_id": "UC_tus", "channel_url": "u", "channel_title": "Tuscaloosa"}]}]
SCRAPED = [{**STORED[0], "youtube_channels": [{"channel_id": "UC_site", "channel_url": "s", "channel_title": "T"}]}]


def _loader(monkeypatch, scraped):
    loader = YouTubeEventsLoader.__new__(YouTubeEventsLoader)
    calls: list[str] = []
    monkeypatch.setattr(loader, "get_jurisdictions_from_municipalities_scraped",
                        lambda states, jurisdiction_id=None: calls.append("scraped") or scraped, raising=False)
    monkeypatch.setattr(loader, "get_jurisdictions_from_counties_scraped",
                        lambda states, jurisdiction_id=None: calls.append("scraped") or scraped, raising=False)
    monkeypatch.setattr(loader, "_stored_channel_rows", lambda states, jid: calls.append("stored") or STORED)
    return loader, calls


def _with_union(monkeypatch, loader, calls):
    monkeypatch.setattr(loader, "_union_channel_rows", lambda states, jid: calls.append("union") or STORED)


@pytest.mark.parametrize("source", ["municipalities-scraped", "counties-scraped"])
def test_place_with_no_scraped_channel_uses_the_auto_union(monkeypatch, source):
    """The fallback reads what the run's pre-filter counted (verified, registry and stored), review of #3737."""
    loader, calls = _loader(monkeypatch, [])
    _with_union(monkeypatch, loader, calls)
    rows = loader.get_jurisdictions_with_youtube(["AL"], "tuscaloosa_0177256", channel_source=source)
    assert rows == STORED and calls == ["scraped", "union"]


def test_scraped_channel_wins_when_present(monkeypatch):
    loader, calls = _loader(monkeypatch, SCRAPED)
    _with_union(monkeypatch, loader, calls)
    rows = loader.get_jurisdictions_with_youtube(["AL"], "tuscaloosa_0177256", channel_source="municipalities-scraped")
    assert rows == SCRAPED and calls == ["scraped"]


def test_bulk_scraped_run_does_not_fall_back(monkeypatch):
    loader, calls = _loader(monkeypatch, [])
    _with_union(monkeypatch, loader, calls)
    assert loader.get_jurisdictions_with_youtube(["AL"], None, channel_source="municipalities-scraped") == []
    assert calls == ["scraped"]


def test_auto_unions_instead_of_stopping_at_the_first_source(monkeypatch):
    loader, _ = _loader(monkeypatch, [])
    verified = [{**STORED[0], "jurisdiction_id": "northport_0155200", "jurisdiction_name": "Northport",
                 "youtube_channels": [{"channel_id": "UC_nor"}]}]
    monkeypatch.setattr(loader, "_verified_channel_rows", lambda states, jid: verified)
    monkeypatch.setattr(catalog_channels, "registry_channel_rows", lambda cur, states, jid: [])

    class _Conn:
        def cursor(self, cursor_factory=None):
            class _C:
                def close(self):
                    pass
            return _C()

    loader.conn = _Conn()
    rows = loader.get_jurisdictions_with_youtube(["AL"], None, channel_source="auto")
    assert {r["jurisdiction_id"] for r in rows} == {"northport_0155200", "tuscaloosa_0177256"}


def test_merge_keeps_each_channel_once_and_first_source_metadata():
    a = [{"jurisdiction_id": "x", "jurisdiction_name": "X", "youtube_channels": [{"channel_id": "c1", "channel_url": "a"}]}]
    b = [{"jurisdiction_id": "x", "jurisdiction_name": "Other", "youtube_channels": '[{"channel_id": "c1", "channel_url": "b"}, {"channel_id": "c2"}]'}]
    (row,) = catalog_channels.merge_channel_rows(a, b)
    assert row["jurisdiction_name"] == "X" and row["youtube_channel_count"] == 2
    assert [c["channel_url"] for c in row["youtube_channels"] if c["channel_id"] == "c1"] == ["a"]


def test_excluded_channels_are_computed_once_per_loader(monkeypatch):
    loader = YouTubeEventsLoader.__new__(YouTubeEventsLoader)
    scans: list[int] = []
    monkeypatch.setattr(catalog_channels, "excluded_channel_ids", lambda cur: scans.append(1) or ["UC_junk"])
    seen: list = []
    monkeypatch.setattr(catalog_channels, "stored_channel_rows",
                        lambda cur, states, jid, excluded=None: seen.append(excluded) or [])

    class _Conn:
        def cursor(self, cursor_factory=None):
            class _C:
                def close(self):
                    pass
            return _C()

    loader.conn = _Conn()
    for jid in ("a_01", "b_02", "c_03"):
        loader._stored_channel_rows(["AL"], jid)
    assert scans == [1] and seen == [["UC_junk"]] * 3


def test_named_places_join_the_reduced_video_rows_not_the_video_table(monkeypatch):
    """#3825: joined to the whole video table, an all-states list never finished. The table is read once, first."""
    monkeypatch.setattr(catalog_channels, "relation_exists", lambda cur, name: True)

    class _Cur:
        def execute(self, query, params=None):
            self.query, self.params = query, params

        def fetchall(self):
            return []

    cur = _Cur()
    catalog_channels.stored_channel_rows(
        cur, ["AL"], jurisdiction_ids=["tuscaloosa_0177256", "northport_0155200"], excluded=["UC_junk"])
    assert cur.query.count(catalog_channels.STORED) == 1
    assert "stored AS MATERIALIZED (" in cur.query and "SELECT DISTINCT" in cur.query
    assert cur.query.count("%s") == len(cur.params)
