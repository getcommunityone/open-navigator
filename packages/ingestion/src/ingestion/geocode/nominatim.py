"""OpenStreetMap Nominatim geocoder for the few addresses the Census batch geocoder can't match (#2709).

Follows the Nominatim usage policy (https://operations.osmfoundation.org/policies/nominatim/): strictly sequential,
at most one request per second, an honest ``open-navigator`` User-Agent, and a 403/429 stops the pass
(:class:`NominatimBlocked`) rather than being retried. Callers cache every answer, including a no-match, so nothing
is asked twice. Results are ODbL: credit "Geocoding (c) OpenStreetMap contributors" wherever they show.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx
from core_lib.http import honest_user_agent
from loguru import logger

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
MIN_INTERVAL_S = 1.1  # policy: at most 1 request per second
ATTRIBUTION = "Geocoding © OpenStreetMap contributors"
COPYRIGHT_URL = "https://www.openstreetmap.org/copyright"


class NominatimBlocked(RuntimeError):
    """Nominatim answered 403 or 429: stop the pass."""


@dataclass(frozen=True)
class NominatimResult:
    latitude: float
    longitude: float
    display_name: str
    state: str | None = (
        None  # the state name Nominatim reports, for the caller to compare with its own
    )


class NominatimGeocoder:
    """Sequential client. ``transport`` is for tests (an ``httpx.MockTransport``); ``sleep`` too."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep=time.sleep,
        clock=time.monotonic,
    ):
        self._client = httpx.Client(
            transport=transport,
            timeout=30,
            headers={"User-Agent": honest_user_agent()},
        )
        self._sleep = sleep
        self._clock = clock
        self._last: float | None = None

    def close(self) -> None:
        self._client.close()

    def _wait(self) -> None:
        if self._last is not None:
            gap = MIN_INTERVAL_S - (self._clock() - self._last)
            if gap > 0:
                self._sleep(gap)
        self._last = self._clock()

    def geocode(self, address: str) -> NominatimResult | None:
        """The best match for ``address`` in the US, or None when Nominatim finds nothing.

        Raises :class:`NominatimBlocked` on 403/429 and ``httpx.HTTPError`` on transport failures (the caller
        leaves those unrecorded so the next run retries).
        """
        self._wait()
        params = {
            "q": address,
            "format": "jsonv2",
            "countrycodes": "us",
            "limit": "1",
            "addressdetails": "1",
        }
        resp = self._client.get(NOMINATIM_URL, params=params)
        if resp.status_code in (403, 429):
            logger.error("Nominatim answered {}; stopping", resp.status_code)
            raise NominatimBlocked(f"HTTP {resp.status_code}")
        resp.raise_for_status()
        rows = resp.json()
        if not rows:
            return None
        top = rows[0]
        try:
            lat, lon = float(top["lat"]), float(top["lon"])
        except (KeyError, TypeError, ValueError):
            return None
        return NominatimResult(
            lat,
            lon,
            top.get("display_name") or "",
            (top.get("address") or {}).get("state"),
        )


def geocode_address(
    address: str, geocoder: NominatimGeocoder | None = None
) -> NominatimResult | None:
    """One-shot helper; pass a shared ``geocoder`` for a batch so the 1 request/second pacing holds."""
    own = geocoder or NominatimGeocoder()
    try:
        return own.geocode(address)
    finally:
        if geocoder is None:
            own.close()
