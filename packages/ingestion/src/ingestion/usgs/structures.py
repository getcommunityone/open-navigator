"""Land fire, EMS and police stations from the USGS National Structures Dataset (#4220).

    python -m ingestion.usgs.structures                  # fire/EMS and police stations, the whole country
    python -m ingestion.usgs.structures --layer police --state AL
    python -m ingestion.usgs.structures --dry-run

Source: the U.S. Geological Survey's The National Map, National Structures Dataset
(https://carto.nationalmap.gov/arcgis/rest/services/structures/MapServer). Federal data, public domain. Layer 16 is
"Fire Stations/EMS Stations" and layer 18 "Police Stations". Each record carries its own load date, its name, street
address, city, state and ZIP; the source has no phone numbers.

About 70,000 stations in about 70 pages of 1,000, read one page at a time, ``--delay`` seconds apart (default 2), as
``open-navigator``. A dropped connection is tried once more after 30 seconds; a 403 or 429 stops that layer and keeps
the last read. Each feature lands whole as JSONB keyed by
(layer_id, the USGS permanent identifier), so a refresh updates a station in place. Every feature of one read gets the
same ``last_seen_at``; dbt shows a layer's latest read only, so a station USGS removed stays in bronze but leaves the map.
"""

from __future__ import annotations

import argparse
import time
from datetime import UTC, datetime

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn
from ingestion.shelters.open_data import StopFetching, parse_features

SERVICE = "https://carto.nationalmap.gov/arcgis/rest/services/structures/MapServer"
TABLE = "bronze.bronze_usgs_structure"
PAGE = 1000
RETRY_PAUSE = 30.0
#: Our name for each layer -> its number in the service.
LAYERS: dict[str, int] = {"fire_ems": 16, "police": 18}
#: Two-letter codes the service uses in STATE (states, DC and territories).
STATE_CODE_LEN = 2


def query_params(offset: int, state: str | None) -> dict:
    """One page, in a fixed order so paging never skips or repeats a station."""
    return {
        "where": f"STATE = '{state}'" if state else "1=1",
        "outFields": "*",
        "outSR": 4326,
        "f": "geojson",
        "orderByFields": "OBJECTID",
        "resultOffset": offset,
        "resultRecordCount": PAGE,
    }


def bronze_rows(layer_id: str, feats: list[dict], *, seen_at: datetime) -> list[tuple]:
    """One row per station, keyed by the permanent identifier; a feature without one is skipped and counted."""
    import json

    out: dict[str, tuple] = {}
    for f in feats:
        props = f.get("properties") or {}
        pid = props.get("permanent_identifier") or props.get("PERMANENT_IDENTIFIER")
        if not pid:
            continue
        geom = f.get("geometry")
        out[str(pid)] = (
            layer_id,
            str(pid),
            json.dumps(props, ensure_ascii=False),
            json.dumps(geom, ensure_ascii=False) if geom else None,
            seen_at,
            seen_at,
        )
    return list(out.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        layer_id       text        NOT NULL,
        feature_id     text        NOT NULL,
        properties     jsonb       NOT NULL,
        geometry       jsonb,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL,
        PRIMARY KEY (layer_id, feature_id)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (layer_id, feature_id, properties, geometry, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (layer_id, feature_id) DO UPDATE SET
        properties = EXCLUDED.properties, geometry = EXCLUDED.geometry, last_seen_at = EXCLUDED.last_seen_at
"""


def get_with_one_retry(client, url: str, params: dict, *, pause: float = RETRY_PAUSE):
    """One GET; a dropped connection or a timeout is tried once more after ``pause`` seconds, then given up.

    A 403 or 429 is an answer, not a dropped connection, so it is returned at once and stops the layer.
    """
    import httpx

    try:
        return client.get(url, params=params)
    except (httpx.TransportError, httpx.TimeoutException) as e:
        logger.info("{}; trying once more in {:.0f} s", type(e).__name__, pause)
        time.sleep(pause)
        return client.get(url, params=params)


def fetch_layer(client, number: int, *, state: str | None, delay: float) -> list[dict]:
    """Every station in one layer, page by page."""
    url = f"{SERVICE}/{number}/query"
    feats: list[dict] = []
    while True:
        resp = get_with_one_retry(client, url, query_params(len(feats), state))
        if resp.status_code in (403, 429):
            raise StopFetching(f"HTTP {resp.status_code} from {url}; stopping this layer")
        resp.raise_for_status()
        page, more = parse_features(resp.text)
        feats.extend(page)
        if not page or (not more and len(page) < PAGE):
            return feats
        time.sleep(delay)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--layer", action="append", choices=sorted(LAYERS), help="Only these layers (default: all).")
    parser.add_argument("--state", help="Only this two-letter state code (a test read).")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds between requests (default 2).")
    parser.add_argument("--dry-run", action="store_true", help="Fetch, write nothing.")
    parser.add_argument("--dsn", default="", help="Default: the local warehouse.")
    args = parser.parse_args(argv)

    state = (args.state or "").upper() or None
    if state and (len(state) != STATE_CODE_LEN or not state.isalpha()):
        logger.error("--state takes a two-letter code, such as AL")
        return 2
    layers = {k: v for k, v in LAYERS.items() if not args.layer or k in args.layer}

    import httpx

    conn = None
    if not args.dry_run:
        import psycopg2

        conn = psycopg2.connect(_dsn(args.dsn))
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)

    failed: list[str] = []
    total = 0
    seen_at = datetime.now(UTC)
    try:
        with httpx.Client(timeout=90.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            for i, (lid, number) in enumerate(layers.items()):
                if i:
                    time.sleep(args.delay)
                try:
                    feats = fetch_layer(client, number, state=state, delay=args.delay)
                except (StopFetching, httpx.HTTPError) as e:
                    logger.warning("{}: {}; kept the last read", lid, e)
                    failed.append(lid)
                    continue
                rows = bronze_rows(lid, feats, seen_at=seen_at)
                if not rows:
                    # An empty answer is a failed read, never "the stations are gone".
                    logger.warning("{}: no stations; kept the last read", lid)
                    failed.append(lid)
                    continue
                if len(rows) < len(feats):
                    logger.warning("{}: {:,} features had no permanent identifier", lid, len(feats) - len(rows))
                if conn is not None:
                    from psycopg2.extras import execute_values

                    with conn, conn.cursor() as cur:
                        execute_values(cur, UPSERT_SQL, rows, page_size=1000)
                total += len(rows)
                logger.info("{}: {:,} stations", lid, len(rows))
    finally:
        if conn is not None:
            conn.close()

    logger.success(
        "{:,} stations from {} of {} layers {}",
        total,
        len(layers) - len(failed),
        len(layers),
        "(dry run, nothing written)" if args.dry_run else f"into {TABLE}",
    )
    return 3 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
