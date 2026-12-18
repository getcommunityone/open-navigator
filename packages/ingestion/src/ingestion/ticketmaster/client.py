"""A small, slow client for the Ticketmaster Discovery API v2 (#4556).

The API takes the key in the query string. The key is never logged: errors name the path, not the URL, and the
process's log redaction (``core_lib.redact``) blanks any credential-named environment value as well.
"""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from typing import Any, Self

import httpx
from loguru import logger

BASE_URL = "https://app.ticketmaster.com/discovery/v2"
USER_AGENT = "open-navigator/1.0 (communityone.com/about)"
# The docs give 2 to 5 requests a second and 5,000 a day; this reader stays at one a second.
MIN_INTERVAL_S = 1.0
PAGE_SIZE = 200
# Deep paging stops at size * page < 1000 on the Discovery API.
MAX_RESULTS = 1000


class TicketmasterError(RuntimeError):
    """The API refused or failed; the run stops rather than retrying harder."""

    def __init__(self, status: int, path: str, detail: str = "") -> None:
        super().__init__(
            f"Ticketmaster {path} answered {status}{': ' + detail if detail else ''}"
        )
        self.status = status
        self.path = path


def api_key(explicit: str | None = None) -> str:
    """``TICKETMASTER_API_KEY``; a plain message when it is missing, before any request is made."""
    key = (explicit or os.environ.get("TICKETMASTER_API_KEY") or "").strip()
    if not key:
        raise RuntimeError(
            "TICKETMASTER_API_KEY is not set. Get a free key at developer.ticketmaster.com (My Apps, Consumer Key) "
            "and add it to .env."
        )
    return key


class DiscoveryClient:
    """One request at a time, at most one a second. A 401, 403 or 429 stops the run."""

    def __init__(
        self,
        key: str,
        *,
        client: httpx.Client | None = None,
        min_interval_s: float = MIN_INTERVAL_S,
    ) -> None:
        self._key = key
        self._client = client or httpx.Client(
            timeout=30.0, headers={"User-Agent": USER_AGENT}
        )
        self._min_interval_s = min_interval_s
        self._last = 0.0
        self.requests = 0
        self.truncated = False

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        wait = self._min_interval_s - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        self.requests += 1
        try:
            r = self._client.get(
                f"{BASE_URL}/{path}", params={**params, "apikey": self._key}
            )
        except httpx.HTTPError as exc:
            raise TicketmasterError(0, path, type(exc).__name__) from None
        if r.status_code != 200:
            raise TicketmasterError(r.status_code, path)
        try:
            return r.json()
        except ValueError:
            raise TicketmasterError(200, path, "the answer was not JSON") from None

    def pages(
        self, path: str, params: dict[str, Any], embedded: str
    ) -> Iterator[dict[str, Any]]:
        """Every item under ``_embedded.<embedded>``, page by page, up to the API's 1,000-result window."""
        page = 0
        self.truncated = False
        while True:
            if page * PAGE_SIZE >= MAX_RESULTS:
                # Ticketmaster serves at most 1,000 results per query; say so rather than pass it off as complete.
                self.truncated = True
                logger.warning(
                    "{} stopped at Ticketmaster's {:,}-result window", path, MAX_RESULTS
                )
                return
            body = self.get(path, {**params, "size": PAGE_SIZE, "page": page})
            yield from (body.get("_embedded") or {}).get(embedded) or []
            info = body.get("page") or {}
            if page + 1 >= int(info.get("totalPages") or 0):
                return
            page += 1

    def venues(self, keyword: str, state_code: str) -> Iterator[dict[str, Any]]:
        return self.pages(
            "venues.json",
            {"keyword": keyword, "stateCode": state_code, "countryCode": "US"},
            "venues",
        )

    def venue_events(self, ticketmaster_venue_id: str) -> Iterator[dict[str, Any]]:
        params = {
            "venueId": ticketmaster_venue_id,
            "sort": "date,asc",
            "includeTest": "no",
        }
        return self.pages("events.json", params, "events")
