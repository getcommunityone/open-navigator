"""Land the building outlines around each data center site, from FEMA/ORNL USA Structures (#2557).

    python -m ingestion.data_centers.structures                  # every site with coordinates
    python -m ingestion.data_centers.structures --limit 20       # a sample
    python -m ingestion.data_centers.structures --missing-only   # sites not fetched yet
    python -m ingestion.data_centers.structures --dry-run        # fetch, don't write

Source: USA Structures (https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24), the
outline of every U.S. building over 450 sq ft, from Oak Ridge National Laboratory and FEMA's Geospatial Response
Office, published by Esri's federal data team under CC BY 4.0.

Only the buildings near our own data center sites are fetched, never the whole layer: one query per site for the
buildings within ``--radius`` metres of its point, through the layer's public query API, spaced one second apart and
identified as open-navigator. Each building lands once in ``bronze.bronze_usa_structure`` (keyed by its UUID, with
its outline as PostGIS geometry), and each (site, building) pair in ``bronze.bronze_data_center_structure_candidate``.
dbt picks the site's building (``data_center_site_structure``); this loader keeps every candidate.

Writes only to the local / dev warehouse: ``--database-url``, else ``NEON_DATABASE_URL_DEV``. Never production.
"""

from __future__ import annotations

import argparse
import json
import os
from collections.abc import Iterable
from datetime import UTC, datetime

import httpx
from loguru import logger

from ingestion.data_centers.community_events import PoliteFetcher

LAYER_URL = "https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer/0"
ITEM_URL = "https://www.arcgis.com/home/item.html?id=0ec8512ad21e4bb987d7e848d14e7e24"
STRUCTURES = "bronze.bronze_usa_structure"
CANDIDATES = "bronze.bronze_data_center_structure_candidate"
OUT_FIELDS = (
    "UUID,BUILD_ID,OCC_CLS,PRIM_OCC,SEC_OCC,SQFEET,HEIGHT,PROP_ADDR,PROP_CITY,PROP_ST,PROP_ZIP,FIPS,"
    "SOURCE,IMAGE_DATE,VAL_METHOD,LONGITUDE,LATITUDE"
)

# The building table, shared by every point set (``ingestion.structures.near_points``, #2564).
CREATE_STRUCTURES_SQL = f"""
    CREATE EXTENSION IF NOT EXISTS postgis;
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {STRUCTURES} (
        structure_uuid text PRIMARY KEY,
        build_id       bigint,
        occ_cls        text,
        prim_occ       text,
        sec_occ        text,
        sqfeet         double precision,
        height         double precision,
        prop_addr      text,
        prop_city      text,
        prop_st        text,
        prop_zip       text,
        fips           text,
        source         text,
        image_date     date,
        val_method     text,
        longitude      double precision,
        latitude       double precision,
        raw            jsonb NOT NULL,
        geom           geometry(MultiPolygon, 4326) NOT NULL,
        first_seen_at  timestamptz NOT NULL DEFAULT now(),
        last_seen_at   timestamptz NOT NULL DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS ix_bronze_usa_structure_geom ON {STRUCTURES} USING gist (geom);
"""

CREATE_SQL = CREATE_STRUCTURES_SQL + f"""
    CREATE TABLE IF NOT EXISTS {CANDIDATES} (
        data_center_site_id text NOT NULL,
        structure_uuid      text NOT NULL,
        radius_m            integer NOT NULL,
        fetched_at          timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY (data_center_site_id, structure_uuid)
    );
"""

UPSERT_STRUCTURE_SQL = f"""
    INSERT INTO {STRUCTURES} (structure_uuid, build_id, occ_cls, prim_occ, sec_occ, sqfeet, height, prop_addr,
        prop_city, prop_st, prop_zip, fips, source, image_date, val_method, longitude, latitude, raw, geom)
    SELECT v.structure_uuid, v.build_id::bigint, v.occ_cls, v.prim_occ, v.sec_occ, v.sqfeet::float8, v.height::float8,
        v.prop_addr, v.prop_city, v.prop_st, v.prop_zip, v.fips, v.source, v.image_date::date, v.val_method,
        v.longitude::float8, v.latitude::float8, v.raw::jsonb,
        ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(v.geojson), 4326)), 3))
    FROM (VALUES %s) AS v(structure_uuid, build_id, occ_cls, prim_occ, sec_occ, sqfeet, height, prop_addr, prop_city,
        prop_st, prop_zip, fips, source, image_date, val_method, longitude, latitude, raw, geojson)
    ON CONFLICT (structure_uuid) DO UPDATE SET
        build_id = EXCLUDED.build_id, occ_cls = EXCLUDED.occ_cls, prim_occ = EXCLUDED.prim_occ,
        sec_occ = EXCLUDED.sec_occ, sqfeet = EXCLUDED.sqfeet, height = EXCLUDED.height,
        prop_addr = EXCLUDED.prop_addr, prop_city = EXCLUDED.prop_city, prop_st = EXCLUDED.prop_st,
        prop_zip = EXCLUDED.prop_zip, fips = EXCLUDED.fips, source = EXCLUDED.source,
        image_date = EXCLUDED.image_date, val_method = EXCLUDED.val_method, longitude = EXCLUDED.longitude,
        latitude = EXCLUDED.latitude, raw = EXCLUDED.raw, geom = EXCLUDED.geom, last_seen_at = now()
"""

UPSERT_CANDIDATE_SQL = f"""
    INSERT INTO {CANDIDATES} (data_center_site_id, structure_uuid, radius_m)
    VALUES %s
    ON CONFLICT (data_center_site_id, structure_uuid) DO UPDATE SET radius_m = EXCLUDED.radius_m, fetched_at = now()
"""

SITES_SQL = """
    SELECT s.data_center_site_id, s.latitude, s.longitude
    FROM public.data_center_site AS s
    WHERE s.latitude IS NOT NULL AND s.longitude IS NOT NULL{missing}
    ORDER BY s.data_center_site_id
"""
MISSING_ONLY = f"""
      AND NOT EXISTS (SELECT 1 FROM {CANDIDATES} AS c WHERE c.data_center_site_id = s.data_center_site_id)"""


def _date(ms: object) -> str | None:
    """Esri dates are epoch milliseconds."""
    if not isinstance(ms, (int, float)):
        return None
    return datetime.fromtimestamp(ms / 1000, tz=UTC).date().isoformat()


def _text(v: object) -> str | None:
    s = str(v).strip() if v is not None else ""
    return s or None


def structure_rows(features: Iterable[dict]) -> list[tuple]:
    """One bronze row per GeoJSON feature with a UUID and a polygon; the rest are skipped."""
    out: list[tuple] = []
    for f in features:
        p = f.get("properties") or {}
        g = f.get("geometry")
        uuid = _text(p.get("UUID"))
        if not uuid or not g or g.get("type") not in ("Polygon", "MultiPolygon"):
            continue
        out.append(
            (
                uuid,
                p.get("BUILD_ID"),
                _text(p.get("OCC_CLS")),
                _text(p.get("PRIM_OCC")),
                _text(p.get("SEC_OCC")),
                p.get("SQFEET"),
                p.get("HEIGHT"),
                _text(p.get("PROP_ADDR")),
                _text(p.get("PROP_CITY")),
                _text(p.get("PROP_ST")),
                _text(p.get("PROP_ZIP")),
                _text(p.get("FIPS")),
                _text(p.get("SOURCE")),
                _date(p.get("IMAGE_DATE")),
                _text(p.get("VAL_METHOD")),
                p.get("LONGITUDE"),
                p.get("LATITUDE"),
                json.dumps(p),
                json.dumps(g),
            )
        )
    return out


def query_params(latitude: float, longitude: float, radius_m: int) -> dict[str, str]:
    """The buildings within ``radius_m`` of a point, as GeoJSON in WGS 84."""
    return {
        "geometry": f"{longitude},{latitude}",
        "geometryType": "esriGeometryPoint",
        "inSR": "4326",
        "spatialRel": "esriSpatialRelIntersects",
        "distance": str(radius_m),
        "units": "esriSRUnit_Meter",
        "outFields": OUT_FIELDS,
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "geojson",
    }


def fetch_near(
    fetcher: PoliteFetcher,
    latitude: float,
    longitude: float,
    radius_m: int,
    retries: int = 3,
) -> list[dict]:
    """The GeoJSON features near a point. Backs off on 429/5xx and network errors; raises after ``retries``."""
    for attempt in range(retries + 1):
        try:
            resp = fetcher.get_api(
                f"{LAYER_URL}/query", params=query_params(latitude, longitude, radius_m)
            )
            if resp.status_code == 429 or resp.status_code >= 500:
                raise httpx.HTTPStatusError(
                    f"HTTP {resp.status_code}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            body = resp.json()
            if "error" in body:
                raise RuntimeError(f"ArcGIS error: {body['error']}")
            return body.get("features") or []
        except (httpx.HTTPError, ValueError) as err:
            if attempt == retries:
                raise
            wait = 30 * (attempt + 1)
            logger.warning("USA Structures query failed ({}); retry in {} s", err, wait)
            fetcher.sleep(wait)
    return []


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--radius",
        type=int,
        default=150,
        help="Metres around each site's point (default 150).",
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="Only the first N sites (0 = all)."
    )
    parser.add_argument(
        "--missing-only", action="store_true", help="Skip sites already fetched."
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Seconds between requests (default 1).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Fetch, write nothing.")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("NEON_DATABASE_URL_DEV"),
        help="Local / dev warehouse (default NEON_DATABASE_URL_DEV). Never production.",
    )
    args = parser.parse_args(argv)
    if not args.database_url:
        logger.error(
            "Set NEON_DATABASE_URL_DEV or pass --database-url (the local / dev warehouse)"
        )
        return 2

    import psycopg2
    from psycopg2.extras import execute_values

    fetcher = PoliteFetcher(min_interval=args.interval)
    with psycopg2.connect(args.database_url) as conn:
        with conn.cursor() as cur:
            if not args.dry_run:
                cur.execute(CREATE_SQL)
                conn.commit()
            missing = MISSING_ONLY if args.missing_only and not args.dry_run else ""
            cur.execute(SITES_SQL.format(missing=missing))
            sites = cur.fetchall()
        if args.limit:
            sites = sites[: args.limit]
        logger.info(
            "{:,} data center sites to look up (radius {} m)", len(sites), args.radius
        )
        found = 0
        for i, (site_id, lat, lon) in enumerate(sites, 1):
            rows = structure_rows(
                fetch_near(fetcher, float(lat), float(lon), args.radius)
            )
            found += len(rows)
            if not args.dry_run and rows:
                with conn.cursor() as cur:
                    execute_values(cur, UPSERT_STRUCTURE_SQL, rows, page_size=100)
                    execute_values(
                        cur,
                        UPSERT_CANDIDATE_SQL,
                        [(site_id, r[0], args.radius) for r in rows],
                    )
                conn.commit()
            if i % 50 == 0 or i == len(sites):
                logger.info(
                    "[{}/{}] sites, {:,} buildings so far", i, len(sites), found
                )
    logger.success(
        "{} {:,} buildings around {:,} sites{}",
        "Fetched" if args.dry_run else "Stored",
        found,
        len(sites),
        " (dry run)" if args.dry_run else "",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
