"""Curated viral full-segment clips in GET /api/reels (#5959). The DB layer is mocked."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from api import reel_search
from api.content_safety import is_unsafe, is_unsafe_speech
from scrapers.youtube.viral_categories import VIRAL_CATEGORY_SLUGS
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


def test_curated_viral_seed_rows_pass_safety_and_duration_gates() -> None:
    seed_path = Path(__file__).resolve().parents[1] / "dbt_project" / "seeds" / "curated_viral_reel_seed.csv"
    with seed_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 19
    ids = [r["reel_id"] for r in rows]
    assert len(ids) == len(set(ids))
    expected = {
        "viral-chicago-2026-12-02",
        "viral-pasadena-2026-12-01",
        "viral-hillsboro-2026-06-16",
        "viral-memphis-2026-10-06",
        "viral-broken-arrow-2026-01-12",
        "viral-long-beach-2026-09-01",
        "viral-westminster-2026-11-18",
        "viral-hisd-2026-08-13",
        "viral-jonesboro-2026-12-12",
        "viral-loganville-2026-11-12",
        "viral-pittsburg-2026-07-20",
        "viral-hillsboro-2025-11-04",
    }
    assert expected.issubset(set(ids))
    for r in rows:
        assert r["speaker_adult_verified"] in {"true", "false"}, r["reel_id"]
        if r["speaker_adult_verified"] == "false":
            assert "school" not in r["jurisdiction_id"].lower(), r["reel_id"]
            assert "school" not in r["body_name"].lower(), r["reel_id"]
            assert "board of education" not in r["body_name"].lower(), r["reel_id"]
            assert "board of managers" not in r["body_name"].lower(), r["reel_id"]
        assert r["safety_approved"] == "true", r["reel_id"]
        dur = int(r["end_seconds"]) - int(r["start_seconds"])
        assert 15 <= dur <= 360, f"{r['reel_id']} duration={dur}"
        assert r["viral_category"] in VIRAL_CATEGORY_SLUGS, r["reel_id"]
        assert not is_unsafe_speech(r["headline"]), r["reel_id"]
        assert not is_unsafe(r["headline"], r["body_name"]), r["reel_id"]
