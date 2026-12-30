"""CivicClerk hosts most recordings itself; the reader keeps that link (#5753)."""

from __future__ import annotations

import pytest
from scrapers.platforms.public_portals import meetings_from_civicclerk

MP4 = "https://cpmedia.azureedge.net/exampletown/abc.mp4"
STREAM = "https://cpmedia.azureedge.net/exampletown/stream.mp4"


def _read(**patch):
    event = {"id": 1, "eventName": "City Council", "startDateTime": "2026-12-14T18:00:00Z", "hasMedia": True, **patch}
    (meeting,) = meetings_from_civicclerk([event], tenant="exampletown")
    return meeting


@pytest.mark.parametrize(
    ("patch", "url", "status"),
    [
        ({"mediaSourcePathMp4": MP4, "mediaStreamPath": STREAM}, MP4, "queued_whisper"),
        ({"mediaSourcePathMp4": "", "mediaStreamPath": STREAM}, STREAM, "queued_whisper"),
        ({"mediaSourcePathMp4": MP4, "youtubeVideoId": "abcdefghijk"},
         "https://www.youtube.com/watch?v=abcdefghijk", "queued_whisper"),
        ({"mediaSourcePathMp4": MP4, "externalMediaUrl": "https://vimeo.com/1"}, "https://vimeo.com/1", "queued_whisper"),
        ({"mediaStreamPath": "http://plain.example/a.mp4"}, None, "video_url_unknown"),
        ({"mediaStreamPath": "file.mp4"}, None, "video_url_unknown"),
        ({"hasMedia": False, "mediaSourcePathMp4": MP4}, None, "no_video"),
        ({"mediaSourcePathMp4": None}, None, "video_url_unknown"),
    ],
)
def test_the_hosted_file_is_the_last_choice_for_the_video_link(patch, url, status) -> None:
    meeting = _read(**patch)
    assert meeting.video_url == url
    assert meeting.transcription_status == status
    assert meeting.video_url_source == ("civicclerk" if url else None)
