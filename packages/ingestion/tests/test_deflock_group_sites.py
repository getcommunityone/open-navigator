"""Tests for the DeFlock group-site reader (#2237). Offline: fixture pages and a stub HTTP transport."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx

from ingestion.deflock import group_sites as gs
from ingestion.org_events.fetch import PoliteClient

PAGE = """<html><head>
<meta name="description" content="We organize neighbours about plate readers. Call 205-555-0142 or write organizer@example.org.">
<script type="application/ld+json">{"@type":"Event","name":"Community meeting","startDate":"2027-02-03T18:30:00-06:00","url":"/events/1"}</script>
<script type="application/ld+json">{"@type":"Event","name":"No date"}</script>
</head><body><p>Short.</p></body></html>"""

PARA_PAGE = (
    "<html><body><p>Hi</p><p>"
    + "A neighbourhood group that meets monthly to talk about cameras. " * 8
    + "</p></body></html>"
)


def test_scrub_strips_emails_and_phones():
    out = gs.scrub("Call (205) 555-0142 or +1 205.555.0142, mail me@x.org now")
    assert "@" not in out and "555" not in out
    assert out.startswith("Call") and out.endswith("now")


def test_description_from_meta_is_scrubbed():
    d = gs.describe(PAGE)
    assert d.startswith("We organize neighbours about plate readers.")
    assert "@" not in d and "555" not in d


def test_description_falls_back_to_first_long_paragraph_and_is_capped():
    d = gs.describe(PARA_PAGE)
    assert d.startswith("A neighbourhood group")
    assert len(d) <= gs.MAX_DESCRIPTION


def test_no_description_is_none():
    assert gs.describe("<html><body><p>x</p></body></html>") is None


def test_events_need_a_real_date():
    ev = gs.site_events(PAGE, "https://group.example/")
    assert ev == [
        {
            "title": "Community meeting",
            "start_date": "2027-02-03",
            "url": "https://group.example/events/1",
        }
    ]


def _client(handler):
    return PoliteClient(
        min_interval=0,
        sleep=lambda s: None,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_read_site_stores_row_with_source_and_time():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, text=PAGE, headers={"content-type": "text/html"})

    now = datetime(2026, 12, 19, tzinfo=UTC)
    row = gs.read_site(_client(handler), "k1", "https://group.example/", fetched_at=now)
    assert row["source_url"] == "https://group.example/" and row["fetched_at"] == now
    assert row["http_status"] == 200
    assert json.loads(row["events"])[0]["title"] == "Community meeting"
    assert "@" not in row["description"]


def test_read_site_stops_on_403():
    seen = []

    def handler(req):
        seen.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403)

    client = _client(handler)
    assert (
        gs.read_site(client, "k", "https://a.example/", fetched_at=datetime.now(UTC))
        is None
    )
    assert (
        gs.read_site(
            client, "k2", "https://a.example/other", fetched_at=datetime.now(UTC)
        )
        is None
    )
    assert seen.count("/other") == 0  # host marked blocked: never asked again


def test_read_site_honours_robots():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(
                200,
                text="User-agent: *\nDisallow: /",
                headers={"content-type": "text/plain"},
            )
        raise AssertionError("page must not be fetched")

    assert (
        gs.read_site(
            _client(handler), "k", "https://a.example/", fetched_at=datetime.now(UTC)
        )
        is None
    )


def test_query_visits_only_website_links():
    assert "link_kind = 'website'" in gs.SELECT_SQL
