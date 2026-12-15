"""Tests for unattributing Good Hope, CA creator channel and rejecting gaming/creator channels (#3489)."""

from __future__ import annotations

import csv
from pathlib import Path

from scrapers.discovery.youtube_channel_verification import (
    qualifies_for_bronze_jurisdiction_youtube,
    rejection_reason_for_channel,
)
from scrapers.youtube.pattern_match_gate import (
    looks_like_creator_gaming_videos,
    passes_pattern_match_gate,
)


def test_good_hope_creator_channel_rejected_by_pattern_match_and_video_gate() -> None:
    row = {
        "channel_id": "UC9WgYA5G_bykvIVzGj-vW5A",
        "channel_url": "https://www.youtube.com/@OfficialGoodHope",
        "channel_title": "Home",
        "channel_description": "",
        "discovery_method": "pattern_match",
        "official_meeting_confidence": 0.1,
        "back_links_to_jurisdiction_website": False,
        "sample_video_titles": [
            "Playing Bedwars in Roblox",
            "My merch clip",
            "Join the discord.gg server",
        ],
    }
    assert not passes_pattern_match_gate(
        channel_title=row["channel_title"],
        channel_description=row["channel_description"],
        jurisdiction_name="Good Hope",
        jurisdiction_state_code="CA",
        jurisdiction_homepage="",
        backlinks_to_jurisdiction=False,
    )
    assert not qualifies_for_bronze_jurisdiction_youtube(
        row,
        jurisdiction_type="municipality",
        jurisdiction_name="Good Hope",
        jurisdiction_state_code="CA",
        jurisdiction_homepage="",
    )
    assert (
        rejection_reason_for_channel(
            row,
            jurisdiction_type="municipality",
            jurisdiction_name="Good Hope",
            jurisdiction_state_code="CA",
            jurisdiction_homepage="",
        )
        == "pattern_match_gate_failed"
    )


def test_creator_gaming_video_gate_blocks_even_high_confidence_channels() -> None:
    row = {
        "channel_title": "Good Hope Official",
        "channel_description": "",
        "discovery_method": "manual",
        "official_meeting_confidence": 0.9,
        "back_links_to_jurisdiction_website": False,
        "sample_video_titles": [
            "Roblox Bedwars gameplay episode 1",
            "Minecraft survival let's play",
        ],
    }
    assert looks_like_creator_gaming_videos(row["sample_video_titles"])
    assert not qualifies_for_bronze_jurisdiction_youtube(
        row,
        jurisdiction_type="municipality",
        jurisdiction_name="Good Hope",
        jurisdiction_state_code="CA",
        jurisdiction_homepage="",
    )
    assert (
        rejection_reason_for_channel(
            row,
            jurisdiction_type="municipality",
            jurisdiction_name="Good Hope",
            jurisdiction_state_code="CA",
            jurisdiction_homepage="",
        )
        == "creator_gaming_videos"
    )


def test_creator_gaming_video_gate_allows_real_government_meetings() -> None:
    titles = [
        "Good Hope City Council Regular Meeting - December 2026",
        "Planning Commission Public Hearing",
    ]
    assert not looks_like_creator_gaming_videos(titles)


def test_override_seed_unattributes_good_hope_creator_channel() -> None:
    seed = (
        Path(__file__).resolve().parents[3]
        / "dbt_project"
        / "seeds"
        / "youtube_channel_attribution_override.csv"
    )
    with seed.open(newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["channel_id"] == "UC9WgYA5G_bykvIVzGj-vW5A"]
    assert len(rows) == 1
    assert rows[0]["video_id"] == ""
    assert rows[0]["jurisdiction_id"] == ""
    assert rows[0]["issue"] == "3489"
