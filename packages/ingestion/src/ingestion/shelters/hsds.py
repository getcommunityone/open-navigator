"""Land an Open Referral HSDS 3.0 feed in bronze (#2309).

    python -m ingestion.shelters.hsds --source feedam                 # every resource, resuming
    python -m ingestion.shelters.hsds --source feedam --restart       # page 1 again
    python -m ingestion.shelters.hsds --source feedam --max-pages 2 --dry-run
    python -m ingestion.shelters.hsds --source feedam --dsn URL       # write somewhere other than the local warehouse

HSDS (Human Services Data Specification, https://docs.openreferral.org) is the open standard
that 211s and resource directories use to publish services. This loader reads any HSDS 3.0 feed
listed in ``SOURCES``, one resource at a time (``RESOURCES``), with ``?page=N&per_page=1000``,
``--delay`` seconds apart, identified as ``open-navigator``. A 403 or 429 stops the run; a network
failure is retried once after a pause. Each record lands as raw JSONB keyed by
(source, resource, record_id). dbt does all joining and typing (``stg_hsds__service_location``).
Progress is saved per resource in ``data/cache/shelters/hsds_<source>_progress.json``.

Sources:
  feedam   Feed America (https://feedam.org, EIN 92-1761881): U.S. food-assistance listings.
           Licence CC BY 4.0. Credit: "Data from Feed America, feedam.org, EIN 92-1761881",
           linked to https://feedam.org. robots.txt allows ``/`` (checked 2026-12-07).

Privacy: HSDS ``contacts`` (named staff) are not fetched. Services, locations, addresses, phones
and taxonomy are organization records.
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from ingestion.shelters.directory import USER_AGENT, _dsn

SOURCES: dict[str, dict[str, str]] = {
    "feedam": {
        "base_url": "https://feedam-api.emperormew.workers.dev/hsds/v3",
        "home": "https://feedam.org",
        "attribution": "Data from Feed America, feedam.org, EIN 92-1761881",
        "license": "CC BY 4.0",
    },
}
# What dbt needs to build one row per service at a location, with its categories.
RESOURCES: tuple[str, ...] = (
    "taxonomy_terms",
    "services",
    "locations",
    "addresses",
    "phones",
    "service_at_location",
    "attributes",
)
PER_PAGE = 1000
CACHE_DIR = Path("data/cache/shelters")
TABLE = "bronze.bronze_hsds_record"


class StopFetching(RuntimeError):
    """The feed said stop (403/429) or sent something that isn't an HSDS page."""


def parse_page(text: str) -> tuple[list[dict], int | None]:
    """The records on one page and the feed's total page count (None when it doesn't say)."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise StopFetching(f"feed answered with something other than JSON: {e}") from e
    if isinstance(doc, list):
        return [r for r in doc if isinstance(r, dict) and r.get("id")], None
    if not isinstance(doc, dict) or not isinstance(doc.get("contents"), list):
        raise StopFetching(
            "feed page has no 'contents' list; not an HSDS 3.0 paged response"
        )
    rows = [r for r in doc["contents"] if isinstance(r, dict) and r.get("id")]
    total = doc.get("total_pages")
    return rows, int(total) if isinstance(total, int | str) and str(
        total
    ).isdigit() else None


def bronze_rows(
    source: str, resource: str, records: list[dict], *, seen_at: datetime
) -> list[tuple]:
    out: dict[str, tuple] = {}
    for r in records:
        rid = str(r["id"])
        out[rid] = (
            source,
            resource,
            rid,
            json.dumps(r, ensure_ascii=False),
            seen_at,
            seen_at,
        )
    return list(out.values())


CREATE_SQL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TABLE} (
        source         text        NOT NULL,
        resource       text        NOT NULL,
        record_id      text        NOT NULL,
        record         jsonb       NOT NULL,
        first_seen_at  timestamptz NOT NULL,
        last_seen_at   timestamptz NOT NULL,
        PRIMARY KEY (source, resource, record_id)
    );
"""

UPSERT_SQL = f"""
    INSERT INTO {TABLE} (source, resource, record_id, record, first_seen_at, last_seen_at)
    VALUES %s
    ON CONFLICT (source, resource, record_id) DO UPDATE SET
        record = EXCLUDED.record, last_seen_at = EXCLUDED.last_seen_at
"""


def fetch_page(
    client, base_url: str, resource: str, page: int, *, pause: float
) -> tuple[list[dict], int | None]:
    import httpx
    from scrapers.net.direct import get_with_direct_fallback

    url = f"{base_url}/{resource}"
    params = {"page": page, "per_page": PER_PAGE}
    for attempt in (1, 2):
        try:
            resp = get_with_direct_fallback(client, url, params=params)
        except httpx.HTTPError as e:
            if attempt == 2:
                raise
            logger.warning(
                "{} page {}: {}; retrying once after {:.0f}s", resource, page, e, pause
            )
            time.sleep(pause)
            continue
        if resp.status_code in (403, 429):
            raise StopFetching(
                f"HTTP {resp.status_code} from {url}; stopping (back off, don't retry harder)"
            )
        resp.raise_for_status()
        return parse_page(resp.text)
    raise AssertionError("unreachable")


def _progress_path(cache_dir: Path, source: str) -> Path:
    return cache_dir / f"hsds_{source}_progress.json"


def _load_progress(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def main(argv: list[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--source", required=True, choices=sorted(SOURCES), help="Which HSDS feed."
    )
    parser.add_argument(
        "--resource",
        action="append",
        choices=RESOURCES,
        help="Only these resources (repeatable).",
    )
    parser.add_argument(
        "--delay", type=float, default=1.0, help="Seconds between requests (default 1)."
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=0,
        help="Stop each resource after this many pages (0 = all).",
    )
    parser.add_argument("--restart", action="store_true", help="Ignore saved progress.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=CACHE_DIR,
        help=f"Progress file folder (default {CACHE_DIR}).",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Fetch and parse, write nothing."
    )
    parser.add_argument(
        "--dsn",
        default="",
        help="Postgres URL for bronze (default: the local warehouse). Neon is never read.",
    )
    args = parser.parse_args(argv)

    src = SOURCES[args.source]
    resources = args.resource or list(RESOURCES)
    progress_path = _progress_path(args.cache_dir, args.source)
    progress = {} if args.restart else _load_progress(progress_path)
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

    try:
        with httpx.Client(
            timeout=120.0, follow_redirects=True, headers={"User-Agent": USER_AGENT}
        ) as client:
            for resource in resources:
                state = progress.get(resource) or {}
                if state.get("done") and not args.restart:
                    logger.info(
                        "{}: done in an earlier run; skipping (use --restart to reload)",
                        resource,
                    )
                    continue
                page = int(state.get("next_page") or 1)
                pages_this_run = 0
                total_rows = 0
                while True:
                    try:
                        rows, total_pages = fetch_page(
                            client,
                            src["base_url"],
                            resource,
                            page,
                            pause=max(30.0, args.delay * 10),
                        )
                    except (StopFetching, httpx.HTTPError) as e:
                        logger.error(
                            "{} page {}: {}; stopping (progress saved)",
                            resource,
                            page,
                            e,
                        )
                        return 4
                    if rows and cur is not None:
                        execute_values(
                            cur,
                            UPSERT_SQL,
                            bronze_rows(args.source, resource, rows, seen_at=seen_at),
                        )
                        conn.commit()
                    total_rows += len(rows)
                    pages_this_run += 1
                    last = not rows or (total_pages is not None and page >= total_pages)
                    progress[resource] = {
                        "next_page": 1 if last else page + 1,
                        "done": last,
                    }
                    if not args.dry_run:
                        progress_path.parent.mkdir(parents=True, exist_ok=True)
                        progress_path.write_text(json.dumps(progress, indent=2))
                    if page % 25 == 0 or last:
                        logger.info(
                            "{} page {}/{}: {:,} rows this run",
                            resource,
                            page,
                            total_pages or "?",
                            total_rows,
                        )
                    if last or (args.max_pages and pages_this_run >= args.max_pages):
                        break
                    page += 1
                    time.sleep(args.delay)
                time.sleep(args.delay)
    finally:
        if conn is not None:
            conn.close()

    if not args.dry_run and all((progress.get(r) or {}).get("done") for r in RESOURCES):
        progress = {"last_complete_run": seen_at.isoformat()}
        progress_path.write_text(json.dumps(progress, indent=2))
    logger.success(
        "HSDS {} {} ({}; credit: {})",
        args.source,
        "fetched (dry run, nothing written)"
        if args.dry_run
        else f"loaded into {TABLE}",
        src["license"],
        src["attribution"],
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
