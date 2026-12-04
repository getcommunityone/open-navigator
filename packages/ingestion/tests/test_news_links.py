"""Link classifier for news items (#1672): no network, no database."""

import pytest
from ingestion.news.links import classify_link, host_of, youtube_video_id

VID = "dQw4w9WgXcQ"


@pytest.mark.parametrize("url", [
    f"https://www.youtube.com/watch?v={VID}",
    f"https://youtube.com/watch?feature=share&v={VID}&t=30s",
    f"https://youtu.be/{VID}",
    f"https://youtu.be/{VID}?si=abc123&t=5",
    f"https://www.youtube.com/embed/{VID}?si=abc",
    f"https://www.youtube-nocookie.com/embed/{VID}",
    f"https://www.youtube.com/live/{VID}?feature=share",
    f"https://www.youtube.com/shorts/{VID}",
    f"https://m.youtube.com/watch?v={VID}",
])
def test_every_youtube_form_gives_same_video_id(url):
    assert youtube_video_id(url) == VID
    assert classify_link(url) == ("youtube_video", VID)


@pytest.mark.parametrize("url", [
    "https://youtube.com/channel/UChIlR_Uhv1366IAxT1ORbTA",
    "https://youtube.com/user/houstonpublicmedia",
    "https://youtube.com/@OklahomasOwn",
    "https://www.youtube.com/c/SomeName",
])
def test_youtube_channels(url):
    assert classify_link(url) == ("youtube_channel", None)


@pytest.mark.parametrize("url,expected", [
    ("https://www.tuscaloosa.gov/agenda", "government_page"),
    ("https://cityofx.gov/files/minutes.pdf", "government_document"),
    ("https://www.courtlistener.com/opinion/1/x/", "court_record"),
    ("https://www.uscourts.gov/cases", "court_record"),
    ("https://ecf.txnd.uscourts.gov/doc1", "court_record"),
    ("https://example.com/page", "other"),
    ("https://www.youtube.com/", "other"),
    ("not a url", "other"),
    ("", "other"),
])
def test_link_kinds(url, expected):
    assert classify_link(url)[0] == expected


def test_uscourts_is_not_a_government_page():
    assert classify_link("https://www.uscourts.gov/")[0] == "court_record"


def test_host_of_strips_www_and_port():
    assert host_of("https://WWW.Example.gov:8080/x") == "example.gov"
