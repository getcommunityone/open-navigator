"""Open Publica file clips in /api/reels (#5702). The DB layer is mocked: rows are test stand-ins."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from api import reel_search
from api.routes import reels
from tests.test_api_reels_5432 import _Conn, _get, _no_officials_load, _row  # noqa: F401


def _file_row(reel_id: str = "topic-op1", **over: Any) -> dict[str, Any]:
    return _row(
        reel_id,
        **{
            "kind": "topic",
            "event_decision_id": None,
            "event_meeting_id": None,
            "video_id": "openpublica:op123",
            "player": "file",
            "media_url": "https://archive.org/download/test-town/meeting.mp4",
            "headline": "Housing",
            "outcome": None,
            "vote_yes": None,
            "vote_no": None,
            "topics": json.dumps([{"slug": "housing", "name": "Housing"}]),
            "topic_mentions": 5,
            "matched_phrases": ["housing"],
            **over,
        },
    )


def test_file_clip_exposes_player_and_media_url(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    conn = _Conn([_file_row()], total=1)
    body = _get(monkeypatch, conn, kinds="topic").json()
    item = body["items"][0]
    assert item["player"] == "file"
    assert item["media_url"] == "https://archive.org/download/test-town/meeting.mp4"
    assert item["video_id"] == "openpublica:op123"
    assert item["event_meeting_id"] is None


def test_youtube_clip_defaults_to_youtube_player_and_null_media_url(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    conn = _Conn([_row("d1")], total=1)
    item = _get(monkeypatch, conn).json()["items"][0]
    assert item["player"] == "youtube"
    assert item["media_url"] is None


def test_columns_read_player_and_media_url_safely() -> None:
    assert "to_jsonb(c) ->> 'player' AS player" in reels._COLUMNS
    assert "to_jsonb(c) ->> 'media_url' AS media_url" in reels._COLUMNS


def test_a_portal_clip_names_its_meeting_page(monkeypatch) -> None:
    """The id is the one stg_bronze_platform_meeting makes: md5(platform | meeting_uid) (#5988)."""
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    row = _file_row(video_id="civicclerk:town.portal:12", media_url="https://media.example.gov/town/12.mp4")
    item = _get(monkeypatch, _Conn([row], total=1), kinds="topic").json()["items"][0]
    assert item["player"] == "file"
    assert item["platform_meeting_id"] == hashlib.md5(b"civicclerk|town.portal:12").hexdigest()


def test_other_clips_name_no_portal_page() -> None:
    assert [reels.platform_meeting_id(v) for v in ("abcdefghijk", "openpublica:op123", "ia:item")] == [None, None, None]


def test_a_copy_that_starts_at_another_second_says_by_how_much(monkeypatch) -> None:
    """#6010. The JSON read gives the number as text; a table built before the column gives none."""
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    rows = [_file_row("a", video_id="abcdefghijk", media_offset_seconds="272.500"), _file_row("b", media_offset_seconds="0.000"), _row("d1", media_offset_seconds="5")]
    items = _get(monkeypatch, _Conn(rows, total=3)).json()["items"]
    assert [i["media_offset_seconds"] for i in items] == [272.5, None, None]
    assert "to_jsonb(c) ->> 'media_offset_seconds'" in reels._COLUMNS
