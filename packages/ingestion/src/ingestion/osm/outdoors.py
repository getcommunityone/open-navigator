"""Land U.S. parks, playgrounds, bike routes, parking, bus stops and sports fields in bronze, from bulk map files (#5847).

    python -m ingestion.osm.outdoors                       # cut the U.S. extracts into data/cache/osm, count them, load nothing
    python -m ingestion.osm.outdoors --write               # also load them into bronze
    python -m ingestion.osm.outdoors --layer parking       # one layer only

Sources, both made from OpenStreetMap and published for bulk use:

* Overture Maps (https://docs.overturemaps.org/), the newest monthly release: ``land_use`` for parks, playgrounds and sports
  fields, ``infrastructure`` for parking, bike racks, bus stops and car chargers. Its ``source_tags`` keep the number of
  spaces where a mapper recorded one.
* Layercake (https://openstreetmap.us/our-work/layercake/) for bike paths and lanes.

DuckDB reads only the columns and parts of each file that cover the United States. Each layer is written to its own parquet
file, named for the release, before anything is loaded; a run that stops picks up at the first layer it has no file for.
ODbL: credit "© OpenStreetMap contributors, Overture Maps Foundation" wherever a place shows.

A number of spaces is only ever the one the map records (dbt reads it from ``tags``). Nothing here estimates one. The boxes take
in parts of Canada and Mexico; dbt keeps the places inside a U.S. county. Places, not people: nothing personal is stored.
"""

from __future__ import annotations

import argparse
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from ingestion.osm.entertainment_locations import _dsn
from ingestion.osm.layercake import CACHE_DIR, US_BOX, connect

TABLE = "bronze.bronze_overture_outdoor_place"
CREDIT = "© OpenStreetMap contributors, Overture Maps Foundation"
BUCKET = "https://overturemaps-us-west-2.s3.amazonaws.com"
S3 = "s3://overturemaps-us-west-2/release"
HIGHWAYS_URL = "https://data.openstreetmap.us/layercake/highways.parquet"
HEADERS = {"User-Agent": "open-navigator"}
TRIES = 4
RETRY_SECONDS = 20
MIN_SHARE_OF_LAST_LOAD = 0.8
LAST_LOAD_SQL = f"SELECT count(*) FROM {TABLE} WHERE layer = %s AND last_seen_at = (SELECT max(last_seen_at) FROM {TABLE} WHERE layer = %s)"
_RELEASE_RE = re.compile(r"<Prefix>release/(\d{4}-\d{2}-\d{2}\.\d+)/</Prefix>")

#: The tags kept from an Overture record. The rest (lighting, surface, who mapped it) is not used.
KEPT_TAGS = (
    "access", "capacity", "capacity:disabled", "capacity:charging", "covered", "fee", "maxstay", "operator", "parking",
    "park_ride", "website", "bicycle_parking", "sport",
)  # fmt: skip

_LAND_KINDS = {
    "park": "park", "village_green": "park", "state_park": "park", "national_park": "park", "playground": "playground",
    "dog_park": "dog_park", "nature_reserve": "nature_reserve",
}  # fmt: skip
_INFRA_KINDS = {
    "parking": "parking", "bicycle_parking": "bike_parking", "bus_stop": "bus_stop", "charging_station": "ev_charging",
}  # fmt: skip

# The files hold longitude first. DuckDB 2 won't measure a length or an area until it is told which comes first.
AXES_SQL = "SET geometry_always_xy = true"

# Overture's record_id is OpenStreetMap's own: n, w or r, the number, then @version.
_OVERTURE_SQL = """
    SELECT 'overture' AS source, id AS source_id, {kind} AS kind, names.primary AS name,
           split_part(sources[1].record_id, '@', 1) AS osm_ref,
           ST_Y(ST_Centroid(geometry)) AS latitude, ST_X(ST_Centroid(geometry)) AS longitude,
           CASE WHEN ST_Dimension(geometry) = 2 THEN ST_Area_Spheroid(geometry) END AS area_sq_m,
           NULL::DOUBLE AS length_m, NULL::VARCHAR AS line_wkt,
           to_json(map_from_entries(list_filter(map_entries(coalesce(source_tags, MAP {{}}::MAP(VARCHAR, VARCHAR))),
                                                lambda e: list_contains({tags}, e.key))))::VARCHAR AS tags
    FROM read_parquet('{url}')
    WHERE {box} AND class IN ({classes})
"""

# Layercake has no cycleway:both, so a road tagged only with it is missed.
# A path is for bikes when it is mapped as one, or a shared path is signed for them. A lane or a track is on or beside a road.
_BIKE_SQL = """
    SELECT 'layercake' AS source, type || '/' || id AS source_id,
           CASE WHEN highway = 'cycleway' OR highway IN ('path', 'footway') THEN 'bike_path' ELSE 'bike_lane' END AS kind,
           name, left(type, 1) || id AS osm_ref,
           ST_Y(ST_Centroid(geometry)) AS latitude, ST_X(ST_Centroid(geometry)) AS longitude, NULL::DOUBLE AS area_sq_m,
           ST_Length_Spheroid(geometry) AS length_m,
           ST_AsText(ST_SimplifyPreserveTopology(geometry, 0.00003)) AS line_wkt,
           to_json({{'highway': highway, 'access': access, 'bicycle': bicycle, 'surface': surface, 'cycleway': cycleway,
                     'cycleway:left': "cycleway:left", 'cycleway:right': "cycleway:right"}})::VARCHAR AS tags
    FROM read_parquet('{url}')
    WHERE {box} AND type = 'way' AND (
        highway = 'cycleway'
        OR (highway IN ('path', 'footway') AND bicycle = 'designated')
        OR (highway NOT IN ('cycleway', 'path', 'footway', 'construction', 'proposed') AND (
            cycleway IN ('lane', 'track') OR "cycleway:left" IN ('lane', 'track') OR "cycleway:right" IN ('lane', 'track'))))
"""


@dataclass(frozen=True)
class Layer:
    name: str
    theme: str | None = None
    kinds: tuple[tuple[str, str], ...] = ()

    def sql(
        self,
        release: str,
        *,
        url: str | None = None,
        box: tuple[float, float, float, float] = US_BOX,
    ) -> str:
        w, s, e, n = box
        where = f"bbox.xmin BETWEEN {w} AND {e} AND bbox.ymin BETWEEN {s} AND {n}"
        if self.theme is None:
            return _BIKE_SQL.format(url=url or HIGHWAYS_URL, box=where)
        kind = (
            "CASE class "
            + " ".join(f"WHEN '{c}' THEN '{k}'" for c, k in self.kinds)
            + " END"
        )
        return _OVERTURE_SQL.format(
            url=url or f"{S3}/{release}/{self.theme}/*", box=where, kind=kind, tags=list(KEPT_TAGS),
            classes=", ".join(f"'{c}'" for c, _ in self.kinds),
        )  # fmt: skip


LAYERS = (
    Layer("parks", "theme=base/type=land_use", tuple(_LAND_KINDS.items())),
    Layer("parking", "theme=base/type=infrastructure", tuple(_INFRA_KINDS.items())),
    Layer("bikes"),
    Layer("fields", "theme=base/type=land_use", (("pitch", "sports_field"),)),
)


def newest_release(listing: str) -> str:
    """The newest release named in the bucket's listing."""
    found = _RELEASE_RE.findall(listing)
    if not found:
        raise ValueError(
            "no release in Overture's listing; its layout may have changed"
        )
    return max(found)


def fetch_release() -> str:
    params = {"list-type": "2", "prefix": "release/", "delimiter": "/"}
    r = httpx.get(f"{BUCKET}/", params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return newest_release(r.text)


def rows_in(con: Any, path: Path) -> int:
    return int(
        con.execute(f"SELECT count(*) FROM read_parquet('{path}')").fetchone()[0]
    )


def check_size(conn: Any, layer: str, count: int, *, allow_drop: bool = False) -> None:
    """Refuse an extract much smaller than the layer's last load: staging shows only the newest load, so a release that is
    still being uploaded would take most places off the map."""
    with conn.cursor() as pg:
        pg.execute(CREATE_SQL)
        pg.execute(LAST_LOAD_SQL, (layer, layer))
        last = int(pg.fetchone()[0])
    conn.commit()
    if count < last * MIN_SHARE_OF_LAST_LOAD and not allow_drop:
        raise ValueError(
            f"{layer}: {count:,} places, against {last:,} in the last load; check the release, or pass --allow-drop"
        )


def extract(con: Any, layer: Layer, release: str, out_dir: Path, **where: Any) -> Path:
    """Write one layer's extract, unless this release's is already there. A half-written file never takes the name."""
    path = out_dir / f"outdoor-{layer.name}-{release}.parquet"
    if path.exists():
        logger.info("{} is already here", path)
        return path
    out_dir.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    for attempt in range(1, TRIES + 1):
        try:
            con.execute(
                f"COPY ({layer.sql(release, **where)}) TO '{part}' (FORMAT parquet, COMPRESSION zstd)"
            )
            break
        except Exception as e:
            if attempt == TRIES or re.search(r"HTTP (403|429)|Forbidden", str(e)):
                raise
            logger.warning(
                "{}: try {} failed ({}); waiting", layer.name, attempt, type(e).__name__
            )
            time.sleep(RETRY_SECONDS * attempt)
    # Named only once it is known to hold something: a later run trusts any file with this name.
    if not rows_in(con, part):
        part.unlink(missing_ok=True)
        raise ValueError(
            f"no places in the {layer.name} layer; the file may have changed"
        )
    part.replace(path)
    return path


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        source         text             NOT NULL,
        source_id      text             NOT NULL,
        kind           text             NOT NULL,
        layer          text             NOT NULL,
        name           text,
        osm_ref        text,
        latitude       double precision NOT NULL,
        longitude      double precision NOT NULL,
        area_sq_m      double precision,
        length_m       double precision,
        line_wkt       text,
        tags           jsonb            NOT NULL,
        release        text             NOT NULL,
        first_seen_at  timestamptz      NOT NULL,
        last_seen_at   timestamptz      NOT NULL,
        PRIMARY KEY (source, source_id, kind)
    );
"""
_COLS = (
    "source, source_id, kind, layer, name, osm_ref, latitude, longitude, area_sq_m, length_m, line_wkt, tags, release, "
    "first_seen_at, last_seen_at"
)
UPSERT_SQL = f"""
    INSERT INTO {TABLE} ({_COLS})
    VALUES %s
    ON CONFLICT (source, source_id, kind) DO UPDATE SET
        layer = EXCLUDED.layer, name = EXCLUDED.name, osm_ref = EXCLUDED.osm_ref, latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude, area_sq_m = EXCLUDED.area_sq_m, length_m = EXCLUDED.length_m,
        line_wkt = EXCLUDED.line_wkt, tags = EXCLUDED.tags, release = EXCLUDED.release, last_seen_at = EXCLUDED.last_seen_at
"""


def bronze_rows(
    rows: list[tuple], *, layer: str, release: str, seen_at: datetime
) -> list[tuple]:
    """Extract rows in ``UPSERT_SQL``'s order. One with no point is left out; an empty name is no name."""
    out = []
    for (
        source,
        source_id,
        kind,
        name,
        osm_ref,
        lat,
        lon,
        area,
        length,
        line,
        tags,
    ) in rows:
        if lat is None or lon is None:
            continue
        name = (name or "").strip() or None
        out.append((source, source_id, kind, layer, name, osm_ref or None, lat, lon, area, length, line, tags or "{}",
                    release, seen_at, seen_at))  # fmt: skip
    return out


def load(
    conn: Any,
    con: Any,
    path: Path,
    *,
    layer: str,
    release: str,
    seen_at: datetime,
    batch: int = 20_000,
) -> int:
    """Upsert one extract in one transaction, so a stopped load leaves the layer as it was. Nothing is removed."""
    from psycopg2.extras import execute_values

    cur = con.execute(f"SELECT * FROM read_parquet('{path}')")
    total = 0
    with conn.cursor() as pg:
        pg.execute(CREATE_SQL)
        while chunk := cur.fetchmany(batch):
            rows = bronze_rows(chunk, layer=layer, release=release, seen_at=seen_at)
            if rows:
                execute_values(pg, UPSERT_SQL, rows, page_size=2000)
            total += len(rows)
    conn.commit()
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=CACHE_DIR,
        help=f"Folder for the extracts (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--release", default="", help="An Overture release (default: the newest)."
    )
    parser.add_argument(
        "--layer",
        choices=[x.name for x in LAYERS],
        action="append",
        help="Only this layer. Can repeat.",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Load into bronze (default: extract and count).",
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse).",
    )
    parser.add_argument(
        "--allow-drop",
        action="store_true",
        help="Load even when a layer is much smaller than its last load.",
    )
    args = parser.parse_args(argv)

    layers = [x for x in LAYERS if not args.layer or x.name in args.layer]
    try:
        release = args.release or fetch_release()
        con = connect()
        con.execute("SET s3_region = 'us-west-2'")
        con.execute(AXES_SQL)
        paths = {}
        for layer in layers:
            paths[layer.name] = extract(con, layer, release, args.out)
            counts = con.execute(
                "SELECT kind, count(*), count(json_extract_string(tags, 'capacity')) "
                f"FROM read_parquet('{paths[layer.name]}') GROUP BY 1 ORDER BY 2 DESC"
            ).fetchall()
            if not counts:
                raise ValueError(
                    f"no places in the {layer.name} layer; the file may have changed"
                )
            logger.info(
                "{}: {}",
                layer.name,
                "; ".join(f"{k} {n:,} ({c:,} with a capacity)" for k, n, c in counts),
            )
    except Exception as e:  # noqa: BLE001 - a failed read ends the run with a line, not a traceback
        logger.error("Extract failed: {}: {}", type(e).__name__, e)
        return 3
    if not args.write:
        logger.success(
            "Extracts of release {} are in {}; nothing loaded", release, args.out
        )
        return 0

    import psycopg2

    seen_at = datetime.now(UTC)
    conn = psycopg2.connect(_dsn(args.dsn))
    try:
        for name, path in paths.items():
            check_size(conn, name, rows_in(con, path), allow_drop=args.allow_drop)
            n = load(conn, con, path, layer=name, release=release, seen_at=seen_at)
            logger.success("Loaded {:,} {} places into {} ({})", n, name, TABLE, CREDIT)
    except ValueError as e:
        logger.error("{}", e)
        return 4
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
