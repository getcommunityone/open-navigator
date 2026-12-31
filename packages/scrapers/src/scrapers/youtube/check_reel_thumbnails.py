"""Check YouTube Reels thumbnails on i.ytimg.com and record unavailable videos (#5785).

Uses plain HTTP GETs to ``https://i.ytimg.com/vi/{video_id}/hqdefault.jpg`` (no YouTube Data API quota, no key).
A removed or private video either returns HTTP 404 or returns YouTube's 120x90 grey placeholder JPEG with HTTP 200
(real ``hqdefault.jpg`` stills are 480x360). Every answer is kept in ``bronze.bronze_youtube_video_check``, one row per video,
with the newest answer: a gone video leaves Reels, and one that comes back returns. No recording or transcript is ever deleted.

One request at a time, named ``open-navigator``, a second apart. A 403 or 429 stops the run, and so do five videos that can't
be reached. The next run goes on from there: videos never looked at first, newest meeting first, then answers over
``--recheck-days`` old.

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

TABLE = "bronze.bronze_youtube_video_check"
THUMB_URL = "https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
PLACEHOLDER_MAX_WIDTH = 120
MIN_INTERVAL = 1.0
# A refusal means stop, not try the next one.
REFUSED = frozenset({403, 429})
UNREACHABLE_STOP = 5
RECHECK_DAYS = 30

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id    text PRIMARY KEY,
    gone        boolean NOT NULL,
    http_status integer,
    reason      text NOT NULL,
    checked_at  timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (video_id, gone, http_status, reason, checked_at)
VALUES (%(video_id)s, %(gone)s, %(http_status)s, %(reason)s, %(checked_at)s)
ON CONFLICT (video_id) DO UPDATE SET
    gone = EXCLUDED.gone,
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


def select_reel_video_ids_sql(limit: int, *, recheck_days: int = RECHECK_DAYS) -> tuple[str, list[Any]]:
    """Videos never looked at, newest meeting first, then the oldest answers past ``recheck_days``.

    A gone video has left ``public.reel``, so it is taken from the answers themselves.
    """
    sql = f"""
        SELECT v.video_id
        FROM (
            SELECT r.video_id, max(r.meeting_date) AS newest
            FROM public.reel r
            WHERE r.player = 'youtube'
            GROUP BY r.video_id
            UNION ALL
            SELECT g.video_id, NULL::date
            FROM {TABLE} g
            WHERE g.gone AND NOT EXISTS (SELECT 1 FROM public.reel r WHERE r.video_id = g.video_id)
        ) v
        LEFT JOIN {TABLE} c ON c.video_id = v.video_id
        WHERE c.video_id IS NULL OR c.checked_at < now() - make_interval(days => %s)
        ORDER BY c.checked_at NULLS FIRST, v.newest DESC NULLS LAST, v.video_id
        LIMIT %s
    """
    return sql, [recheck_days, limit]


def run_check(
    video_ids: Sequence[str],
    *,
    client: httpx.Client,
    save: Any = None,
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
            if unreachable >= UNREACHABLE_STOP:
                logger.error("Stopping: {} videos could not be reached", unreachable)
                break
            continue
        checked += 1
        if res["http_status"] in REFUSED:
            refused = res["http_status"]
            logger.error("Stopping: i.ytimg.com answered {} after {:,} videos", refused, checked)
            break
        # Any other answer (a 5xx) says nothing about the video, so it isn't kept and the video is asked for again.
        if not dry_run and save is not None and res["http_status"] in (200, 404):
            save(res)
        if res["gone"]:
            gone_rows.append(res)
            logger.info("Unavailable YouTube video {} ({})", vid, res["reason"])
    return {"checked": checked, "gone": len(gone_rows), "items": gone_rows, "refused": refused, "unreachable": unreachable}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Check YouTube Reels thumbnails on i.ytimg.com (#5785).")
    p.add_argument("--video-id", action="append", default=[], help="specific YouTube video_id(s) to check")
    p.add_argument("--limit", type=int, default=20_000, help="max YouTube video IDs from public.reel to check")
    p.add_argument("--min-interval", type=float, default=MIN_INTERVAL, help="seconds between HTTP requests")
    p.add_argument("--recheck-days", type=int, default=RECHECK_DAYS, help="ask again for a video whose answer is older")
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
    if not dsn and not (video_ids and args.dry_run):
        raise SystemExit("Set a database (--dsn or NEON_DATABASE_URL_DEV), or give --video-id with --dry-run")
    conn = psycopg2.connect(dsn) if dsn and not (video_ids and args.dry_run) else None
    try:
        if conn is not None:
            # Each statement on its own: a run takes hours and must not hold a lock on public.reel, which is rebuilt each night.
            conn.autocommit = True
            with conn.cursor() as cur:
                if not args.dry_run:
                    cur.execute(CREATE_SQL)
                if not video_ids:
                    cur.execute("SELECT to_regclass(%s)", [TABLE])
                    if cur.fetchone()[0] is None:
                        raise SystemExit(f"{TABLE} doesn't exist yet: give --video-id, or run without --dry-run")
                    cur.execute(*select_reel_video_ids_sql(args.limit, recheck_days=args.recheck_days))
                    video_ids = [r[0] for r in cur.fetchall()]

        def _save(row: dict[str, Any]) -> None:
            if conn is not None:
                with conn.cursor() as cur:
                    cur.execute(UPSERT_SQL, row)

        with httpx.Client(follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            summary = run_check(
                video_ids,
                client=client,
                save=_save if not args.dry_run else None,
                dry_run=args.dry_run,
                min_interval=args.min_interval,
            )
        logger.success("Checked {} video(s); {} unavailable.", summary["checked"], summary["gone"])
    finally:
        if conn is not None:
            conn.close()
    return 1 if summary["refused"] or summary["unreachable"] >= UNREACHABLE_STOP else 0


if __name__ == "__main__":
    raise SystemExit(main())
