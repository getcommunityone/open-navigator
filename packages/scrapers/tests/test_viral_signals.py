"""Unit tests for privacy-safe YouTube viral signal extraction (#1887)."""

from __future__ import annotations

from datetime import date
from typing import Self

from scrapers.youtube.viral_signals import (
    collect_peaks,
    extract_timestamps_from_text,
    fetch_comment_timestamps_for_video,
    fetch_replay_points,
    fetch_video_statistics_batch,
    format_timestamp_label,
    replay_peaks,
    upsert_comment_timestamps,
    video_id_of,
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


# Heights of the graph YouTube showed for a 3:26 news clip on 2026-12-31, one point per 2.06 seconds.
GRAPH = [
    1.0, 0.59, 0.69, 0.83, 0.94, 0.96, 0.96, 0.81, 0.68, 0.65, 0.61, 0.68, 0.59, 0.56, 0.54, 0.55, 0.58, 0.58, 0.69,
    0.74, 0.77, 0.83, 0.82, 0.79, 0.75, 0.73, 0.71, 0.69, 0.75, 0.78, 0.81, 0.81, 0.82, 0.79, 0.79, 0.77, 0.78, 0.82,
    0.85, 0.94, 0.98, 1.0, 0.98, 0.92, 0.76, 0.64, 0.58, 0.52, 0.51, 0.49, 0.49, 0.48, 0.5, 0.53, 0.55, 0.59, 0.64,
    0.64, 0.61, 0.53, 0.51, 0.48, 0.46, 0.46, 0.44, 0.41, 0.37, 0.34, 0.3, 0.27, 0.25,
] + [0.1] * 29


def _heatmap() -> list[dict[str, float]]:
    return [{"start_time": i * 2.06, "end_time": (i + 1) * 2.06, "value": v} for i, v in enumerate(GRAPH)]


class _Conn:
    def __init__(self) -> None:
        self.rows: list[tuple] = []

    def cursor(self) -> Self:
        return self

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, sql: str, params: tuple = ()) -> None:
        if "INSERT" in sql:
            self.rows.append(params)

    def commit(self) -> None:
        return None


def test_replay_peaks_finds_the_moments_and_skips_the_opening() -> None:
    points = fetch_replay_points("x", extract=lambda _: {"heatmap": _heatmap()})
    peaks = replay_peaks(points)
    assert [(round(lo), round(hi)) for lo, hi, _ in peaks[:2]] == [(80, 91), (8, 14)]
    assert all(lo > 2.06 for lo, _, _ in peaks)
    assert len(peaks) <= 5
    assert replay_peaks([]) == []


def test_a_flat_graph_has_no_peak() -> None:
    assert replay_peaks([(float(i), i + 1.0, 0.5) for i in range(20)]) == []


def test_video_id_of_reads_links_and_ids() -> None:
    for link in ("https://youtu.be/l17UIwAFOyk?is=abc", "https://www.youtube.com/watch?v=l17UIwAFOyk&t=5",
                 "https://youtube.com/shorts/l17UIwAFOyk", "l17UIwAFOyk"):
        assert video_id_of(link) == "l17UIwAFOyk"


def test_collect_peaks_records_a_missing_graph_skips_an_error_and_stops_on_a_block() -> None:
    asked: list[str] = []

    def extract(vid: str) -> dict:
        asked.append(vid)
        if vid == "gone":
            raise RuntimeError("Video unavailable")
        if vid == "blocked":
            raise RuntimeError("HTTP Error 429: Too Many Requests")
        return {"heatmap": None}

    conn = _Conn()
    waits: list[float] = []
    read = collect_peaks(conn, ["none", "gone", "blocked", "never"], delay=3, extract=extract, sleep=waits.append)
    assert asked == ["none", "gone", "blocked"]
    assert read == 1
    assert conn.rows == [("none", 0)]
    assert waits == [3, 3]
