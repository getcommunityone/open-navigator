"""
Server-side proxy for OpenStreetMap Nominatim geocoding.

Why this exists: the SPA used to call ``nominatim.openstreetmap.org`` directly
from the browser. That fails in two ways:

  1. CORS — Nominatim does not reliably send ``Access-Control-Allow-Origin``,
     and the custom ``User-Agent`` the frontend tried to set is a *forbidden
     header* the browser silently drops, so requests arrive unidentified.
  2. Policy — Nominatim's usage policy caps clients at ~1 req/s and requires a
     real identifying User-Agent / contact. Per-keystroke browser calls trip
     the rate limiter, which then returns header-less error pages → the CORS
     error the user sees.

Proxying through the API fixes both: it's same-origin (no CORS), sets a proper
identifying User-Agent server-side, throttles to <=1 req/s globally, and caches
recent queries so autocomplete bursts collapse to a single upstream call.

Responses are passed through unchanged so the existing frontend parsing
(``lat``, ``lon``, ``display_name``, ``address``, ``osm_type``, ``osm_id``)
keeps working.

NOTE: for production scale, self-host Nominatim or use a paid geocoder — a
single shared 1 req/s budget is a courtesy limit, not a throughput guarantee.

``POST /geocode/address`` (#5639) is separate: a street address typed in the search box on Maps (owner, 2026-12-29). Only
that box and ``POST /near-home/find`` (#6107) take one. It arrives in the request body, goes once to the U.S. Census Bureau's
geocoder and is not kept: it is never cached, logged, traced or put in an address of ours, and an error names only the kind of
failure.
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from typing import Annotated, Any, Optional

import httpx
from fastapi import APIRouter, HTTPException, Query, Response
from loguru import logger
from pydantic import BaseModel, Field, StringConstraints

# httpx writes each request's whole URL at INFO, and the Census URL holds the typed address.
logging.getLogger("httpx").setLevel(logging.WARNING)

router = APIRouter(prefix="/geocode", tags=["geocode"])

_CENSUS_ADDRESS_URL = "https://geocoding.geo.census.gov/geocoder/geographies/onelineaddress"

_NOMINATIM_BASE = "https://nominatim.openstreetmap.org"

# Nominatim's policy requires an identifying User-Agent with contact info.
# Override via env in deploys (e.g. "OpenNavigator/1.0 (ops@example.org)").
_USER_AGENT = os.getenv(
    "NOMINATIM_USER_AGENT",
    "OpenNavigator/1.0 (https://github.com/getcommunityone/open-navigator)",
)

# Global throttle: never issue upstream calls faster than this.
_MIN_INTERVAL_S = 1.05
_throttle_lock = asyncio.Lock()
_last_call_ts = 0.0

# Tiny in-memory TTL cache. Autocomplete fires several near-identical queries;
# caching collapses them and shields Nominatim. Keyed by the full request path.
_CACHE_TTL_S = 300.0
_CACHE_MAX = 512
_cache: dict[str, tuple[float, Any]] = {}


def _cache_get(key: str) -> Optional[Any]:
    hit = _cache.get(key)
    if not hit:
        return None
    ts, payload = hit
    if time.monotonic() - ts > _CACHE_TTL_S:
        _cache.pop(key, None)
        return None
    return payload


def _cache_put(key: str, payload: Any) -> None:
    if len(_cache) >= _CACHE_MAX:
        # Cheap eviction: drop the oldest entry.
        oldest = min(_cache.items(), key=lambda kv: kv[1][0])[0]
        _cache.pop(oldest, None)
    _cache[key] = (time.monotonic(), payload)


async def _throttled_get(path: str, params: dict[str, str]) -> Any:
    """GET ``{base}{path}`` through the global throttle, with caching + UA."""
    cache_key = f"{path}?{httpx.QueryParams(params)}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    global _last_call_ts
    async with _throttle_lock:
        # Another coroutine may have populated this key while we waited for the
        # lock. Re-checking here coalesces concurrent identical lookups into one
        # upstream request instead of sending the same query once per waiter.
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

        wait = _MIN_INTERVAL_S - (time.monotonic() - _last_call_ts)
        if wait > 0:
            await asyncio.sleep(wait)
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    f"{_NOMINATIM_BASE}{path}",
                    params=params,
                    headers={
                        "User-Agent": _USER_AGENT,
                        "Accept": "application/json",
                    },
                )
        except httpx.TimeoutException as exc:
            logger.warning("Nominatim timeout for {}", path)
            raise HTTPException(status_code=502, detail="Geocoder request timed out.") from exc
        except httpx.RequestError as exc:
            logger.warning("Nominatim request failed for {}: {}", path, exc)
            raise HTTPException(status_code=502, detail="Geocoder is unavailable.") from exc
        finally:
            # Failed upstream calls still consume the shared request budget.
            # Recording the attempt prevents a transient outage from causing a
            # tight retry loop that violates Nominatim's usage policy.
            _last_call_ts = time.monotonic()

        # Cache the validated response before releasing the lock so identical
        # requests waiting above can reuse it instead of calling upstream.
        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "1")
            # Only forward the integer form. This keeps the response predictable and
            # avoids reflecting an arbitrary upstream header value.
            if not retry_after.isdigit():
                retry_after = "1"
            raise HTTPException(
                status_code=429,
                detail="Geocoder rate-limited; retry shortly.",
                headers={"Retry-After": retry_after},
            )
        if resp.status_code >= 400:
            logger.warning("Nominatim {} for {}: {}", resp.status_code, path, resp.text[:200])
            raise HTTPException(status_code=502, detail=f"Geocoder error ({resp.status_code}).")
        try:
            payload = resp.json()
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="Geocoder returned non-JSON.") from exc

        _cache_put(cache_key, payload)
        return payload


@router.get("/search")
async def geocode_search(
    q: str = Query(..., min_length=3, description="Free-text address / place query."),
    limit: int = Query(6, ge=1, le=20),
    countrycodes: str = Query(
        "us",
        pattern=r"^[A-Za-z]{2}(?:,[A-Za-z]{2})*$",
        description="Comma-separated ISO alpha-2 country codes to restrict results to.",
    ),
):
    """
    Forward-geocode a free-text query. Returns Nominatim's JSON array verbatim
    (each item has ``lat``, ``lon``, ``display_name``, ``address``,
    ``osm_type``, ``osm_id`` …). Empty array means no match.
    """
    query = q.strip()
    if len(query) < 3:
        # FastAPI's min_length validates the raw string, so whitespace-only
        # input needs an explicit post-normalization check.
        raise HTTPException(status_code=422, detail="Query must contain at least 3 characters.")

    normalized_countrycodes = ",".join(code.strip().lower() for code in countrycodes.split(","))
    return await _throttled_get(
        "/search",
        {
            "q": query,
            "format": "json",
            "addressdetails": "1",
            "countrycodes": normalized_countrycodes,
            "limit": str(limit),
        },
    )


@router.get("/reverse")
async def geocode_reverse(
    lat: float = Query(..., ge=-90, le=90),
    lon: float = Query(..., ge=-180, le=180),
):
    """Reverse-geocode a lat/lng to its nearest address (Nominatim JSON object)."""
    return await _throttled_get(
        "/reverse",
        {
            "lat": str(lat),
            "lon": str(lon),
            "format": "json",
            "addressdetails": "1",
        },
    )


class AddressQuery(BaseModel):
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=200)] = Field(
        description="A one-line U.S. street address. Looked up once and not kept."
    )


class AddressMatch(BaseModel):
    found: bool
    label: str | None = Field(None, description="The address as the Census Bureau matched it.")
    latitude: float | None = None
    longitude: float | None = None
    state_code: str | None = None
    county_geoid: str | None = Field(None, description="The county's five-digit Census GEOID, for its outline.")
    zip: str | None = None


_STAYS_UPPER = {"N", "S", "E", "W", "NE", "NW", "SE", "SW", "US", "CR", "FM", "PO"}


def address_label(matched: str) -> str:
    """The Census writes "12 MAIN ST NW, TESTVILLE, AL, 99999"; a reader sees "12 Main St NW, Testville, AL 99999"."""
    parts = [p.strip() for p in matched.split(",") if p.strip()]
    if len(parts) < 3:
        return matched
    *front, state, zip_code = parts
    words = [
        " ".join(
            w
            if w in _STAYS_UPPER
            else re.sub(r"[A-Z]+", lambda m: m[0].capitalize(), w, count=1)
            if w[0].isalpha()
            else w.lower()
            for w in p.upper().split()
        )
        for p in front
    ]
    return f"{', '.join(words)}, {state.upper()} {zip_code}"


async def census_address(address: str, layers: str = "Counties") -> dict[str, Any] | None:
    """The Census Bureau's first match for an address, or None. One request, identified, with a timeout."""
    params = {
        "address": address,
        "benchmark": "Public_AR_Current",
        "vintage": "Current_Current",
        "layers": layers,
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": _USER_AGENT}) as client:
        resp = await client.get(_CENSUS_ADDRESS_URL, params=params)
        resp.raise_for_status()
        matches = ((resp.json() or {}).get("result") or {}).get("addressMatches") or []
    return matches[0] if matches else None


@router.post("/address", response_model=AddressMatch)
async def geocode_address(body: AddressQuery, response: Response) -> AddressMatch:
    """Where a street address is, for the pin on Maps. The address is looked up once and not kept."""
    response.headers["Cache-Control"] = "no-store"
    try:
        match = await census_address(body.address)
        if match is None:
            return AddressMatch(found=False)
        at, parts = match["coordinates"], match.get("addressComponents") or {}
        county = next((g for g in (match.get("geographies") or {}).get("Counties") or [] if g.get("GEOID")), {})
        return AddressMatch(
            found=True,
            label=address_label(str(match["matchedAddress"])),
            latitude=float(at["y"]),
            longitude=float(at["x"]),
            state_code=parts.get("state") or None,
            county_geoid=county.get("GEOID"),
            zip=parts.get("zip") or None,
        )
    except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as exc:
        # A web error's text holds the request's URL, and so the address: log and send only its type.
        logger.warning("address lookup: the Census geocoder failed ({})", type(exc).__name__)
        raise HTTPException(status_code=503, detail="The address lookup is unavailable right now.") from None
