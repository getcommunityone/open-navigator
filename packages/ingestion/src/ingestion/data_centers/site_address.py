"""Give each data center site with a point and no address the nearest street address, looked up once (#3482).

    python -m ingestion.data_centers.site_address                 # every site still without one
    python -m ingestion.data_centers.site_address --state AL      # one state
    python -m ingestion.data_centers.site_address --limit 20      # a sample
    python -m ingestion.data_centers.site_address --dry-run       # look up, write nothing

The US Data Center Registry gives a point and a city, never a street address. For each listed site with a point and
no address of its own, in order:

1. ``usa_structures_building``: the address the matched building carries in USA Structures (``PROP_ADDR``,
   ``PROP_CITY``), which we already hold (#2557), unless the building is residential. No request is made.
2. ``nominatim_reverse``: OpenStreetMap Nominatim's reverse lookup at the site's point, following its usage policy
   (https://operations.osmfoundation.org/policies/nominatim/): identified as open-navigator, one request at a time,
   at most one a second, with the contact address the owner approved for services that ask for one
   (``OPEN_NAVIGATOR_CONTACT_EMAIL``). A 403 or 429 stops the run. Only the street and the town are kept, never a
   house number: the nearest address to a site's point can be a neighbour's home (AGENTS.md, Privacy). The address is © OpenStreetMap contributors (ODbL),
   and the site shows that credit beside it.

Either way the address is approximate (a point near the site, not the operator's own address), and the site shows it
as "Near ...". Each site lands once in ``bronze.bronze_data_center_site_address``, also when no address was found
(``address`` null), so a re-run only looks up sites it hasn't tried. ``public.data_center_site`` reads it in dbt.

Writes only to the local / dev warehouse: ``--database-url``, else ``NEON_DATABASE_URL_DEV``. Never production.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from typing import Any

import httpx
from loguru import logger

from ingestion.data_centers.community_events import PoliteFetcher

NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
NOMINATIM_HOST = "nominatim.openstreetmap.org"
TABLE = "bronze.bronze_data_center_site_address"
SOURCES = ("usa_structures_building", "nominatim_reverse")

CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        data_center_site_id text PRIMARY KEY,
        address             text,
        address_source      text NOT NULL,
        latitude            double precision NOT NULL,
        longitude           double precision NOT NULL,
        fetched_at          timestamptz NOT NULL,
        raw                 jsonb
    );
"""

# Listed sites with a point and no address of their own, not tried yet; with the matched building's address if any.
SITES_SQL = f"""
    SELECT s.data_center_site_id, s.latitude, s.longitude, b.prop_addr, b.prop_city, b.occ_cls
    FROM public.data_center_site AS s
    LEFT JOIN public.data_center_site_structure AS m ON m.data_center_site_id = s.data_center_site_id
    LEFT JOIN bronze.bronze_usa_structure AS b ON b.structure_uuid = m.structure_uuid
    WHERE s.is_listed AND s.latitude IS NOT NULL AND s.longitude IS NOT NULL
      AND nullif(trim(s.address), '') IS NULL
      AND (%(state)s::text IS NULL OR s.state_code = %(state)s::text)
      AND NOT EXISTS (SELECT 1 FROM {TABLE} AS a WHERE a.data_center_site_id = s.data_center_site_id)
    ORDER BY s.data_center_site_id
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (data_center_site_id, address, address_source, latitude, longitude, fetched_at, raw)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (data_center_site_id) DO UPDATE SET
        address = EXCLUDED.address, address_source = EXCLUDED.address_source, latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude, fetched_at = EXCLUDED.fetched_at, raw = EXCLUDED.raw
"""


class LookupStopped(RuntimeError):
    """Nominatim answered 403 or 429: the run stops (AGENTS.md, Scraping)."""


def _word(w: str) -> str:
    # "84TH" -> "84th", "JERSEY" -> "Jersey"; str.title() would give "84Th".
    return w[:1].upper() + w[1:].lower() if w else w


def tidy(text: str | None) -> str | None:
    """A published all-caps street or city in ordinary capitals; None when blank."""
    t = " ".join((text or "").split())
    return " ".join(_word(w) for w in t.split(" ")) if t else None


def building_address(prop_addr: str | None, prop_city: str | None, occupancy: str | None = None) -> str | None:
    """'90 Jersey Avenue, New Brunswick' from the building's own fields; None without a street, or for a home."""
    if (occupancy or "").strip().lower().startswith("residential"):
        return None
    street = tidy(prop_addr)
    if not street:
        return None
    city = tidy(prop_city)
    return f"{street}, {city}" if city else street


def nominatim_address(body: dict[str, Any]) -> str | None:
    """'Main Street, Hoover' from a reverse answer; None without a road (a field or a lake isn't an address).

    No house number: the nearest address to a site's point can be a private home next door.
    """
    a = body.get("address") or {}
    street = a.get("road") or a.get("pedestrian") or a.get("industrial")
    if not street:
        return None
    place = a.get("city") or a.get("town") or a.get("village") or a.get("hamlet") or a.get("suburb") or a.get("county")
    return f"{street}, {place}" if place else street


def reverse_params(latitude: float, longitude: float, email: str | None) -> dict[str, str]:
    params = {
        "format": "jsonv2",
        "lat": f"{latitude:.6f}",
        "lon": f"{longitude:.6f}",
        "zoom": "18",
        "addressdetails": "1",
    }
    if email:
        params["email"] = email
    return params


def reverse(fetcher: PoliteFetcher, latitude: float, longitude: float, email: str | None, retries: int = 2) -> dict:
    """Nominatim's reverse answer for a point. 403/429 stop the run; a server or network error retries, then raises."""
    for attempt in range(retries + 1):
        try:
            resp = fetcher.get_api(NOMINATIM_URL, params=reverse_params(latitude, longitude, email))
            if resp.status_code in (403, 429):
                raise LookupStopped(f"Nominatim answered HTTP {resp.status_code}")
            if resp.status_code >= 500:
                raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            resp.raise_for_status()
            return resp.json()
        except (httpx.HTTPError, ValueError) as err:
            if attempt == retries:
                raise
            wait = 30 * (attempt + 1)
            logger.warning("Nominatim lookup failed ({}); retry in {} s", err, wait)
            fetcher.sleep(wait)
    return {}


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--state", help="Only this state (2-letter code).")
    parser.add_argument("--limit", type=int, default=0, help="Only the first N sites (0 = all).")
    parser.add_argument("--interval", type=float, default=1.1, help="Seconds between Nominatim requests (min 1).")
    parser.add_argument("--dry-run", action="store_true", help="Look up, write nothing.")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("NEON_DATABASE_URL_DEV"),
        help="Local / dev warehouse (default NEON_DATABASE_URL_DEV). Never production.",
    )
    args = parser.parse_args(argv)
    if not args.database_url:
        logger.error("Set NEON_DATABASE_URL_DEV or pass --database-url (the local / dev warehouse)")
        return 2
    interval = max(1.0, args.interval)  # Nominatim's policy: one request a second at most
    email = os.environ.get("OPEN_NAVIGATOR_CONTACT_EMAIL") or None
    state = args.state.strip().upper() if args.state else None

    import psycopg2

    fetcher = PoliteFetcher(min_interval=interval, host_intervals={NOMINATIM_HOST: interval})
    counts = {"usa_structures_building": 0, "nominatim_reverse": 0, "none": 0}
    with psycopg2.connect(args.database_url) as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            cur.execute(SITES_SQL, {"state": state})
            sites = cur.fetchall()
        if args.limit:
            sites = sites[: args.limit]
        logger.info("{:,} data center sites to give an address", len(sites))
        for i, (site_id, lat, lon, prop_addr, prop_city, occupancy) in enumerate(sites, 1):
            lat, lon = float(lat), float(lon)
            address = building_address(prop_addr, prop_city, occupancy)
            source, raw = "usa_structures_building", None
            if not address:
                source = "nominatim_reverse"
                try:
                    body = reverse(fetcher, lat, lon, email)
                except LookupStopped as stop:
                    logger.error("{}; stopping after {:,} sites", stop, i - 1)
                    break
                address = nominatim_address(body)
                # the OSM object and the road only: never the house number or the full display name (a neighbour's home)
                raw = json.dumps({"place_id": body.get("place_id"), "osm_type": body.get("osm_type"), "osm_id": body.get("osm_id"), "address": address})
            counts[source if address else "none"] += 1
            if not args.dry_run:
                with conn.cursor() as cur:
                    cur.execute(UPSERT_SQL, (site_id, address, source, lat, lon, datetime.now(UTC), raw))
                conn.commit()
            if i % 50 == 0 or i == len(sites):
                logger.info("[{}/{}] {}", i, len(sites), counts)
    logger.success("{}addresses: {}", "Dry run, " if args.dry_run else "", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
