"""Load the outbound links of every cached state directory page into bronze (#2538).

Reads the HTML saved by ``scrapers.state_directories.crawl`` (``data/cache/state_directories/<ST>/``) and upserts
one row per (state, page, outbound link) into ``bronze.bronze_state_directory_link`` (PK ``state_code, page_url,
link_url``). Re-runs refresh in place; nothing is dropped or truncated. Only off-site links are kept (links that
stay on the directory's own host are navigation, not the governments' websites).

Run::

    python -m ingestion.state_directories.links --dry-run
    python -m ingestion.state_directories.links --states AL TX
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger
from scrapers.state_directories.crawl import CACHE_DIR, ROOT, load_index, url_key
from scrapers.state_directories.parse import extract_links, host_of, same_site

TABLE = "bronze.bronze_state_directory_link"
BATCH = 5000

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {TABLE} (
        state_code char(2) not null,
        page_url text not null,
        link_url text not null,
        anchor_text text,
        link_host text,
        fetched_at timestamptz not null,
        primary key (state_code, page_url, link_url)
    )""",
    # #2747: the source's own GNIS id (= Census ANSI code) when it gives one, so the match needs no name.
    f"alter table {TABLE} add column if not exists source_gnis_id text",
]


def page_rows(state: str, page_url: str, html: str, fetched_at: datetime) -> list[dict]:
    """Off-site links of one page, one row per link URL (longest anchor text wins)."""
    best: dict[str, str] = {}
    for link in extract_links(html, page_url):
        if same_site(link.url, page_url):
            continue
        if len(link.text) > len(best.get(link.url, "")) or link.url not in best:
            best[link.url] = link.text
    return [
        {
            "state_code": state,
            "page_url": page_url,
            "link_url": u,
            "anchor_text": t or None,
            "link_host": host_of(u),
            "fetched_at": fetched_at,
        }
        for u, t in best.items()
    ]


def iter_state_rows(state: str, cache_dir: Path = CACHE_DIR) -> Iterator[dict]:
    state_dir = cache_dir / state
    for url, rec in load_index(state_dir).items():
        if rec.get("status") != 200:
            continue
        p = state_dir / f"{url_key(url)}.html"
        if not p.exists():
            continue
        fetched = (
            datetime.fromisoformat(rec["fetched_at"])
            if rec.get("fetched_at")
            else datetime.now(UTC)
        )
        yield from page_rows(state, url, p.read_text(errors="replace"), fetched)


def upsert(conn, rows: list[dict]) -> int:
    from psycopg2.extras import execute_values

    if not rows:
        return 0
    cols = list(rows[0])
    keys = ("state_code", "page_url", "link_url")
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c not in keys)
    sql = (
        f"insert into {TABLE} ({', '.join(cols)}) values %s "
        f"on conflict ({', '.join(keys)}) do update set {updates}"
    )
    with conn.cursor() as cur:
        execute_values(cur, sql, [tuple(r[c] for c in cols) for r in rows])
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+")
    ap.add_argument("--dry-run", action="store_true", help="parse, write nothing")
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    states = (
        sorted(s.upper() for s in args.states)
        if args.states
        else sorted(p.name for p in CACHE_DIR.iterdir() if p.is_dir())
    )
    conn = None
    if not args.dry_run:
        from ingestion.pgutil import get_engine

        conn = get_engine().raw_connection()
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()
    total = 0
    try:
        for st in states:
            rows = list(iter_state_rows(st))
            pages = len({r["page_url"] for r in rows})
            if conn is not None:
                for i in range(0, len(rows), BATCH):
                    upsert(conn, rows[i : i + BATCH])
            total += len(rows)
            logger.info("{}: {:,} links from {} pages", st, len(rows), pages)
    finally:
        if conn is not None:
            conn.close()
    logger.success(
        "{} {:,} links{}",
        "Parsed" if args.dry_run else "Upserted",
        total,
        " (dry run)" if args.dry_run else "",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
