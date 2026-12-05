"""#1968: fill an empty channel_id from the YouTube API, in batches, never overwriting."""

from __future__ import annotations

import pytest
from scrapers.youtube import fill_missing_channel_ids as fm


def test_batches_of_50():
    ids = [f"v{i:010d}" for i in range(120)]
    sizes = [len(b) for b in fm.batches(ids)]
    assert sizes == [50, 50, 20]


def test_channels_from_response_skips_items_without_channel():
    data = {
        "items": [
            {"id": "aaaaaaaaaaa", "snippet": {"channelId": "UC1"}},
            {"id": "bbbbbbbbbbb", "snippet": {}},
        ]
    }
    assert fm.channels_from_response(data) == {"aaaaaaaaaaa": "UC1"}


def test_plan_counts_deleted_or_private_as_missing():
    ids = ["a" * 11, "b" * 11, "c" * 11]
    found, missing = fm.plan_fills(ids, lambda chunk: {"a" * 11: "UC1"})
    assert found == {"a" * 11: "UC1"} and missing == 2


def test_update_only_fills_empty_channel():
    sql = " ".join(fm.UPDATE_SQL.split())
    assert "coalesce(channel_id, '') = ''" in sql
    assert "nullif(channel_url, '')" in sql


def test_select_leaves_out_localview_and_bad_ids():
    sql = fm.SELECT_SQL
    assert "<> 'localview'" in sql
    assert "{11}" in sql.format(join="")


def test_quota_error_stops(monkeypatch):
    import urllib.error

    def boom(*a, **k):
        raise urllib.error.HTTPError("u", 403, "quota", {}, None)

    monkeypatch.setattr(fm.urllib.request, "urlopen", boom)
    with pytest.raises(fm.StopForQuota):
        fm.fetch_channels(["a" * 11], "key")
