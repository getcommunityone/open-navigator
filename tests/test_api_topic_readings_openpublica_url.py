"""An Open Publica meeting key is never turned into a YouTube link (#2929)."""

from __future__ import annotations

import pytest

from api.topic_readings import youtube_watch_url


@pytest.mark.parametrize(
    ("video_id", "expected"),
    [
        ("dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        ("openpublica:2f9c1ab7-0001", None),
        ("", None),
        (None, None),
    ],
)
def test_youtube_watch_url(video_id, expected):
    assert youtube_watch_url(video_id) == expected


def test_reading_example_uses_its_own_recording_for_openpublica():
    from api.routes.topic_outcomes import _reading_example

    row = {"video_id": "openpublica:m1", "event_title": "City Council", "meeting_date": None, "state_code": "AL",
           "jurisdiction_name": "Mobile", "label": None, "video_url": "https://openpublica.com/m/m1"}
    assert _reading_example(row).url == "https://openpublica.com/m/m1"
    assert _reading_example({**row, "video_url": None}).url is None
