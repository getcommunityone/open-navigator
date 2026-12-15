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


@pytest.mark.parametrize("source", ["municipalities-scraped", "counties-scraped"])
def test_place_with_no_scraped_channel_uses_its_stored_channels(monkeypatch, source):
    loader, calls = _loader(monkeypatch, [])
    rows = loader.get_jurisdictions_with_youtube(["AL"], "tuscaloosa_0177256", channel_source=source)
    assert rows == STORED and calls == ["scraped", "stored"]


def test_scraped_channel_wins_when_present(monkeypatch):
    loader, calls = _loader(monkeypatch, SCRAPED)
    rows = loader.get_jurisdictions_with_youtube(["AL"], "tuscaloosa_0177256", channel_source="municipalities-scraped")
    assert rows == SCRAPED and calls == ["scraped"]


def test_bulk_scraped_run_does_not_fall_back(monkeypatch):
    loader, calls = _loader(monkeypatch, [])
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
