"""Land the boundaries a government publishes for the areas its law names (#3102).

    python -m ingestion.law_areas.boundaries             # every layer in the seed
    python -m ingestion.law_areas.boundaries --layer tuscaloosa-city-limits
    python -m ingestion.law_areas.boundaries --dry-run

The layers are listed in ``dbt_project/seeds/law_area_boundary_layer.csv``: a government's own
published ArcGIS layer (zoning overlays, historic districts, city limits) and the filter that picks
one kind of area from it. Official zoning maps are public law (AGENTS.md "Public laws"). Requests go
one at a time, ``--delay`` seconds apart, identified as ``open-navigator``; a 403 or 429 stops that
layer. Each feature lands whole as JSONB keyed by (layer_id, feature_id). Every feature of one read
gets the same ``last_seen_at``, and dbt draws only a layer's latest read, so a boundary the
government removed stays in bronze but is no longer shown. What each area allows is not here: it is
read from the code, in ``place_law_area_rule.csv``.
"""

from __future__ import annotations

import argparse
import csv
import time
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn
from ingestion.shelters.open_data import (
    StopFetching,
    bronze_rows,
    parse_features,
    query_params,
    query_url,
)

SEED = Path("dbt_project/seeds/law_area_boundary_layer.csv")
TABLE = "bronze.bronze_law_area_boundary"


def read_layers(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r.get("layer_url")]


def layer_params(layer: dict, offset: int) -> dict:
    """The query for one page: the layer's own filter, every field, WGS84 GeoJSON."""
    return {**query_params(offset), "where": layer.get("where_clause") or "1=1"}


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


def fetch_layer(client, layer: dict, *, delay: float) -> list[dict]:
    """Every matching feature of one layer, page by page."""
    url = query_url(layer["layer_url"])
    feats: list[dict] = []
    while True:
        resp = client.get(url, params=layer_params(layer, len(feats)))
        if resp.status_code in (403, 429):
            raise StopFetching(
                f"HTTP {resp.status_code} from {url}; stopping this layer"
            )
        resp.raise_for_status()
        page, more = parse_features(resp.text)
        feats.extend(page)
        if not more or not page:
            return feats
        time.sleep(delay)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seed", type=Path, default=SEED, help=f"Default {SEED}.")
    parser.add_argument("--layer", action="append", help="Only these layer_ids.")
    parser.add_argument("--delay", type=float, default=2.0, help="Seconds apart.")
    parser.add_argument("--dry-run", action="store_true", help="Fetch, write nothing.")
    parser.add_argument("--dsn", default="", help="Default: the local warehouse.")
    args = parser.parse_args(argv)

    layers = read_layers(args.seed)
    if args.layer:
        missing = set(args.layer) - {ly["layer_id"] for ly in layers}
        if missing:
            logger.error("not in the seed: {}", ", ".join(sorted(missing)))
            return 2
        layers = [ly for ly in layers if ly["layer_id"] in set(args.layer)]

    import httpx

    conn = None
    if not args.dry_run:
        import psycopg2
        from psycopg2.extras import execute_values

        conn = psycopg2.connect(_dsn(args.dsn))
        with conn, conn.cursor() as cur:
            cur.execute(CREATE_SQL)

    failed: list[str] = []
    total = 0
    seen_at = datetime.now(UTC)
    try:
        with httpx.Client(
            timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            for i, layer in enumerate(layers):
                if i:
                    time.sleep(args.delay)
                lid = layer["layer_id"]
                try:
                    feats = fetch_layer(client, layer, delay=args.delay)
                except (StopFetching, httpx.HTTPError) as e:
                    logger.warning("{}: {}; kept the last read", lid, e)
                    failed.append(lid)
                    continue
                rows = bronze_rows(lid, feats, start=0, seen_at=seen_at)
                if not rows:
                    # An empty answer is a failed read, never "the areas are gone".
                    logger.warning("{}: no features; kept the last read", lid)
                    failed.append(lid)
                    continue
                if conn is not None:
                    with conn, conn.cursor() as cur:
                        execute_values(cur, UPSERT_SQL, rows)
                total += len(rows)
                logger.info("{}: {:,} areas", lid, len(rows))
    finally:
        if conn is not None:
            conn.close()

    logger.success(
        "{:,} areas from {} of {} layers {}",
        total,
        len(layers) - len(failed),
        len(layers),
        "(dry run, nothing written)" if args.dry_run else f"into {TABLE}",
    )
    return 3 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
