"""--title-regex keeps only matching titles from a shared regional channel (#2209). No network."""

from __future__ import annotations

import re

from scrapers.youtube.load_youtube_events_to_postgres import filter_videos_by_title

VIDEOS = [
    {"title": "Mason County Commission Dec. 15, 2026"},
    {"title": "Mason County Commission Briefings Dec. 21, 2026"},
    {"title": "St. David Episcopal Church Service Dec. 6, 2026"},
    {"title": "Basketball: Shelton at North Mason"},
    {"title": "Port of Allyn Commission Dec. 14, 2026"},
    {"title": None},
]


def test_keeps_only_matching_titles() -> None:
    kept, dropped = filter_videos_by_title(VIDEOS, re.compile(r"^Mason County Commission", re.IGNORECASE))
    assert [v["title"] for v in kept] == [
        "Mason County Commission Dec. 15, 2026",
        "Mason County Commission Briefings Dec. 21, 2026",
    ]
    assert dropped == 4


def test_case_insensitive() -> None:
    kept, _ = filter_videos_by_title([{"title": "MASON COUNTY COMMISSION special"}], re.compile("^mason county commission", re.IGNORECASE))
    assert len(kept) == 1
