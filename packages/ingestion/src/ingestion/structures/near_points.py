"""Land the building outlines near any of our point sets, from FEMA/ORNL USA Structures (#2564).

    python -m ingestion.structures.near_points --points hospital                 # every HIFLD hospital
    python -m ingestion.structures.near_points --points hospital --limit 20      # a sample
    python -m ingestion.structures.near_points --points hospital --missing-only  # not fetched yet
    python -m ingestion.structures.near_points --points hospital --dry-run       # fetch, don't write
    python -m ingestion.structures.near_points --points data_center_site         # same as ingestion.data_centers.structures

The general form of ``ingestion.data_centers.structures`` (#2557): the same layer, the same query and the same building
table (``bronze.bronze_usa_structure``), for any point set named in ``POINT_SETS``. Each point set has its own
candidate table of (point, building) pairs; dbt picks the point's building (``data_center_site_structure`` for data
center sites, ``hospital_structure`` for hospitals, #2564). This loader keeps every candidate.

Only the buildings near our own points are fetched, never the whole national layer: one query per point for the
buildings within ``--radius`` metres, spaced ``--interval`` seconds apart and identified as open-navigator.

Point sets:

- ``data_center_site``: ``public.data_center_site`` (the #2557 loader's own set and tables).
- ``hospital``: HIFLD hospitals, from ``staging.stg_hifld__location`` (``source_dataset = 'hospitals'``), keyed by the
  HIFLD record id. Coordinates are read from the dbt staging model, which already types them: no JSONB in Python.

Writes only to the local / dev warehouse: ``--database-url``, else ``NEON_DATABASE_URL_DEV``. Never production.
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from loguru import logger

from ingestion.data_centers.structures import (
    CANDIDATES as DATA_CENTER_CANDIDATES,
)
from ingestion.data_centers.structures import (
    CREATE_STRUCTURES_SQL,
    UPSERT_STRUCTURE_SQL,
    fetch_near,
    structure_rows,
)


@dataclass(frozen=True)
class PointSet:
    """Where a set of points comes from and where its (point, building) candidates land."""

    name: str
    key_column: str  # the candidate table's point id column
    candidate_table: str
    points_sql: str  # SELECT <id>, latitude, longitude ... with a {missing} slot before ORDER BY
    label: str  # plural, for the log

    def create_sql(self) -> str:
        return (
            CREATE_STRUCTURES_SQL
            + f"""
    CREATE TABLE IF NOT EXISTS {self.candidate_table} (
        {self.key_column} text NOT NULL,
        structure_uuid    text NOT NULL,
        radius_m          integer NOT NULL,
        fetched_at        timestamptz NOT NULL DEFAULT now(),
        PRIMARY KEY ({self.key_column}, structure_uuid)
    );
"""
        )

    def upsert_candidate_sql(self) -> str:
        return f"""
    INSERT INTO {self.candidate_table} ({self.key_column}, structure_uuid, radius_m)
    VALUES %s
    ON CONFLICT ({self.key_column}, structure_uuid) DO UPDATE SET radius_m = EXCLUDED.radius_m, fetched_at = now()
"""

    def select_sql(self, missing_only: bool) -> str:
        missing = (
            f"""
      AND NOT EXISTS (SELECT 1 FROM {self.candidate_table} AS c WHERE c.{self.key_column} = p.point_id)"""
            if missing_only
            else ""
        )
        return self.points_sql.format(missing=missing)


POINT_SETS: dict[str, PointSet] = {
    "data_center_site": PointSet(
        name="data_center_site",
        key_column="data_center_site_id",
        candidate_table=DATA_CENTER_CANDIDATES,
        points_sql="""
    SELECT p.point_id, p.latitude, p.longitude
    FROM (SELECT data_center_site_id AS point_id, latitude, longitude FROM public.data_center_site) AS p
    WHERE p.latitude IS NOT NULL AND p.longitude IS NOT NULL{missing}
    ORDER BY p.point_id
""",
        label="data center sites",
    ),
    "hospital": PointSet(
        name="hospital",
        key_column="hifld_hospital_id",
        candidate_table="bronze.bronze_hospital_structure_candidate",
        points_sql="""
    SELECT p.point_id, p.latitude, p.longitude
    FROM (
        SELECT source_id AS point_id, latitude, longitude
        FROM staging.stg_hifld__location
        WHERE source_dataset = 'hospitals' AND source_id IS NOT NULL
    ) AS p
    WHERE p.latitude IS NOT NULL AND p.longitude IS NOT NULL
      AND p.latitude BETWEEN -90 AND 90 AND p.longitude BETWEEN -180 AND 180{missing}
    ORDER BY p.point_id
""",
        label="hospitals",
    ),
}


def candidate_rows(point_id: str, rows: Iterable[tuple], radius_m: int) -> list[tuple]:
    """One (point, building, radius) row per building row from ``structure_rows``."""
    return [(str(point_id), r[0], radius_m) for r in rows]


def fetch_point_set(
    points: Iterable[tuple],
    fetch: Callable[[float, float], list[dict]],
    store: Callable[[list[tuple], list[tuple]], None] | None,
    radius_m: int,
) -> tuple[int, int]:
    """Fetch the buildings near each (id, latitude, longitude); ``store(structures, candidates)`` unless a dry run.

    Returns (points looked up, buildings found).
    """
    points = list(points)
    found = 0
    for i, (point_id, lat, lon) in enumerate(points, 1):
        rows = structure_rows(fetch(float(lat), float(lon)))
        found += len(rows)
        if store is not None and rows:
            store(rows, candidate_rows(point_id, rows, radius_m))
        if i % 50 == 0 or i == len(points):
            logger.info("[{}/{}] points, {:,} buildings so far", i, len(points), found)
    return len(points), found


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--points",
        choices=sorted(POINT_SETS),
        required=True,
        help="Which point set to look around.",
    )
    parser.add_argument(
        "--radius",
        type=int,
        default=150,
        help="Metres around each point (default 150).",
    )
    parser.add_argument(
        "--limit", type=int, default=0, help="Only the first N points (0 = all)."
    )
    parser.add_argument(
        "--missing-only", action="store_true", help="Skip points already fetched."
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
    if args.radius < 1:
        parser.error("--radius must be at least 1 metre")
    ps = POINT_SETS[args.points]

    import psycopg2
    from psycopg2.extras import execute_values

    from ingestion.data_centers.community_events import PoliteFetcher

    fetcher = PoliteFetcher(min_interval=args.interval)
    with psycopg2.connect(args.database_url) as conn:
        with conn.cursor() as cur:
            if not args.dry_run:
                cur.execute(ps.create_sql())
                conn.commit()
            cur.execute(ps.select_sql(args.missing_only and not args.dry_run))
            points = cur.fetchall()
        if args.limit:
            points = points[: args.limit]
        logger.info(
            "{:,} {} to look up (radius {} m)", len(points), ps.label, args.radius
        )

        def store(structures: list[tuple], candidates: list[tuple]) -> None:
            with conn.cursor() as cur:
                execute_values(cur, UPSERT_STRUCTURE_SQL, structures, page_size=100)
                execute_values(cur, ps.upsert_candidate_sql(), candidates)
            conn.commit()

        n, found = fetch_point_set(
            points,
            lambda lat, lon: fetch_near(fetcher, lat, lon, args.radius),
            None if args.dry_run else store,
            args.radius,
        )
    logger.success(
        "{} {:,} buildings around {:,} {}{}",
        "Fetched" if args.dry_run else "Stored",
        found,
        n,
        ps.label,
        " (dry run)" if args.dry_run else "",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
