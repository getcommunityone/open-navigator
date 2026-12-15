"""Timed captions for the YouTube videos the site quotes (#2726).

LocalView transcripts have text but no timings, so a quote from them plays from 0:00. This module finds the videos the
quote pickers actually show (``GET /api/topics/{id}/states?quotes_per_state=3`` for every curated topic) whose bronze
transcript has no segments, fetches their timed captions with the shared transcript client, and stores the segments on
the existing ``bronze.bronze_event_youtube_transcript`` row. The row's text is left as it is, so the quote and its topic
links do not change; only where the video starts does.

Scraping rules (AGENTS.md): public captions only, slow (``--delay`` seconds between videos, default 6), the shared
client's cookies file, no proxy (Webshare is forced off) and the VPN guard stays on. A ``RequestBlocked`` / ``IpBlocked``
stops the run at once: nothing is retried harder. A video with no caption track is recorded in
``bronze_transcript_fetch_attempts`` so it is not asked for again for 30 days. Never Gemini.

    python -m scrapers.youtube.fetch_quoted_captions --from-api http://localhost:8001 --list-only
    python -m scrapers.youtube.fetch_quoted_captions --from-api http://localhost:8001 --limit 1000 --delay 6
    python -m scrapers.youtube.fetch_quoted_captions --video-ids-file ids.txt
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
import urllib.request
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from loguru import logger
from core_lib.http import USER_AGENT as SHARED_USER_AGENT

YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")

STORE_SEGMENTS_SQL = """
    UPDATE bronze.bronze_event_youtube_transcript
    SET segments = %(segments)s::jsonb, has_transcript = TRUE, last_updated = CURRENT_TIMESTAMP
    WHERE video_id = %(video_id)s AND segments IS NULL
"""

PENDING_SQL = """
    SELECT t.video_id
    FROM bronze.bronze_event_youtube_transcript t
    LEFT JOIN bronze.bronze_transcript_fetch_attempts a ON a.video_id = t.video_id
    WHERE t.video_id = ANY(%(ids)s) AND t.segments IS NULL AND t.raw_text IS NOT NULL
      AND (a.video_id IS NULL OR a.last_attempt_at < CURRENT_TIMESTAMP - make_interval(days => %(retry_days)s))
"""


def _get_json(url: str) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": SHARED_USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def quoted_video_ids(
    api_base: str,
    topic_ids: Sequence[int] | None = None,
    *,
    quotes_per_state: int = 3,
    get_json: Callable[[str], Any] = _get_json,
) -> dict[str, int]:
    """YouTube video_id -> how many shown quotes (across topics) start at 0:00 for want of timings.

    A quote is "shown" when the state map picker returns it. Videos whose quote already has ``start_seconds`` are left
    out, and so are non-YouTube ids (Open Publica, Granicus)."""
    base = api_base.rstrip("/")
    if topic_ids is None:
        topics = get_json(f"{base}/api/topics")
        topic_ids = [int(t["topic_id"]) for t in (topics if isinstance(topics, list) else topics.get("topics", [])) if t.get("source") == "curated"]
    out: dict[str, int] = {}
    for tid in topic_ids:
        try:
            data = get_json(f"{base}/api/topics/{tid}/states?quotes_per_state={quotes_per_state}")
        except Exception as exc:  # noqa: BLE001 - one topic failing must not drop the list
            logger.warning("topic {}: {}", tid, exc)
            continue
        for m in data.get("newest", []):
            vid = str(m.get("video_id") or "")
            if m.get("start_seconds") is None and YOUTUBE_ID.match(vid):
                out[vid] = out.get(vid, 0) + 1
    return out


def pending_ids(conn: Any, ids: Iterable[str], *, retry_days: int = 30) -> list[str]:
    """The ids whose bronze transcript has text but no segments and that were not found captionless recently."""
    cur = conn.cursor()
    try:
        cur.execute(PENDING_SQL, {"ids": list(ids), "retry_days": retry_days})
        found = {r[0] for r in cur.fetchall()}
    finally:
        cur.close()
    return [i for i in ids if i in found]


def store_segments(conn: Any, video_id: str, segments: list[dict[str, Any]]) -> bool:
    """Set the row's segments (only where it has none); the text and source stay. True when a row changed."""
    cur = conn.cursor()
    try:
        cur.execute(STORE_SEGMENTS_SQL, {"video_id": video_id, "segments": json.dumps(segments)})
        changed = cur.rowcount > 0
    finally:
        cur.close()
    conn.commit()
    return changed


def run(
    conn: Any,
    ids: Sequence[str],
    *,
    fetch: Callable[[str], dict[str, Any] | None],
    blocked: tuple[type[BaseException], ...],
    skippable: tuple[type[BaseException], ...] = (),
    record_unavailable: Callable[[Any, str], None],
    limit: int | None = None,
    delay: float = 6.0,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Fetch and store, one video at a time, slowly. Stops at the first block. Returns the counts."""
    stats: dict[str, Any] = {"stored": 0, "no_captions": 0, "tried": 0, "blocked": False}
    for vid in ids[: limit or None]:
        stats["tried"] += 1
        try:
            payload = fetch(vid)
        except blocked as exc:
            logger.error("blocked on {} ({}): stopping, nothing retried", vid, type(exc).__name__)
            stats["blocked"] = True
            break
        except skippable as exc:  # this video has no usable captions (unplayable, private, age-gated): not a block
            logger.warning("{}: {}", vid, type(exc).__name__)
            payload = None
        segs = (payload or {}).get("segments") or []
        if not segs:
            record_unavailable(conn, vid)
            stats["no_captions"] += 1
        elif store_segments(conn, vid, segs):
            stats["stored"] += 1
        sleep(delay + random.uniform(0, delay / 2))
    return stats


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--from-api", default="", help="API base URL: the videos its quote pickers show")
    p.add_argument("--video-ids-file", default="", help="one YouTube id per line, instead of --from-api")
    p.add_argument("--limit", type=int, default=0, help="most videos to try this run (0 = all)")
    p.add_argument("--delay", type=float, default=6.0, help="seconds between videos (plus up to half again)")
    p.add_argument("--cookies", default="", help="cookies.txt (default: the shared client's)")
    p.add_argument("--list-only", action="store_true", help="print the priority list size and stop")
    p.add_argument("--write-ids", default="", help="write the pending ids to this file")
    args = p.parse_args(argv)

    os.environ["YOUTUBE_USE_WEBSHARE"] = "0"  # no proxy tricks: direct egress behind the VPN guard, with cookies
    import psycopg2
    from youtube_transcript_api._errors import (
        CouldNotRetrieveTranscript,
        IpBlocked,
        RequestBlocked,
    )

    from scrapers.youtube.backfill_transcripts import (
        _resolve_database_url,
        fetch_transcript_simple,
        read_video_ids_file,
        record_transcript_unavailable,
    )

    if args.video_ids_file:
        ids = read_video_ids_file(args.video_ids_file)
        weight = {i: 1 for i in ids}
    elif args.from_api:
        weight = quoted_video_ids(args.from_api)
    else:
        p.error("give --from-api or --video-ids-file")
    conn = psycopg2.connect(_resolve_database_url())
    try:
        todo = pending_ids(conn, sorted(weight, key=lambda i: (-weight[i], i)))
        logger.info("{:,} quoted YouTube videos have no timings; {:,} still to fetch", len(weight), len(todo))
        if args.write_ids:
            with open(args.write_ids, "w", encoding="utf-8") as fh:
                fh.write("\n".join(todo) + "\n")
        if args.list_only:
            return 0
        stats = run(
            conn,
            todo,
            fetch=lambda v: fetch_transcript_simple(v, cookies_file=args.cookies or None),
            blocked=(RequestBlocked, IpBlocked),
            skippable=(CouldNotRetrieveTranscript,),
            record_unavailable=lambda c, v: record_transcript_unavailable(c, v, status="no_captions"),
            limit=args.limit or None,
            delay=args.delay,
        )
        logger.success("{}", stats)
        return 3 if stats["blocked"] else 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
