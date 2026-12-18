"""Ticketmaster shows at public venues only (#4556). Offline: saved stand-in responses, no key, no database."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from ingestion.ticketmaster import bronze, discovery
from ingestion.ticketmaster.client import DiscoveryClient, TicketmasterError, api_key
from ingestion.ticketmaster.parse import parse_event, parse_venue

PAGE = json.loads(
    (
        Path(__file__).parent / "fixtures" / "ticketmaster" / "events_page.json"
    ).read_text()
)
KEY = "stand-in-key-not-real-0000"


def _client(handler) -> DiscoveryClient:
    return DiscoveryClient(
        KEY,
        client=httpx.Client(transport=httpx.MockTransport(handler)),
        min_interval_s=0.0,
    )


def test_events_parse_to_what_the_site_shows() -> None:
    first, second, test_entity = (parse_event(e) for e in PAGE["_embedded"]["events"])
    assert first is not None and first.ticketmaster_event_id == "tmTestEvent1"
    assert first.local_date == date(2027, 4, 1) and first.local_time == "19:30"
    assert (
        first.ticketmaster_venue_id == "tmTestVenue1"
        and first.classification_segment == "Music"
    )
    assert (
        first.event_url == "https://www.ticketmaster.com/event/TEST0001"
        and first.status_code == "onsale"
    )
    # A time Ticketmaster hasn't announced is no time, never a guessed one.
    assert second is not None and second.local_time is None
    # Test entities are never stored.
    assert test_entity is None


def test_a_venue_parses_with_its_place() -> None:
    v = parse_venue(PAGE["_embedded"]["events"][0]["_embedded"]["venues"][0])
    assert v is not None and (v.name, v.city, v.state_code, v.latitude) == (
        "Test Amphitheater",
        "Testville",
        "AL",
        33.2,
    )


def test_no_key_means_no_request(monkeypatch) -> None:
    monkeypatch.delenv("TICKETMASTER_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="TICKETMASTER_API_KEY"):
        api_key()
    monkeypatch.setattr(
        discovery,
        "api_key",
        lambda: (_ for _ in ()).throw(RuntimeError("TICKETMASTER_API_KEY is not set")),
    )
    monkeypatch.setattr("dotenv.load_dotenv", lambda *a, **k: None)
    called: list[str] = []
    monkeypatch.setattr("psycopg2.connect", lambda *a, **k: called.append("db"))
    assert discovery.main(["events", "--state", "AL"]) == 2
    assert called == []


def test_a_refusal_stops_and_never_shows_the_key() -> None:
    c = _client(
        lambda request: httpx.Response(
            429, json={"fault": {"faultstring": "Rate limit quota violation"}}
        )
    )
    with pytest.raises(TicketmasterError) as err:
        list(c.venue_events("tmTestVenue1"))
    assert err.value.status == 429 and KEY not in str(err.value)
    assert c.requests == 1


def test_pages_stop_at_the_last_page_and_at_the_1000_window() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.url.params["page"])
        body = {
            "_embedded": {"events": PAGE["_embedded"]["events"][:1]},
            "page": {"totalPages": 50},
        }
        return httpx.Response(200, json=body)

    assert len(list(_client(handler).venue_events("tmTestVenue1"))) == 5
    assert seen == [
        "0",
        "1",
        "2",
        "3",
        "4",
    ]  # 5 pages of 200 = the API's 1,000-result window


class _Cur:
    """Stands in for a psycopg2 cursor: answers the matched-venue query, records every statement."""

    def __init__(self, venue_ids: list[str]) -> None:
        self.venue_ids, self.sql = venue_ids, []
        self.connection = self

    def execute(self, sql: str, params=None) -> None:
        self.sql.append((sql, params))

    def fetchall(self):
        return [(v,) for v in self.venue_ids]

    def commit(self) -> None:
        pass


def test_events_are_asked_for_only_at_matched_public_venues() -> None:
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.params["venueId"])
        return httpx.Response(200, json=PAGE)

    cur = _Cur(["tmTestVenue1"])
    assert (
        discovery.read_events(
            _client(handler), cur, state="AL", city="Testville", dry_run=False
        )
        == 2
    )
    assert asked == ["tmTestVenue1"]
    assert "public_venue_ticketmaster" in cur.sql[0][0]
    stored = [p for s, p in cur.sql if s == bronze.EVENT_UPSERT]
    assert [p["ticketmaster_event_id"] for p in stored] == [
        "tmTestEvent1",
        "tmTestEvent2",
    ]
    # The read is logged even when it returns nothing, so dbt stops serving events the venue no longer lists.
    assert [p for s, p in cur.sql if s == bronze.VENUE_READ_UPSERT][0][:2] == (
        "tmTestVenue1",
        2,
    )


def test_a_taken_down_event_is_never_stored_again() -> None:
    assert f"NOT EXISTS (SELECT 1 FROM {bronze.REMOVED_TABLE}" in bronze.EVENT_UPSERT


def test_only_a_local_warehouse_is_written() -> None:
    with pytest.raises(RuntimeError, match="local warehouse only"):
        bronze.local_dsn("postgresql://u:p@example.neon.tech/db")
    assert bronze.local_dsn("postgresql://u:p@localhost:5433/db").endswith("/db")
