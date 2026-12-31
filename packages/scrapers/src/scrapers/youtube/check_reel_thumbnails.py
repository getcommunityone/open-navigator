"""Check YouTube Reels thumbnails on i.ytimg.com and record unavailable videos (#5785).

Uses plain HTTP GETs to ``https://i.ytimg.com/vi/{video_id}/hqdefault.jpg`` (no YouTube Data API quota, no key).
A removed or private video either returns HTTP 404 or returns YouTube's 120x90 grey placeholder JPEG with HTTP 200
(real ``hqdefault.jpg`` stills are 480x360). Confirmed-gone IDs are upserted into ``bronze.bronze_youtube_video_gone``;
no recording row or transcript is ever deleted.

One request at a time, named ``open-navigator``, a second apart. A 403 or 429 stops the run: what was found is kept, and the
next run goes on with the videos not yet checked against the list.

Usage::

    python -m scrapers.youtube.check_reel_thumbnails --video-id PhZMyx_n3fE --dry-run
    python -m scrapers.youtube.check_reel_thumbnails --limit 10000
"""

from __future__ import annotations

import argparse
import os
import struct
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger

TABLE = "bronze.bronze_youtube_video_gone"
THUMB_URL = "https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
PLACEHOLDER_MAX_WIDTH = 120
MIN_INTERVAL = 1.0
# A refusal means stop, not try the next one.
REFUSED = frozenset({403, 429})

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id    text PRIMARY KEY,
    http_status integer,
    reason      text NOT NULL,
    checked_at  timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (video_id, http_status, reason, checked_at)
VALUES (%(video_id)s, %(http_status)s, %(reason)s, %(checked_at)s)
ON CONFLICT (video_id) DO UPDATE SET
    http_status = EXCLUDED.http_status,
    reason = EXCLUDED.reason,
    checked_at = EXCLUDED.checked_at
"""


def jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    """Parse (width, height) from JPEG SOF markers without external image libraries."""
    if len(data) < 4 or data[0] != 0xFF or data[1] != 0xD8:
        return None
    i = 2
    n = len(data)
    while i + 1 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
            continue
        if i + 2 > n:
            break
        seg_len = struct.unpack(">H", data[i : i + 2])[0]
        if seg_len < 2 or i + seg_len > n:
            break
        # SOF0..SOF3, SOF5..SOF7, SOF9..SOF11, SOF13..SOF15
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if i + 7 <= n:
                height, width = struct.unpack(">HH", data[i + 3 : i + 7])
                return (width, height)
            return None
        i += seg_len
    return None


def classify_thumbnail_response(status_code: int, content: bytes) -> tuple[bool, str]:
    """Return ``(is_gone, reason)``. Transient 5xx/429 responses are never treated as gone."""
    if status_code == 404:
        return (True, "http_404")
    if status_code != 200:
        return (False, f"http_{status_code}")
    dims = jpeg_dimensions(content)
    if dims is not None and dims[0] <= PLACEHOLDER_MAX_WIDTH:
        return (True, f"placeholder_{dims[0]}x{dims[1]}")
    return (False, "ok")


def check_one(client: httpx.Client, video_id: str) -> dict[str, Any]:
    resp = client.get(THUMB_URL.format(video_id=video_id), timeout=15.0)
    gone, reason = classify_thumbnail_response(resp.status_code, resp.content)
    return {
        "video_id": video_id,
        "gone": gone,
        "http_status": resp.status_code,
        "reason": reason,
        "checked_at": datetime.now(UTC),
    }


def select_reel_video_ids_sql(limit: int, *, table_exists: bool = True) -> tuple[str, list[Any]]:
    """Newest meeting first, so a run that stops early has checked the clips readers see first."""
    where = ["r.player = 'youtube'"]
    if table_exists:
        where.append(f"NOT EXISTS (SELECT 1 FROM {TABLE} g WHERE g.video_id = r.video_id)")
    sql = f"""
        SELECT r.video_id
        FROM public.reel r
        WHERE {" AND ".join(where)}
        GROUP BY r.video_id
        ORDER BY max(r.meeting_date) DESC NULLS LAST, r.video_id
        LIMIT %s
    """
    return sql, [limit]


def run_check(
    video_ids: Sequence[str],
    *,
    client: httpx.Client,
    save_gone: Any = None,
    dry_run: bool = False,
    min_interval: float = MIN_INTERVAL,
) -> dict[str, Any]:
    checked = 0
    unreachable = 0
    refused: int | None = None
    gone_rows: list[dict[str, Any]] = []
    for idx, vid in enumerate(video_ids):
        if idx > 0 and min_interval > 0:
            time.sleep(min_interval)
        try:
            res = check_one(client, vid)
        except httpx.HTTPError as exc:
            unreachable += 1
            logger.warning("{}: could not be reached ({})", vid, type(exc).__name__)
            if unreachable >= 5:
                logger.error("Stopping: {} videos could not be reached", unreachable)
                break
            continue
        checked += 1
        if res["http_status"] in REFUSED:
            refused = res["http_status"]
            logger.error("Stopping: i.ytimg.com answered {} after {:,} videos", refused, checked)
            break
        if res["gone"]:
            gone_rows.append(res)
            if not dry_run and save_gone is not None:
                save_gone(res)
            logger.info("Unavailable YouTube video {} ({})", vid, res["reason"])
    return {"checked": checked, "gone": len(gone_rows), "items": gone_rows, "refused": refused, "unreachable": unreachable}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Check YouTube Reels thumbnails on i.ytimg.com (#5785).")
    p.add_argument("--video-id", action="append", default=[], help="specific YouTube video_id(s) to check")
    p.add_argument("--limit", type=int, default=20_000, help="max YouTube video IDs from public.reel to check")
    p.add_argument("--min-interval", type=float, default=MIN_INTERVAL, help="seconds between HTTP requests")
    p.add_argument("--dry-run", action="store_true", help="check HTTP responses without writing to bronze")
    p.add_argument("--dsn", "--database-url", dest="dsn", default="")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    dsn = args.dsn or os.environ.get("NEON_DATABASE_URL_DEV") or os.environ.get("DATABASE_URL") or ""

    video_ids: list[str] = list(args.video_id)
    conn = None
    if dsn and (not video_ids or not args.dry_run):
        conn = psycopg2.connect(dsn)
    try:
        if not video_ids:
            if conn is None:
                raise SystemExit("Provide --video-id or a database DSN (--dsn / NEON_DATABASE_URL_DEV)")
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass(%s)", [TABLE])
                exists = cur.fetchone()[0] is not None
                sql, params = select_reel_video_ids_sql(args.limit, table_exists=exists)
                cur.execute(sql, params)
                video_ids = [r[0] for r in cur.fetchall()]
        if not args.dry_run and conn is not None:
            with conn.cursor() as cur:
                cur.execute(CREATE_SQL)
            conn.commit()

        def _save(row: dict[str, Any]) -> None:
            if conn is None:
                return
            with conn.cursor() as cur:
                cur.execute(UPSERT_SQL, row)
            conn.commit()

        with httpx.Client(follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            summary = run_check(
                video_ids,
                client=client,
                save_gone=_save if not args.dry_run else None,
                dry_run=args.dry_run,
                min_interval=args.min_interval,
            )
        logger.success("Checked {} video(s); {} unavailable.", summary["checked"], summary["gone"])
    finally:
        if conn is not None:
            conn.close()
    return 1 if summary["refused"] or summary["unreachable"] >= 5 else 0


if __name__ == "__main__":
    raise SystemExit(main())
