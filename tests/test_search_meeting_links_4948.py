"""Unit tests for internal meeting URL routing in search results (#4948)."""

from api.routes.search_postgres import _internal_meeting_url


def test_youtube_video_id_uses_internal_video_page() -> None:
    assert _internal_meeting_url("dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ") == (
        "/meetings/video/dQw4w9WgXcQ"
    )
    assert _internal_meeting_url("dQw4w9WgXcQ", None) == "/meetings/video/dQw4w9WgXcQ"


def test_openpublica_video_id_uses_openpublica_page() -> None:
    assert _internal_meeting_url("openpublica:abc123", "https://www.openpublica.com/meetings/abc123") == (
        "/meetings/openpublica/abc123"
    )
    assert _internal_meeting_url("openpublica:abc123", None) == "/meetings/openpublica/abc123"


def test_missing_video_id_falls_back_to_video_url_or_empty() -> None:
    assert _internal_meeting_url(None, "https://example.org/meeting.mp4") == "https://example.org/meeting.mp4"
    assert _internal_meeting_url("", None) == ""
    assert _internal_meeting_url(None, None) == ""
