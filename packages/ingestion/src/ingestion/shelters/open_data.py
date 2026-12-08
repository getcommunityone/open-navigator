"""Land government open-data shelter layers (ArcGIS) in bronze (#2310).

    python -m ingestion.shelters.open_data                       # every layer in the seed
    python -m ingestion.shelters.open_data --layer baltimore-city-homeless-shelters
    python -m ingestion.shelters.open_data --dry-run

The layers are listed, one per row, in ``dbt_project/seeds/shelter_open_data_layer.csv``: a
city, county or state agency's own published ArcGIS layer of shelters, with its publisher,
terms and whether its locations must be withheld. Each layer is read with
``<layer_url>/query?where=1=1&outFields=*&outSR=4326&f=geojson``, paged with
``resultOffset``, ``--delay`` seconds apart, identified as ``open-navigator``. A 403 or 429
stops that layer. Each feature lands as raw JSONB (properties and geometry) keyed by
(layer_id, feature_id). dbt does all typing (``stg_shelter_open_data__feature``).

These are government records published for the public. A layer marked
``withhold_location=true`` (a domestic violence shelter layer) is still kept whole in
bronze, as the owner decided for bronze; the served mart drops its address and coordinates.
"""

from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

SEED = Path("dbt_project/seeds/shelter_open_data_layer.csv")
TABLE = "bronze.bronze_shelter_open_data_feature"
PAGE = 1000


class StopFetching(RuntimeError):
    """The server said stop (403/429) or answered with something that isn't GeoJSON."""


def read_layers(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return [
            r
            for r in csv.DictReader(f)
            if r.get("format") == "arcgis" and r.get("layer_url")
        ]


def query_url(layer_url: str) -> str:
    return layer_url.rstrip("/") + "/query"


def query_params(offset: int) -> dict:
    return {
        "where": "1=1",
        "outFields": "*",
        "outSR": 4326,
        "f": "geojson",
        "resultOffset": offset,
        "resultRecordCount": PAGE,
    }


def parse_features(text: str) -> tuple[list[dict], bool]:
    """The features on one page and whether the server says more remain."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise StopFetching(f"answered with something other than JSON: {e}") from e
    if not isinstance(doc, dict):
        raise StopFetching("answer is not a GeoJSON object")
    if "error" in doc:
        raise StopFetching(f"ArcGIS error: {doc['error']}")
    feats = doc.get("features")
    if not isinstance(feats, list):
        raise StopFetching("answer has no 'features' list")
    more = bool(
        doc.get("exceededTransferLimit")
        or (doc.get("properties") or {}).get("exceededTransferLimit")
    )
    return [f for f in feats if isinstance(f, dict)], more


def feature_id(feat: dict, index: int) -> str:
    """The layer's own id for a feature: GeoJSON id, else OBJECTID/FID, else its position."""
    if feat.get("id") is not None:
        return str(feat["id"])
    props = feat.get("properties") or {}
    for k in ("OBJECTID", "objectid", "ObjectId", "FID", "fid"):
        if props.get(k) is not None:
            return str(props[k])
    return f"pos-{index}"


def bronze_rows(
    layer_id: str, feats: list[dict], *, start: int, seen_at: datetime
) -> list[tuple]:
    out: dict[str, tuple] = {}
    for i, f in enumerate(feats, start=start):
        fid = feature_id(f, i)
        out[fid] = (
            layer_id,
            fid,
            json.dumps(f.get("properties") or {}, ensure_ascii=False),
            json.dumps(f.get("geometry"), ensure_ascii=False)
            if f.get("geometry")
            else None,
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


def fetch_layer(client, layer: dict, *, delay: float) -> list[dict]:
    """Every feature of one layer, page by page."""
    from scrapers.net.direct import get_with_direct_fallback

    url = query_url(layer["layer_url"])
    feats: list[dict] = []
    offset = 0
    while True:
        resp = get_with_direct_fallback(client, url, params=query_params(offset))
        if resp.status_code in (403, 429):
            raise StopFetching(
                f"HTTP {resp.status_code} from {url}; stopping this layer"
            )
        resp.raise_for_status()
        page, more = parse_features(resp.text)
        feats.extend(page)
        if not more or not page:
            return feats
        offset += len(page)
        time.sleep(delay)


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--seed", type=Path, default=SEED, help=f"Layer list (default {SEED})."
    )
    parser.add_argument(
        "--layer", action="append", help="Only these layer_ids (repeatable)."
    )
    parser.add_argument(
        "--delay", type=float, default=2.0, help="Seconds between requests (default 2)."
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Fetch and parse, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    args = parser.parse_args(argv)

    layers = read_layers(args.seed)
    if args.layer:
        wanted = set(args.layer)
        layers = [ly for ly in layers if ly["layer_id"] in wanted]
        missing = wanted - {ly["layer_id"] for ly in layers}
        if missing:
            logger.error("not in the seed: {}", ", ".join(sorted(missing)))
            return 2
    seen_at = datetime.now(UTC)

    import httpx

    conn = cur = None
    if not args.dry_run:
        import psycopg2
        from psycopg2.extras import execute_values

        conn = psycopg2.connect(_dsn(args.dsn))
        cur = conn.cursor()
        cur.execute(CREATE_SQL)
        conn.commit()

    failed: list[str] = []
    total = 0
    try:
        with httpx.Client(
            timeout=60.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            for layer in layers:
                lid = layer["layer_id"]
                try:
                    feats = fetch_layer(client, layer, delay=args.delay)
                except (StopFetching, httpx.HTTPError) as e:
                    logger.warning("{}: {}; skipped", lid, e)
                    failed.append(lid)
                    time.sleep(args.delay)
                    continue
                rows = bronze_rows(lid, feats, start=0, seen_at=seen_at)
                if cur is not None and rows:
                    execute_values(cur, UPSERT_SQL, rows)
                    conn.commit()
                total += len(rows)
                expected = layer.get("feature_count") or "?"
                logger.info(
                    "{}: {:,} features (seed says {})", lid, len(rows), expected
                )
                time.sleep(args.delay)
    finally:
        if conn is not None:
            conn.close()

    logger.success(
        "{:,} features from {} of {} layers {}",
        total,
        len(layers) - len(failed),
        len(layers),
        "(dry run, nothing written)" if args.dry_run else f"into {TABLE}",
    )
    if failed:
        logger.warning("layers that failed: {}", ", ".join(failed))
    return 0 if not failed else 3


if __name__ == "__main__":
    raise SystemExit(main())
