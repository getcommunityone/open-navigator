"""The Facebook meeting downloader takes one public video and makes paid-reader entries (#3465)."""

from datetime import date
from pathlib import Path

import pytest
from ingestion.manual_recording import facebook as fb


@pytest.mark.parametrize(
    "url",
    [
        "https://www.facebook.com/CityOfDothan/videos/1234567890",
        "https://www.facebook.com/CityOfDothan/videos/council-meeting/1234567890/",
        "https://facebook.com/watch/?v=1234567890",
        "https://m.facebook.com/watch?v=1234567890",
        "https://www.facebook.com/reel/1234567890",
        "https://www.facebook.com/share/v/AbC123xyz/",
        "https://fb.watch/abC-12_x/",
    ],
)
def test_one_video_links_pass(url):
    assert fb.check_video_url(url) == url


@pytest.mark.parametrize(
    "url",
    [
        "https://www.facebook.com/CityOfDothan",
        "https://www.facebook.com/CityOfDothan/posts/pfbid0abc",
        "https://www.facebook.com/groups/123456/",
        "https://www.facebook.com/CityOfDothan/videos/",
        "https://www.facebook.com/watch/?v=abc",
        "https://www.youtube.com/watch?v=abc",
        "ftp://www.facebook.com/x/videos/1",
    ],
)
def test_pages_posts_and_other_hosts_fail(url):
    with pytest.raises(fb.NotOneVideo):
        fb.check_video_url(url)


def test_fetch_audio_records_the_saved_file(tmp_path: Path):
    def fake(url, dest):
        (dest / "987.mp3").write_bytes(b"x")
        return {"id": "987", "title": "Council meeting", "duration": 3725.4}

    got = fb.fetch_audio("https://www.facebook.com/x/videos/987", tmp_path, fetch=fake)
    assert got == {
        "video_id": "987",
        "title": "Council meeting",
        "duration_seconds": 3725,
        "file_path": str((tmp_path / "987.mp3").resolve()),
    }


@pytest.mark.parametrize(
    "msg",
    [
        "HTTP Error 429: Too Many Requests",
        "You must log in to continue",
        "HTTP Error 403",
    ],
)
def test_a_refusal_stops_without_retry(tmp_path: Path, msg):
    calls = []

    def refused(url, dest):
        calls.append(url)
        raise RuntimeError(msg)

    with pytest.raises(fb.StopFetch):
        fb.fetch_audio("https://www.facebook.com/x/videos/987", tmp_path, fetch=refused)
    assert len(calls) == 1


def test_a_list_is_refused(tmp_path: Path):
    def playlist(url, dest):
        raise fb.NotOneVideo("list")

    with pytest.raises(fb.NotOneVideo):
        fb.fetch_audio(
            "https://www.facebook.com/x/videos/987", tmp_path, fetch=playlist
        )


def test_options_are_logged_off_and_named(tmp_path: Path):
    o = fb._ydl_options(tmp_path)
    assert "open-navigator" in o["http_headers"]["User-Agent"]
    assert o["noplaylist"] is True
    assert (
        "cookiefile" not in o and "cookiesfrombrowser" not in o and "username" not in o
    )


def test_row_and_batch_entry():
    saved = {
        "video_id": "987",
        "title": "T",
        "duration_seconds": 3725,
        "file_path": "/data/987.mp3",
    }
    row = fb.recording_row(
        saved, "https://www.facebook.com/x/videos/987", "J1", date(2026, 5, 12), 44
    )
    assert row["recording_id"] == "facebook:987" and row["meeting_lookup_id"] == 44
    entry = fb.batch_entry({**row, "place": "Dothan", "state_code": "AL"})
    assert entry == {
        "video_id": "facebook:987",
        "media_url": "/data/987.mp3",
        "place": "Dothan",
        "state": "AL",
        "date": "2026-05-12",
        "minutes": 63,
    }
    assert (
        fb.batch_entry(
            {**row, "duration_seconds": None, "place": "Dothan", "state_code": "AL"}
        )
        is None
    )
