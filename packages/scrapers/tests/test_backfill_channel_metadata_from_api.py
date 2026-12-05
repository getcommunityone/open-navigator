"""Tests for YouTube Data API channel metadata backfill (no network, no DB)."""

from __future__ import annotations

from scrapers.youtube.backfill_channel_metadata_from_api import (
    fetch_channels_metadata,
    parse_channel_api_item,
)


def test_parse_channel_api_item_extracts_description_handle_and_links() -> None:
    item = {
        "id": "UC1zQfSYkxwPLKGk-qDSjlvw",
        "snippet": {
            "title": "cityofcovington",
            "description": "News from the City of Covington, WA. Visit https://covingtonwa.gov",
            "customUrl": "@cityofcovington",
        },
        "brandingSettings": {"channel": {"title": "cityofcovington"}},
    }
    parsed = parse_channel_api_item(item)
    assert parsed["channel_id"] == "UC1zQfSYkxwPLKGk-qDSjlvw"
    assert parsed["channel_title"] == "cityofcovington"
    assert parsed["channel_description"] == "News from the City of Covington, WA. Visit https://covingtonwa.gov"
    assert parsed["channel_url"] == "https://www.youtube.com/@cityofcovington"
    assert parsed["description_links"] == [{"title": "covingtonwa.gov", "url": "https://covingtonwa.gov"}]


def test_fetch_channels_metadata_batches_by_50() -> None:
    calls: list[list[str]] = []

    def fake_fetcher(api_key: str, chunk: list[str]) -> dict:
        assert api_key == "test-key"
        calls.append(list(chunk))
        return {
            "items": [
                {"id": cid, "snippet": {"title": cid, "description": ""}}
                for cid in chunk
            ]
        }

    ids = [f"UC{i:022d}" for i in range(55)]
    rows = fetch_channels_metadata("test-key", ids, fetcher=fake_fetcher)
    assert [len(c) for c in calls] == [50, 5]
    assert len(rows) == 55
