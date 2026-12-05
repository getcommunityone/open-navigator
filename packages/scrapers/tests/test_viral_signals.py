"""Unit tests for privacy-safe YouTube viral signal extraction (#1887)."""

from __future__ import annotations

from datetime import date
from typing import Self

from scrapers.youtube.viral_signals import (
    extract_timestamps_from_text,
    fetch_comment_timestamps_for_video,
    fetch_video_statistics_batch,
    format_timestamp_label,
    upsert_comment_timestamps,
)


def test_extract_timestamps_parses_hms_and_ms() -> None:
    text = 'Whoa 1:42:10 😳 and also check 42:10! Not 99:99 or 0:00 or 12:345.'
    assert extract_timestamps_from_text(text) == [1 * 3600 + 42 * 60 + 10, 42 * 60 + 10]


def test_extract_timestamps_deduplicates_and_respects_max_seconds() -> None:
    text = "1:42:10 again 1:42:10 and 3:00:00"
    assert extract_timestamps_from_text(text, max_seconds=7200) == [6130]


def test_format_timestamp_label() -> None:
    assert format_timestamp_label(6130) == "1:42:10"
    assert format_timestamp_label(2530) == "42:10"
    assert format_timestamp_label(65) == "1:05"


def test_fetch_video_statistics_batch_chunks_50() -> None:
    calls: list[dict[str, str]] = []

    def fake_api(path: str, params: dict[str, str]) -> dict:
        calls.append({"path": path, **params})
        ids = params["id"].split(",")
        return {
            "items": [
                {
                    "id": vid,
                    "statistics": {"viewCount": "40000", "likeCount": "900", "commentCount": "120"},
                }
                for vid in ids
            ]
        }

    vids = [f"vid{i}" for i in range(75)]
    rows = fetch_video_statistics_batch("fake-key", vids, api_get=fake_api)
    assert len(calls) == 2
    assert len(rows) == 75
    assert rows[0] == {
        "video_id": "vid0",
        "view_count": 40000,
        "like_count": 900,
        "comment_count": 120,
    }


def test_fetch_comment_timestamps_strips_author_and_text() -> None:
    def fake_api(path: str, params: dict[str, str]) -> dict:
        assert path == "commentThreads"
        return {
            "items": [
                {
                    "snippet": {
                        "topLevelComment": {
                            "snippet": {
                                "authorDisplayName": "Private Citizen",
                                "authorChannelId": {"value": "UC_PRIVATE"},
                                "textOriginal": "1:42:10 😳 unbelievable",
                            }
                        }
                    }
                },
                {
                    "snippet": {
                        "topLevelComment": {
                            "snippet": {
                                "authorDisplayName": "Another Person",
                                "textOriginal": "skip to 1:42:10 and 42:10",
                            }
                        }
                    }
                },
            ]
        }

    counts = fetch_comment_timestamps_for_video("fake-key", "abc123", api_get=fake_api)
    assert counts == {6130: 2, 2530: 1}


def test_upsert_comment_timestamps_never_persists_text_or_author() -> None:
    executed: list[tuple[str, tuple]] = []

    class FakeCur:
        def execute(self, sql: str, params: tuple = ()) -> None:
            executed.append((sql, params))

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            pass

    class FakeConn:
        def cursor(self) -> FakeCur:
            return FakeCur()

        def commit(self) -> None:
            pass

    written = upsert_comment_timestamps(FakeConn(), "abc123", {6130: 5}, date(2026, 12, 4))
    assert written == 1
    insert_sql, insert_params = executed[1]
    assert "author" not in insert_sql.lower()
    assert "text" not in insert_sql.lower()
    assert insert_params == ("abc123", 6130, "1:42:10", 5, date(2026, 12, 4))
