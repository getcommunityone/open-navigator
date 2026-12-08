"""Parser tests for the CoC Alliance conference loader (#2181). Offline: a fixture cut from the live page."""

from __future__ import annotations

from pathlib import Path

import httpx

from ingestion.conferences import cocalliance

FIXTURE = Path(__file__).parent / "fixtures" / "conferences" / "cocalliance.html"


def test_parse_events_reads_only_event_objects():
    events = cocalliance.parse_events(FIXTURE.read_text())
    assert len(events) == 4  # the Organization block is skipped
    assert {e["@type"] for e in events} == {"Event"}
    first = events[0]
    assert first["name"] == "NACCL Annual National Convening"
    assert first["startDate"] == "2026-12-08"
    assert first["location"]["name"] == "Hilton San Diego Bayfront, San Diego, CA"
    assert first["organizer"]["name"] == "National Association of Continuum of Care Leaders"
    assert first["url"] == "https://naccl.org/convening"


def test_parse_events_keeps_city_less_locations():
    names = [e["location"]["name"] for e in cocalliance.parse_events(FIXTURE.read_text())]
    assert "City not posted yet" in names


def test_parse_events_handles_graph_and_bad_json():
    html = (
        '<script type="application/ld+json">{not json</script>'
        '<script type="application/ld+json">{"@graph":[{"@type":"Event","name":"A"}]}</script>'
    )
    assert [e["name"] for e in cocalliance.parse_events(html)] == ["A"]


def test_fetch_stops_on_block_without_retry():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.headers["user-agent"])
        return httpx.Response(429)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert cocalliance.fetch(client) is None
    assert len(calls) == 1


def test_fetch_returns_body_on_200():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="ok"))) as client:
        assert cocalliance.fetch(client) == "ok"
