"""Unit tests for archive.org speaker-still selector (#4241)."""

from __future__ import annotations

import pytest
from ingestion.openpublica.speaker_stills import (
    ArchiveThumb,
    SpeakerTurn,
    archive_item_url,
    extract_archive_item,
    parse_archive_thumbnails,
    select_speaker_stills,
)


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://archive.org/details/milford-council-2026-01", "milford-council-2026-01"),
        ("https://archive.org/download/san-antonio_123/video.mp4", "san-antonio_123"),
        ("https://archive.org/embed/city.meeting-42?start=60", "city.meeting-42"),
        ("http://archive.org/details/insecure-item", None),
        ("https://example.org/details/not-archive", None),
        ("https://archive.org/details/..evil", None),
        ("https://archive.org/search?q=council", None),
        (None, None),
    ],
)
def test_extract_archive_item(url, expected):
    assert extract_archive_item(url) == expected


def test_parse_archive_thumbnails_filters_and_sorts():
    files = [
        {"name": "council.thumbs/council_000180.jpg"},
        {"name": "council.thumbs/council_000060.jpg"},
        {"name": "council.thumbs/council_000060.jpg"},  # duplicate timestamp
        {"name": "council.mp4"},
        {"name": "../escape.thumbs/x_000120.jpg"},
        {"name": "council.thumbs/council_000240.jpg"},
    ]
    thumbs = parse_archive_thumbnails("city-council-1", files)
    assert [t.seconds for t in thumbs] == [60, 180, 240]
    assert thumbs[0].still_url == (
        "https://archive.org/download/city-council-1/council.thumbs/council_000060.jpg"
    )
    assert thumbs[0].item_url == archive_item_url("city-council-1")


def test_select_speaker_stills_picks_midpoint_and_longest_turn():
    thumbs = [
        ArchiveThumb(seconds=s, still_url=f"https://archive.org/download/it/x_{s:06d}.jpg", item_url="https://archive.org/details/it")
        for s in (60, 120, 180, 240, 300)
    ]
    turns = [
        # Short turn (100..130, 30s) contains 120
        SpeakerTurn("m1", 1, 100, 130, role="official"),
        # Longer turn (170..310, 140s) midpoint 240 -> picks 240
        SpeakerTurn("m1", 1, 170, 310, role="official"),
        # Staff turn (58..64, 6s) with margin=2 -> [60, 62] includes 60
        SpeakerTurn("m1", 2, 58, 64, role="staff"),
        # Margin excludes thumb right at boundary (119..125, margin=2 -> [121, 123])
        SpeakerTurn("m1", 3, 119, 125, role="official"),
    ]
    rows = select_speaker_stills(thumbs, turns, min_margin_seconds=2)
    assert [(r.meeting_id, r.speaker_number, r.still_seconds, r.turn_start_seconds, r.turn_end_seconds) for r in rows] == [
        ("m1", 1, 240, 170, 310),
        ("m1", 2, 60, 58, 64),
    ]


def test_select_speaker_stills_enforces_privacy_rules():
    thumbs = [
        ArchiveThumb(seconds=120, still_url="https://archive.org/download/it/x_000120.jpg", item_url="https://archive.org/details/it"),
        ArchiveThumb(seconds=120, still_url="https://evil.example/x_000120.jpg", item_url="https://evil.example/it"),
    ]
    turns = [
        SpeakerTurn("m1", 1, 100, 150, role="public"),      # resident blocked
        SpeakerTurn("m1", 2, 100, 150, role="resident"),    # resident blocked
        SpeakerTurn("m1", 3, 100, 150, role="unknown"),     # unknown blocked
        SpeakerTurn("m1", 4, 100, 150, role="official", mentions_minor=True),  # minor blocked
        SpeakerTurn("m1", 4, 160, 200, role="official", mentions_minor=False), # same speaker flagged minor in meeting
        SpeakerTurn("m1", 5, 100, 150, role="official"),    # allowed
        SpeakerTurn("m_sb", 1, 100, 150, role="official", is_school_board=True),  # school board blocked
        SpeakerTurn("m_sb", 2, 100, 150, role="staff"),     # same school board meeting blocked
    ]
    rows = select_speaker_stills(thumbs, turns)
    assert len(rows) == 1
    assert rows[0].meeting_id == "m1"
    assert rows[0].speaker_number == 5
    assert rows[0].still_url.startswith("https://archive.org/")


def test_select_speaker_stills_empty_and_invalid_margin():
    thumbs = [ArchiveThumb(seconds=60, still_url="https://archive.org/download/it/x_000060.jpg", item_url="https://archive.org/details/it")]
    assert select_speaker_stills([], []) == []
    with pytest.raises(ValueError, match="min_margin_seconds"):
        select_speaker_stills(thumbs, [], min_margin_seconds=-1)
