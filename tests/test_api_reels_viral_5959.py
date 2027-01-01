"""Curated viral full-segment clips in GET /api/reels (#5959). The DB layer is mocked."""

from __future__ import annotations

import json
from typing import Any

from api import reel_search
from tests.test_api_reels_5432 import _Conn, _get, _no_officials_load, _row  # noqa: F401


def _viral_row(reel_id: str = "viral-ravenna-2026-04-10", **over: Any) -> dict[str, Any]:
    return _row(
        reel_id,
        **{
            "kind": "viral",
            "event_decision_id": None,
            "event_meeting_id": None,
            "video_id": "MrVXTejK4kI",
            "player": "youtube",
            "media_url": None,
            "window_start_seconds": 2186,
            "clip_start_seconds": 2186,
            "clip_end_seconds": 2448,
            "headline": "Resident speaks against proposed AI data center and water use",
            "outcome": None,
            "vote_yes": None,
            "vote_no": None,
            "topics": json.dumps([{"slug": "viral", "name": "Viral"}]),
            "topic_mentions": None,
            "matched_phrases": None,
            "viral_category": "development_projects",
            "viral_view_count": 1300000,
            "viral_source_url": "https://www.tiktok.com/@moreperfectunion/video/7628276009485258014",
            "viral_checked_date": "2026-12-31",
            **over,
        },
    )


def test_viral_clips_return_metadata_and_view_order(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    conn = _Conn([_viral_row()], total=1)
    r = _get(monkeypatch, conn, kinds="viral")
    assert r.status_code == 200
    body = r.json()
    assert body["kinds"] == ["viral"]
    assert body["total"] == 1
    item = body["items"][0]
    assert item["viral_category"] == "development_projects"
    assert item["viral_view_count"] == 1300000
    assert item["viral_checked_date"] == "2026-12-31"
    assert item["end_seconds"] - item["start_seconds"] == 262
    sql = conn.calls[1][0]
    assert "viral_view_count" in sql and "DESC" in sql


def test_viral_category_filter_and_unknown_422(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    conn = _Conn([_viral_row()], total=1)
    r = _get(monkeypatch, conn, kinds="viral", viral_category="development_projects")
    assert r.status_code == 200
    assert "c.viral_category = $1::text" in conn.calls[0][0]
    assert conn.calls[0][1][0] == "development_projects"
    assert _get(monkeypatch, conn, kinds="viral", viral_category="not_real").status_code == 422


def test_vimeo_player_keeps_media_url(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    row = _viral_row(
        "viral-vimeo-test",
        video_id="vimeo:1251798739",
        player="vimeo",
        media_url="https://vimeo.com/1251798739",
    )
    item = _get(monkeypatch, _Conn([row], total=1), kinds="viral").json()["items"][0]
    assert item["player"] == "vimeo"
    assert item["media_url"] == "https://vimeo.com/1251798739"


def test_unsafe_viral_clip_excluded(monkeypatch) -> None:
    monkeypatch.setattr(reel_search, "_served", {"officials": None, "clips": {}})
    bad = _viral_row("viral-unsafe", headline="Onlyfans promo clip")
    good = _viral_row("viral-safe")
    body = _get(monkeypatch, _Conn([bad, good], total=2), kinds="viral").json()
    assert [i["reel_id"] for i in body["items"]] == ["viral-safe"]
    assert body["total"] == 1
