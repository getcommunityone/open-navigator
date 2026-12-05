"""Fill an empty ``channel_id`` on ``bronze.bronze_event_youtube`` from the YouTube Data API (#1968).

Rows restored after the 2026-11-30 bronze drop lost ``channel_id``. Without it the channel classifier
(``scrapers.youtube.classify_channel_purpose``) can't mark a meeting's channel as government, so the
meeting is skipped by government-only steps. This looks the videos up with the official API
(``videos.list part=snippet``, 50 ids per request; googleapis.com only) and fills ``channel_id`` and
``channel_url`` ONLY where they are empty. Nothing that already has a value is changed.

Before any write, the ids it will touch are saved to an undo CSV. Deleted or private videos return no
item and are left untouched. A 403 or 429 stops the run (AGENTS.md: back off, don't retry harder).

Quota: ``videos.list`` costs 1 unit per request, so 22,718 videos are about 455 units (the free daily
limit is 10,000).

Usage::

    python -m scrapers.youtube.fill_missing_channel_ids --topic-linked-only --dry-run
    python -m scrapers.youtube.fill_missing_channel_ids --topic-linked-only
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

BATCH = 50
API_URL = "https://www.googleapis.com/youtube/v3/videos"
USER_AGENT = "open-navigator (civic meeting catalog; +https://www.communityone.com)"

SELECT_SQL = """
    SELECT DISTINCT y.video_id
    FROM bronze.bronze_event_youtube y
    {join}
    WHERE coalesce(y.channel_id, '') = ''
      AND coalesce(y.datasource, '') <> 'localview'
      AND y.video_id ~ '^[A-Za-z0-9_-]{{11}}$'
    ORDER BY y.video_id
"""
TOPIC_JOIN = "JOIN gold.topic_transcript_link l ON l.video_id = y.video_id"

UPDATE_SQL = """
    UPDATE bronze.bronze_event_youtube
    SET channel_id = %(channel_id)s,
        channel_url = coalesce(nullif(channel_url, ''), %(channel_url)s)
    WHERE video_id = %(video_id)s AND coalesce(channel_id, '') = ''
"""


class StopForQuota(RuntimeError):
    """A 403/429 from the API: stop, don't retry harder (AGENTS.md scraping rules)."""


def batches(ids: Sequence[str], size: int = BATCH) -> Iterable[list[str]]:
    for i in range(0, len(ids), size):
        yield list(ids[i : i + size])


def fetch_channels(ids: Sequence[str], api_key: str) -> dict[str, str]:
    """``{video_id: channel_id}`` for the ids the API returns (deleted/private ids are absent)."""
    params = {
        "part": "snippet",
        "id": ",".join(ids),
        "key": api_key,
        "maxResults": str(BATCH),
    }
    req = urllib.request.Request(
        f"{API_URL}?{urllib.parse.urlencode(params)}",
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            raise StopForQuota(f"YouTube API returned {exc.code}; stopping") from exc
        raise
    return channels_from_response(data)


def channels_from_response(data: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in data.get("items") or []:
        vid = item.get("id")
        ch = (item.get("snippet") or {}).get("channelId")
        if vid and ch:
            out[str(vid)] = str(ch)
    return out


def plan_fills(
    ids: Sequence[str],
    fetch: Callable[[Sequence[str]], dict[str, str]],
    pause: float = 0.0,
) -> tuple[dict[str, str], int]:
    """Look every id up in batches. Returns (found, missing_count)."""
    found: dict[str, str] = {}
    for chunk in batches(ids):
        found.update(fetch(chunk))
        if pause:
            time.sleep(pause)
    return found, len(ids) - len(found)


def write_undo(path: Path, ids: Iterable[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video_id", "channel_id_before"])
        for vid in ids:
            w.writerow([vid, ""])


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Fill empty channel_id on bronze_event_youtube from the YouTube API (#1968)"
    )
    p.add_argument(
        "--topic-linked-only", action="store_true", help="Only videos linked to a topic"
    )
    p.add_argument("--limit", type=int, default=None, help="Most videos to look up")
    p.add_argument(
        "--dry-run", action="store_true", help="Look up and report; write nothing"
    )
    p.add_argument("--database-url", default=os.environ.get("DATABASE_URL", ""))
    p.add_argument("--undo-dir", default=str(Path.home() / "backups" / "rebuild_logs"))
    p.add_argument(
        "--pause", type=float, default=0.2, help="Seconds between API requests"
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        logger.error("YOUTUBE_API_KEY is required")
        return 2
    import psycopg2

    conn = psycopg2.connect(args.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                SELECT_SQL.format(join=TOPIC_JOIN if args.topic_linked_only else "")
            )
            ids = [r[0] for r in cur.fetchall()]
        conn.rollback()
        if args.limit:
            ids = ids[: args.limit]
        logger.info(
            "{:,} videos with an empty channel_id ({:,} API requests)",
            len(ids),
            (len(ids) + BATCH - 1) // BATCH,
        )
        try:
            found, missing = plan_fills(
                ids, lambda c: fetch_channels(c, api_key), pause=args.pause
            )
        except StopForQuota as exc:
            logger.error("{}", exc)
            return 3
        logger.info(
            "found a channel for {:,}; {:,} deleted or private (left untouched); {:,} distinct channels",
            len(found),
            missing,
            len(set(found.values())),
        )
        if args.dry_run:
            logger.info("dry run: nothing written")
            return 0
        undo = (
            Path(args.undo_dir)
            / f"channel_id_fill_before_{datetime.now():%Y%m%d_%H%M%S}.csv"
        )
        write_undo(undo, found)
        logger.info("undo list: {}", undo)
        with conn, conn.cursor() as cur:
            n = 0
            for vid, ch in found.items():
                cur.execute(
                    UPDATE_SQL,
                    {
                        "video_id": vid,
                        "channel_id": ch,
                        "channel_url": f"https://www.youtube.com/channel/{ch}",
                    },
                )
                n += cur.rowcount
        logger.success("filled channel_id on {:,} rows", n)
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
