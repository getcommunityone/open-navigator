"""A New Jersey channel that films many governments is filed video by video, never whole under one city (#5070)."""

from __future__ import annotations

import csv
import re
from pathlib import Path

CHANNEL = "UCK2FalZUk86UEXRWt-lFRDQ"
SEED = Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "youtube_channel_attribution_override.csv"


def _rows() -> list[dict[str, str]]:
    with SEED.open(newline="", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if r["channel_id"] == CHANNEL]


def test_the_channel_itself_belongs_to_no_government() -> None:
    whole = [r for r in _rows() if not r["video_id"]]
    assert len(whole) == 1
    assert whole[0]["jurisdiction_id"] == ""
    assert whole[0]["state_code"] == "NJ"


def test_each_video_is_filed_under_the_government_its_title_starts_with() -> None:
    videos = [r for r in _rows() if r["video_id"]]
    assert len(videos) > 1000
    assert len({r["video_id"] for r in videos}) == len(videos)
    for r in videos:
        place, code = r["jurisdiction_id"].rsplit("_", 1)
        name = place.replace("_", " ") + (" county" if len(code) == 5 else "")
        title = re.sub(r"^title: |\*[^*]*\*\s*|LIVE:?\s*", "", r["evidence"]).lower()
        assert title.startswith(name) or f"meeting of the {name}" in title, r


def test_a_school_board_is_never_filed_under_the_city() -> None:
    for r in _rows():
        if r["video_id"]:
            assert not re.search(r"board of ed|\bBOE\b|school", r["evidence"], re.I), r
