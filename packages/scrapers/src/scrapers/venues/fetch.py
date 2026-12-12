"""Polite fetch for venue calendars (#3380), on the shared ``PoliteClient`` (#536).

PoliteClient identifies as open-navigator, reads robots.txt first and refuses a disallowed URL, paces requests to
one at a time per host at least 2 s apart, and raises ``Blocked`` on a 403, a 429 or a bot-check page. This wrapper
adds the one rule specific to venues: a ticket seller is never requested. The ticket link is stored, not followed.
"""

from __future__ import annotations

from typing import Self
from urllib.parse import urlsplit

import httpx

from scrapers.platforms.http import PlatformFetchError, PoliteClient

MIN_INTERVAL_S = 2.0
# Ticket sellers: stored as a link only, never requested (AGENTS.md scraping rules, #3380).
TICKET_HOSTS = (
    "ticketmaster.com",
    "livenation.com",
    "axs.com",
    "etix.com",
    "eventbrite.com",
    "seatgeek.com",
    "stubhub.com",
    "vividseats.com",
    "ticketweb.com",
    "universe.com",
    "dice.fm",
)
TICKET_VENDOR_NAMES = {
    "ticketmaster.com": "Ticketmaster",
    "livenation.com": "Live Nation",
    "axs.com": "AXS",
    "etix.com": "Etix",
    "eventbrite.com": "Eventbrite",
    "seatgeek.com": "SeatGeek",
    "stubhub.com": "StubHub",
    "vividseats.com": "Vivid Seats",
    "ticketweb.com": "TicketWeb",
    "universe.com": "Universe",
    "dice.fm": "DICE",
}


class TicketHostRefused(PlatformFetchError):
    """A request to a ticket seller was attempted and refused before any network call."""

    status = "ticket_host_refused"


def is_ticket_host(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in TICKET_HOSTS)


class VenueFetcher:
    """GET a venue's own pages; refuses ticket sellers; everything else is the PoliteClient's rules."""

    def __init__(
        self, client: httpx.AsyncClient | None = None, *, use_vpn_bypass: bool = False
    ) -> None:
        self._polite = PoliteClient(
            client, min_interval_s=MIN_INTERVAL_S, use_vpn_bypass=use_vpn_bypass
        )

    @property
    def requests(self) -> int:
        return self._polite.requests

    async def get(self, url: str) -> httpx.Response:
        if is_ticket_host(url):
            raise TicketHostRefused(f"never fetch a ticket seller: {url}")
        return await self._polite.get(url)

    async def aclose(self) -> None:
        await self._polite.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()
