"""Cut the U.S. music venues, arenas and parks out of OpenStreetMap US's bulk file (#3978).

    python -m ingestion.osm.layercake                          # writes data/cache/osm/entertainment-us-<date>.geojsonseq
    python -m ingestion.osm.entertainment_locations --extract data/cache/osm/entertainment-us-<date>.geojsonseq --write

Source: Layercake (https://openstreetmap.us/our-work/layercake/), one GeoParquet file of every OpenStreetMap place in the
world, published by OpenStreetMap US for bulk use (4.4 GB). DuckDB reads only the columns and the parts of the file that
cover the United States (2 to 8 minutes), so nothing near the whole file is downloaded. It is a bulk file, not a live
query service. The data is ODbL: credit "© OpenStreetMap contributors" wherever a place shows.

The output is one GeoJSON feature per line with the feature's centroid, which ``ingestion.osm.entertainment_locations``
classifies and loads. The box takes in parts of Canada, Mexico and the Caribbean; dbt keeps only the places inside a U.S.
county. Layercake has no ``theatre:type`` tag, so an amphitheater is known by its name there.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

URL = "https://data.openstreetmap.us/layercake/pois.parquet"
CACHE_DIR = Path("data/cache/osm")
#: west, south, east, north: the 50 states, DC and Puerto Rico. Guam and other Pacific territories are outside it.
US_BOX = (-180.0, 17.5, -64.0, 72.0)
#: The tags written to each feature, in the SELECT's order after type, id, name, lon, lat.
TAGS = ("amenity", "leisure", "building", "access", "operator", "website", "wikidata")

SELECT_SQL = """
    SELECT type, id, name[1] AS name, ST_X(g) AS lon, ST_Y(g) AS lat, {tags}, ts
    FROM (
        SELECT type, id, name, {tags}, "timestamp" AS ts, ST_Centroid(geometry) AS g
        FROM read_parquet(?)
        WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
          AND len(name) > 0
          AND (amenity IN ('music_venue', 'concert_hall', 'theatre', 'arena')
               OR leisure IN ('stadium', 'park') OR building = 'stadium')
    )
""".format(tags=", ".join(TAGS))


def to_feature(row: tuple) -> dict[str, Any]:
    """One GeoJSON feature from a SELECT_SQL row; an empty tag is left out."""
    osm_type, osm_id, name, lon, lat, *tags = row[: 5 + len(TAGS)]
    props = {"name": name, **dict(zip(TAGS, tags, strict=True))}
    return {
        "type": "Feature",
        "id": f"{osm_type}/{osm_id}",
        "geometry": {"type": "Point", "coordinates": [round(lon, 7), round(lat, 7)]},
        "properties": {k: v for k, v in props.items() if v not in (None, "")},
    }


def features(rows: Iterable[tuple]) -> Iterator[dict[str, Any]]:
    """Features for the rows that have a point."""
    for row in rows:
        if row[3] is not None and row[4] is not None:
            yield to_feature(row)


def connect():
    """DuckDB with web reads on, named ``open-navigator`` to the server."""
    import duckdb

    con = duckdb.connect(config={"custom_user_agent": "open-navigator"})
    con.execute("INSTALL httpfs; LOAD httpfs; INSTALL spatial; LOAD spatial")
    con.execute("SET memory_limit = '3GB'; SET threads = 4")
    return con


def extract(out_dir: Path, *, url: str = URL, con: Any = None) -> tuple[Path, int]:
    """Write the extract and return its path and how many places it holds. Named for the data's own date, not today's."""
    con = con or connect()
    w, s, e, n = US_BOX
    rows = con.execute(SELECT_SQL, [url, w, e, s, n]).fetchall()
    if not rows:
        raise ValueError(f"no places in {url}; the file may have changed")
    newest: datetime | date = max(r[-1] for r in rows if r[-1] is not None)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"entertainment-us-{newest:%Y%m%d}.geojsonseq"
    part = path.with_suffix(".part")
    count = 0
    with part.open("w", encoding="utf-8") as fh:
        for f in features(rows):
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
            count += 1
    part.replace(path)
    return path, count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=CACHE_DIR,
        help=f"Folder for the extract (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--url", default=URL, help="The Layercake POIs file, or a local copy of it."
    )
    args = parser.parse_args(argv)
    try:
        path, count = extract(args.out, url=args.url)
    except Exception as e:  # noqa: BLE001 - a failed read ends the run with a line, not a traceback
        logger.error("Extract failed: {}: {}", type(e).__name__, e)
        return 3
    logger.success("{:,} named places written to {}", count, path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
