"""Adding one story or video to one town by hand (#5796). No network, no database."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from ingestion.data_centers.news_feeds import read_feed_seed
from ingestion.news import add_place_story as m

NOW = datetime(2026, 12, 30, tzinfo=UTC)
TOWN = "mountain_brook_0151696"
WATCH = '<meta itemprop="datePublished" content="2026-01-30T04:55:37-08:00"><meta itemprop="name" content="x">'
CARD = '{"title": "City of Mountain Brook to stop streaming public meetings", "author_name": "Alabama\'s 42"}'
ARTICLE = """<meta property="og:title" content="City&#39;s council votes"><meta content='Village Living' property='og:site_name'>
<meta property="article:published_time" content="2026-02-10T09:00:00Z">"""


class Client:
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), []

    def get(self, url, **kw):
        self.calls.append(url)
        status, text = self.answers.pop(0)
        return SimpleNamespace(status_code=status, text=text)


def test_a_video_is_read_only_after_the_vpn_guard_passes():
    client, guarded = Client((200, CARD), (200, WATCH)), []

    def guard():
        guarded.append(len(client.calls))

    url, facts = m.read_youtube("iiHbWNFFQmI", client=client, guard=guard, sleep=lambda s: None)
    assert guarded == [0, 1]  # before each request
    assert url == "https://www.youtube.com/watch?v=iiHbWNFFQmI"
    assert facts.title == "City of Mountain Brook to stop streaming public meetings"
    assert facts.published_at.date().isoformat() == "2026-01-30"


def test_no_request_is_made_when_the_vpn_is_off():
    client = Client()

    def guard():
        raise RuntimeError("VPN is off")

    with pytest.raises(RuntimeError):
        m.read_youtube("iiHbWNFFQmI", client=client, guard=guard)
    assert client.calls == []


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_at_once(status):
    client = Client((status, ""))
    with pytest.raises(m.StoryError, match="refused"):
        m.read_youtube("iiHbWNFFQmI", client=client, guard=lambda: None, sleep=lambda s: None)
    assert len(client.calls) == 1


def test_an_articles_own_headline_publisher_and_date_are_read():
    url, facts = m.read_article("https://www.villagelivingonline.com/news/x/?utm_source=a", fetcher=Client((200, ARTICLE)))
    assert "utm_source" not in url
    assert (facts.title, facts.publisher) == ("City's council votes", "Village Living")
    assert facts.published_at == datetime(2026, 2, 10, 9, tzinfo=UTC)


def test_a_date_in_the_page_data_is_read_when_no_meta_has_it():
    assert m.page_facts('{"datePublished": "2026-02-10"}').published_at == datetime(2026, 2, 10, tzinfo=UTC)


@pytest.mark.parametrize("facts,why", [
    (m.PageFacts(None, "CBS 42", NOW), "headline"),
    (m.PageFacts("A headline", None, NOW), "published it"),
    (m.PageFacts("A headline", "CBS 42", None), "when it was published"),
    (m.PageFacts("A headline", "CBS 42", datetime(2027, 6, 1, tzinfo=UTC)), "future"),
])
def test_a_page_that_leaves_something_out_is_refused_not_guessed(facts, why):
    with pytest.raises(m.StoryError, match=why):
        m.build_story(TOWN, "AL", "https://x.example/a", facts, publisher=None, media_type="article", now=NOW)


def test_the_row_carries_the_town_and_no_article_text():
    facts = m.PageFacts("Headline", "Alabama's 42", NOW)
    story = m.build_story(TOWN, "AL", "https://x.example/a", facts, publisher="CBS 42", media_type="video", now=NOW)
    row = dict(zip(m.store.ITEM_COLUMNS, m.item_row(story), strict=True))
    assert row["source"] == "place_pick" and row["publisher"] == "CBS 42" and row["media_type"] == "video"
    assert row["raw"].adapted == {"jurisdiction_id": TOWN, "state_code": "AL"}
    assert row["snippet"] is None and row["transcript_url"] is None


def test_one_story_can_be_added_to_two_towns():
    facts = m.PageFacts("Headline", "CBS 42", NOW)
    ids = {m.build_story(t, "AL", "https://x.example/a", facts, publisher=None, media_type="article", now=NOW).news_item_id
           for t in (TOWN, "homewood_0135896")}
    assert len(ids) == 2


def test_mountain_brooks_own_paper_is_read_every_night():
    feed = next(f for f in read_feed_seed(None) if f.outlet_key == "village-living")
    assert feed.usable and not feed.is_template and feed.state_code == "AL"
