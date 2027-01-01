"""Find Reels videos YouTube won't play on other sites, and archive.org's copy of each (#6010).

Some governments turn off YouTube's "allow embedding" setting, and YouTube then shows "Video unavailable" in our player.
``check_reel_thumbnails`` can't see it: a blocked video still has its still. YouTube's Data API says it
(``status.embeddable``), 50 videos a request, one quota unit each, so a pass over every Reels video is about 155 units.

For a blocked video this looks for the same recording in archive.org's collections. A copy counts only when archive.org
records the same YouTube video id, the item is open to everyone, and its MP4 is as long as YouTube's video, within
``MAX_LENGTH_GAP_S``: a trimmed copy would play the wrong moment. We link to the copy and never download it.

Every answer is kept in ``bronze.bronze_youtube_embed_check``, one row per video, with the newest answer. ``reel`` plays the
copy, or leaves the clip out when there is none. No recording or transcript is ever deleted, and a video that can be
embedded again goes back to YouTube's player.

Usage::

    python -m scrapers.youtube.check_reel_embeds --video-id PggYDUr7rPI --dry-run
    python -m scrapers.youtube.check_reel_embeds
"""

from __future__ import annotations

import argparse
import os
import re
import time
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

from scrapers.net.public_dns import public_dns_transport

TABLE = "bronze.bronze_youtube_embed_check"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
ARCHIVE_ITEM_URL = "https://archive.org/metadata/{identifier}"
KEY_NAMES = ("YOUTUBE_API_KEY", "YOUTUBE_API_KEY_1", "YOUTUBE_API_KEY_2", "YOUTUBE_API_KEY_3")
BATCH = 50
ARCHIVE_BATCH = 20
ARCHIVE_INTERVAL = 1.0
RECHECK_DAYS = 7
MAX_LENGTH_GAP_S = 2.0
# An empty answer about this many videos is a fault in the answer, not that many videos gone at once.
EMPTY_BATCH_STOP = 10

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id         text PRIMARY KEY,
    embeddable       boolean NOT NULL,
    reason           text NOT NULL,
    duration_seconds integer,
    archive_url      text,
    checked_at       timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (video_id, embeddable, reason, duration_seconds, archive_url, checked_at)
VALUES (%(video_id)s, %(embeddable)s, %(reason)s, %(duration_seconds)s, %(archive_url)s, %(checked_at)s)
ON CONFLICT (video_id) DO UPDATE SET
    embeddable = EXCLUDED.embeddable,
    reason = EXCLUDED.reason,
    duration_seconds = EXCLUDED.duration_seconds,
    archive_url = EXCLUDED.archive_url,
    checked_at = EXCLUDED.checked_at
"""


class StopRun(RuntimeError):
    """A refusal or a faulty answer: keep what was learned and ask no more."""


def iso_seconds(value: str | None) -> int | None:
    """Seconds in YouTube's ISO 8601 length ('PT2H39M44S', 'P1DT2S'); None for a live or unreadable one."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value or "")
    if not m or not any(m.groups()):
        return None
    d, h, mi, s = (int(g or 0) for g in m.groups())
    return (d * 86400 + h * 3600 + mi * 60 + s) or None


def read_video(video_id: str, item: Mapping[str, Any] | None) -> dict[str, Any]:
    """One row from YouTube's answer. Only a plain "no" is a block: a missing setting says nothing."""
    blocked = item is not None and (item.get("status") or {}).get("embeddable") is False
    return {
        "video_id": video_id,
        "embeddable": item is not None and not blocked,
        "reason": "not_found" if item is None else "embedding_disabled" if blocked else "ok",
        "duration_seconds": iso_seconds(((item or {}).get("contentDetails") or {}).get("duration")),
        "archive_url": None,
        "checked_at": datetime.now(UTC),
    }


class YouTube:
    """The Data API with our keys, one at a time: the next key only when one has used up its day."""

    def __init__(self, client: httpx.Client, keys: Sequence[str]) -> None:
        self.client, self.keys = client, list(keys)

    def ask(self, video_ids: Sequence[str]) -> list[dict[str, Any]]:
        while self.keys:
            resp = self.client.get(
                VIDEOS_URL,
                params={"part": "status,contentDetails", "id": ",".join(video_ids), "maxResults": BATCH},
                headers={"X-goog-api-key": self.keys[0]},  # never in the address, which errors print
            )
            if resp.status_code == 200:
                found = {i["id"]: i for i in resp.json().get("items", [])}
                if not found and len(video_ids) >= EMPTY_BATCH_STOP:
                    raise StopRun(f"YouTube answered nothing about {len(video_ids)} videos")
                return [read_video(v, found.get(v)) for v in video_ids]
            if resp.status_code not in (400, 403, 429):
                raise StopRun(f"YouTube's Data API answered {resp.status_code}")
            logger.warning("A YouTube key was refused ({}); {} left", resp.status_code, len(self.keys) - 1)
            self.keys.pop(0)
        raise StopRun("no YouTube key left that answers")


def pick_copy(video_id: str, duration: int | None, item: Mapping[str, Any]) -> str | None:
    """The address of an archive.org item's MP4, when it is the whole of this YouTube video; None otherwise."""
    meta = item.get("metadata") or {}
    if duration is None or item.get("is_dark") or meta.get("access-restricted-item") or meta.get("youtube-id") != video_id:
        return None
    fits: list[tuple[int, str]] = []
    for f in item.get("files") or []:
        try:
            length, size = float(f.get("length") or 0), int(f.get("size") or 0)
        except ValueError:
            continue
        if f.get("name", "").lower().endswith(".mp4") and size > 0 and abs(length - duration) <= MAX_LENGTH_GAP_S:
            fits.append((size, f["name"]))
    if not fits:
        return None
    return f"https://archive.org/download/{quote(meta['identifier'], safe='')}/{quote(min(fits)[1])}"  # the lightest


class Archive:
    """archive.org's search and item records, one request at a time."""

    def __init__(self, client: httpx.Client, min_interval: float = ARCHIVE_INTERVAL) -> None:
        self.client, self.min_interval = client, min_interval

    def _get(self, url: str, **params: Any) -> dict[str, Any]:
        time.sleep(self.min_interval)
        resp = self.client.get(url, params=params or None)
        if resp.status_code != 200:
            raise StopRun(f"archive.org answered {resp.status_code}")
        return resp.json()

    def copies(self, rows: Sequence[dict[str, Any]]) -> None:
        """Put the copy's address on each of these blocked rows that has one."""
        by_id = {r["video_id"]: r for r in rows}
        query = "youtube-id:(" + " OR ".join(f'"{v}"' for v in by_id) + ")"
        found = self._get(ARCHIVE_SEARCH_URL, **{"q": query, "fl[]": ["identifier", "youtube-id"], "rows": 200, "output": "json"})
        for doc in found["response"]["docs"]:
            row = by_id.get(str(doc.get("youtube-id")))  # the search ignores capitals; a video id doesn't
            if row and not row["archive_url"]:
                item = self._get(ARCHIVE_ITEM_URL.format(identifier=quote(doc["identifier"], safe="")))
                row["archive_url"] = pick_copy(row["video_id"], row["duration_seconds"], item)


def select_sql(limit: int, *, recheck_days: int = RECHECK_DAYS) -> tuple[str, list[Any]]:
    """Videos never asked about, newest meeting first, then the oldest answers past ``recheck_days``.

    A blocked video has left ``public.reel`` or plays from archive.org there, so it is taken from the answers themselves.
    """
    sql = f"""
        SELECT v.video_id
        FROM (
            SELECT video_id, max(meeting_date) AS newest FROM public.reel WHERE player = 'youtube' GROUP BY video_id
            UNION
            SELECT b.video_id, NULL::date FROM {TABLE} b
            WHERE NOT b.embeddable
              AND NOT EXISTS (SELECT 1 FROM public.reel r WHERE r.video_id = b.video_id AND r.player = 'youtube')
        ) v
        LEFT JOIN {TABLE} c ON c.video_id = v.video_id
        WHERE c.video_id IS NULL OR c.checked_at < now() - make_interval(days => %s)
        ORDER BY c.checked_at NULLS FIRST, v.newest DESC NULLS LAST, v.video_id
        LIMIT %s
    """
    return sql, [recheck_days, limit]


def run_check(video_ids: Sequence[str], *, youtube: YouTube, archive: Archive, save: Any = None) -> dict[str, Any]:
    """Ask about every video, then look for copies of the blocked ones. A blocked row is saved once its copy was looked for."""
    blocked: list[dict[str, Any]] = []
    checked = 0
    stopped: str | None = None
    try:
        for i in range(0, len(video_ids), BATCH):
            for row in youtube.ask(video_ids[i : i + BATCH]):
                checked += 1
                if not row["embeddable"]:
                    blocked.append(row)
                elif save:
                    save(row)
    except (StopRun, httpx.HTTPError) as exc:
        stopped = str(exc) if isinstance(exc, StopRun) else type(exc).__name__
    try:
        for i in range(0, len(blocked), ARCHIVE_BATCH):
            batch = blocked[i : i + ARCHIVE_BATCH]
            archive.copies(batch)
            for row in batch:
                if save:
                    save(row)
    except (StopRun, httpx.HTTPError) as exc:
        # These rows aren't saved: "no copy" would be a guess, and the next run asks again.
        stopped = str(exc) if isinstance(exc, StopRun) else type(exc).__name__
    return {"checked": checked, "blocked": blocked, "stopped": stopped}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Find Reels videos YouTube won't play on other sites (#6010).")
    p.add_argument("--video-id", action="append", default=[], help="specific YouTube video_id(s) to check")
    p.add_argument("--limit", type=int, default=20_000, help="most videos to ask about")
    p.add_argument("--recheck-days", type=int, default=RECHECK_DAYS, help="ask again about a video whose answer is older")
    p.add_argument("--dry-run", action="store_true", help="ask, and write nothing")
    p.add_argument("--dsn", "--database-url", dest="dsn", default="")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    keys = [os.environ[k] for k in KEY_NAMES if os.environ.get(k)]
    if not keys:
        raise SystemExit("Set YOUTUBE_API_KEY")
    video_ids: list[str] = list(args.video_id)
    dsn = args.dsn or os.environ.get("NEON_DATABASE_URL_DEV") or os.environ.get("DATABASE_URL") or ""
    needs_db = not (video_ids and args.dry_run)
    if needs_db and not dsn:
        raise SystemExit("Set a database (--dsn or NEON_DATABASE_URL_DEV), or give --video-id with --dry-run")
    conn = psycopg2.connect(dsn) if needs_db else None
    try:
        if conn is not None:
            conn.autocommit = True  # no lock on public.reel while we wait for an answer
            with conn.cursor() as cur:
                if not args.dry_run:
                    cur.execute(CREATE_SQL)
                if not video_ids:
                    cur.execute("SELECT to_regclass(%s)", [TABLE])
                    if cur.fetchone()[0] is None:
                        raise SystemExit(f"{TABLE} doesn't exist yet: give --video-id, or run without --dry-run")
                    cur.execute(*select_sql(args.limit, recheck_days=args.recheck_days))
                    video_ids = [r[0] for r in cur.fetchall()]

        def _save(row: dict[str, Any]) -> None:
            with conn.cursor() as cur:  # type: ignore[union-attr]
                cur.execute(UPSERT_SQL, row)

        agent = {"User-Agent": USER_AGENT}
        with (
            httpx.Client(headers=agent, timeout=30) as yt,
            httpx.Client(headers=agent, timeout=40, follow_redirects=True, transport=public_dns_transport()) as ia,
        ):
            out = run_check(
                video_ids, youtube=YouTube(yt, keys), archive=Archive(ia), save=None if args.dry_run else _save
            )
    finally:
        if conn is not None:
            conn.close()
    for row in out["blocked"]:
        logger.info("{} ({}): {}", row["video_id"], row["reason"], row["archive_url"] or "no copy")
    copies = sum(1 for r in out["blocked"] if r["archive_url"])
    logger.success("Asked about {:,} videos: {:,} can't be embedded, {:,} of them have a copy", out["checked"], len(out["blocked"]), copies)
    if out["stopped"]:
        logger.error("Stopped early: {}", out["stopped"])
    return 1 if out["stopped"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
