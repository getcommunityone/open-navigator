"""Collect daily YouTube video stats snapshots, privacy-safe comment timestamps and most-replayed moments.

Three signals for detecting viral government meeting videos (#1887):
1. ``snapshot-views``: Daily snapshot of ``view_count``, ``like_count``, and
   ``comment_count`` from the YouTube Data API ``videos.list(part=statistics)``
   (50 videos per quota unit) into ``bronze.bronze_youtube_video_stats_snapshot``.
2. ``fetch-timestamps``: Extracts ``H:MM:SS`` / ``M:SS`` timestamps from
   ``commentThreads.list`` in memory and persists **only** aggregated
   ``(video_id, timestamp_seconds, timestamp_label, mention_count)`` into
   ``bronze.bronze_youtube_comment_timestamp``. Commenter names, channel IDs,
   comment IDs, and comment text are **never** stored (privacy rule).
3. ``fetch-peaks``: YouTube's own "most replayed" graph, read with ``yt-dlp`` into
   ``bronze.bronze_youtube_most_replayed``, with its peak moments ranked (#5924).

Example::

    python -m scrapers.youtube.viral_signals snapshot-views --bootstrap-from-bronze --limit 500
    python -m scrapers.youtube.viral_signals fetch-timestamps --min-z-score 2.0 --limit 50
    python -m scrapers.youtube.viral_signals fetch-peaks --video-ids https://youtu.be/l17UIwAFOyk
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import psycopg2
from core_lib.db.target_url import resolve_target_database_url
from dotenv import load_dotenv
from loguru import logger

from scrapers.youtube.vpn_guard import exit_if_vpn_off, require_vpn

_TIMESTAMP_RE = re.compile(r"(?<!\d)(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?!\d)")

_DDL_SNAPSHOT = """
CREATE TABLE IF NOT EXISTS bronze.bronze_youtube_video_stats_snapshot (
    video_id VARCHAR(32) NOT NULL,
    snapshot_date DATE NOT NULL,
    view_count BIGINT,
    like_count BIGINT,
    comment_count BIGINT,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (video_id, snapshot_date)
);
"""

_DDL_TIMESTAMP = """
CREATE TABLE IF NOT EXISTS bronze.bronze_youtube_comment_timestamp (
    video_id VARCHAR(32) NOT NULL,
    timestamp_seconds INTEGER NOT NULL,
    timestamp_label VARCHAR(16) NOT NULL,
    mention_count INTEGER NOT NULL,
    snapshot_date DATE NOT NULL,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (video_id, timestamp_seconds)
);
"""

_DDL_MOST_REPLAYED = """
CREATE TABLE IF NOT EXISTS bronze.bronze_youtube_most_replayed (
    video_id VARCHAR(32) NOT NULL,
    start_seconds NUMERIC NOT NULL,
    end_seconds NUMERIC NOT NULL,
    intensity NUMERIC NOT NULL,
    peak_rank INTEGER,
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (video_id, start_seconds)
);
CREATE TABLE IF NOT EXISTS bronze.bronze_youtube_most_replayed_check (
    video_id VARCHAR(32) PRIMARY KEY,
    point_count INTEGER NOT NULL,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""

_VIDEO_ID_RE = re.compile(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})")
# A peak's stretch runs while the graph stays within this share of its top.
_PEAK_SHARE = 0.9
MAX_PEAKS = 5

# (start_seconds, end_seconds, intensity 0 to 1)
ReplayPoint = tuple[float, float, float]


def ensure_bronze_tables(conn: Any) -> None:
    """Create the viral signal bronze tables if they do not exist."""
    with conn.cursor() as cur:
        cur.execute("CREATE SCHEMA IF NOT EXISTS bronze;")
        cur.execute(_DDL_SNAPSHOT)
        cur.execute(_DDL_TIMESTAMP)
        cur.execute(_DDL_MOST_REPLAYED)
    conn.commit()


def format_timestamp_label(seconds: int) -> str:
    """Format non-negative integer seconds as ``H:MM:SS`` or ``M:SS``."""
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def extract_timestamps_from_text(
    text: str,
    *,
    max_seconds: int | None = None,
) -> list[int]:
    """Extract unique valid video timestamps (in seconds) from a comment string.

    Ignores ``0:00``, invalid ``MM``/``SS`` (>= 60), and timestamps beyond
    ``max_seconds`` when video duration is known.
    """
    if not text:
        return []
    seen: set[int] = set()
    ordered: list[int] = []
    for h_str, m_str, s_str in _TIMESTAMP_RE.findall(text):
        h = int(h_str) if h_str else 0
        m = int(m_str)
        s = int(s_str)
        if s >= 60 or m >= 60:
            continue
        total = h * 3600 + m * 60 + s
        if total <= 0:
            continue
        if max_seconds is not None and total > max_seconds:
            continue
        if total not in seen:
            seen.add(total)
            ordered.append(total)
    return ordered


def _api_get(path: str, params: dict[str, str]) -> dict[str, Any]:
    url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)


def fetch_video_statistics_batch(
    api_key: str,
    video_ids: list[str],
    *,
    api_get: Callable[[str, dict[str, str]], dict[str, Any]] = _api_get,
) -> list[dict[str, Any]]:
    """Fetch view, like, and comment counts for up to 50 video IDs per API call."""
    results: list[dict[str, Any]] = []
    for i in range(0, len(video_ids), 50):
        chunk = [v for v in video_ids[i : i + 50] if v]
        if not chunk:
            continue
        data = api_get(
            "videos",
            {
                "part": "statistics",
                "id": ",".join(chunk),
                "key": api_key,
            },
        )
        for item in data.get("items", []):
            vid = item.get("id")
            stats = item.get("statistics") or {}
            if not vid:
                continue
            results.append(
                {
                    "video_id": vid,
                    "view_count": int(stats["viewCount"]) if "viewCount" in stats else None,
                    "like_count": int(stats["likeCount"]) if "likeCount" in stats else None,
                    "comment_count": int(stats["commentCount"]) if "commentCount" in stats else None,
                }
            )
    return results


def fetch_comment_timestamps_for_video(
    api_key: str,
    video_id: str,
    *,
    max_seconds: int | None = None,
    max_pages: int = 5,
    api_get: Callable[[str, dict[str, str]], dict[str, Any]] = _api_get,
) -> dict[int, int]:
    """Fetch top comments and return ONLY ``{timestamp_seconds: mention_count}``.

    Never returns or retains commenter names, channel IDs, or comment text.
    """
    counts: Counter[int] = Counter()
    token: str | None = None
    for _ in range(max_pages):
        params: dict[str, str] = {
            "part": "snippet",
            "videoId": video_id,
            "maxResults": "100",
            "order": "relevance",
            "textFormat": "plainText",
            "key": api_key,
        }
        if token:
            params["pageToken"] = token
        try:
            data = api_get("commentThreads", params)
        except urllib.error.HTTPError as err:
            if err.code in (403, 404):
                logger.info("Comments unavailable for {} (HTTP {}); skipping", video_id, err.code)
                break
            raise
        for item in data.get("items", []):
            top = (item.get("snippet") or {}).get("topLevelComment") or {}
            snip = top.get("snippet") or {}
            text = snip.get("textOriginal") or snip.get("textDisplay") or ""
            for ts in extract_timestamps_from_text(text, max_seconds=max_seconds):
                counts[ts] += 1
        token = data.get("nextPageToken")
        if not token:
            break
    return dict(counts)


def bootstrap_snapshots_from_bronze(conn: Any, snapshot_date: date) -> int:
    """Seed initial daily snapshots from existing ``bronze.bronze_event_youtube`` view counts."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bronze.bronze_youtube_video_stats_snapshot (
                video_id, snapshot_date, view_count, like_count, comment_count, captured_at
            )
            SELECT DISTINCT ON (video_id)
                video_id,
                COALESCE(last_updated::date, %s) AS snapshot_date,
                view_count,
                like_count,
                NULL::bigint AS comment_count,
                COALESCE(last_updated, NOW()) AS captured_at
            FROM bronze.bronze_event_youtube
            WHERE video_id IS NOT NULL
              AND view_count IS NOT NULL
            ORDER BY video_id, last_updated DESC NULLS LAST
            ON CONFLICT (video_id, snapshot_date) DO NOTHING;
            """,
            (snapshot_date,),
        )
        inserted = cur.rowcount or 0
    conn.commit()
    return inserted


def upsert_snapshots(conn: Any, rows: list[dict[str, Any]], snapshot_date: date) -> int:
    """Upsert daily video statistics snapshots."""
    if not rows:
        return 0
    with conn.cursor() as cur:
        for r in rows:
            cur.execute(
                """
                INSERT INTO bronze.bronze_youtube_video_stats_snapshot (
                    video_id, snapshot_date, view_count, like_count, comment_count, captured_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW())
                ON CONFLICT (video_id, snapshot_date) DO UPDATE SET
                    view_count = EXCLUDED.view_count,
                    like_count = EXCLUDED.like_count,
                    comment_count = EXCLUDED.comment_count,
                    captured_at = NOW();
                """,
                (
                    r["video_id"],
                    snapshot_date,
                    r.get("view_count"),
                    r.get("like_count"),
                    r.get("comment_count"),
                ),
            )
    conn.commit()
    return len(rows)


def upsert_comment_timestamps(
    conn: Any,
    video_id: str,
    counts: dict[int, int],
    snapshot_date: date,
) -> int:
    """Replace aggregated timestamp counts for a video (privacy-safe: counts only)."""
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM bronze.bronze_youtube_comment_timestamp WHERE video_id = %s;",
            (video_id,),
        )
        for ts_sec, n in sorted(counts.items()):
            cur.execute(
                """
                INSERT INTO bronze.bronze_youtube_comment_timestamp (
                    video_id, timestamp_seconds, timestamp_label, mention_count, snapshot_date, captured_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW());
                """,
                (video_id, ts_sec, format_timestamp_label(ts_sec), n, snapshot_date),
            )
    conn.commit()
    return len(counts)


def _select_videos_for_snapshot(
    conn: Any,
    *,
    limit: int,
    recent_days: int | None,
    video_ids: list[str] | None,
) -> list[str]:
    if video_ids:
        return video_ids[:limit]
    with conn.cursor() as cur:
        if recent_days is not None:
            cur.execute(
                """
                SELECT DISTINCT video_id
                FROM bronze.bronze_event_youtube
                WHERE video_id IS NOT NULL
                  AND published_at >= NOW() - (%s || ' days')::interval
                ORDER BY video_id
                LIMIT %s;
                """,
                (recent_days, limit),
            )
        else:
            cur.execute(
                """
                SELECT video_id
                FROM bronze.bronze_event_youtube
                WHERE video_id IS NOT NULL
                ORDER BY published_at DESC NULLS LAST, view_count DESC NULLS LAST
                LIMIT %s;
                """,
                (limit,),
            )
        return [r[0] for r in cur.fetchall()]


def _select_videos_for_timestamps(
    conn: Any,
    *,
    limit: int,
    min_z_score: float,
    video_ids: list[str] | None,
) -> list[tuple[str, int | None]]:
    if video_ids:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT video_id, MAX(duration_minutes)
                FROM bronze.bronze_event_youtube
                WHERE video_id = ANY(%s)
                GROUP BY video_id;
                """,
                (video_ids,),
            )
            found = {r[0]: (r[1] * 60 + 60 if r[1] else None) for r in cur.fetchall()}
        return [(v, found.get(v)) for v in video_ids[:limit]]

    with conn.cursor() as cur:
        cur.execute(
            """
            WITH ch AS (
                SELECT channel_id, AVG(view_count) AS mean_v, STDDEV_SAMP(view_count) AS std_v
                FROM bronze.bronze_event_youtube
                WHERE view_count IS NOT NULL AND channel_id IS NOT NULL
                GROUP BY channel_id
                HAVING COUNT(*) >= 5 AND STDDEV_SAMP(view_count) > 0
            )
            SELECT y.video_id,
                   CASE WHEN y.duration_minutes IS NOT NULL THEN y.duration_minutes * 60 + 60 END AS max_sec
            FROM bronze.bronze_event_youtube y
            JOIN ch ON ch.channel_id = y.channel_id
            WHERE y.view_count >= 500
              AND (y.view_count - ch.mean_v) / ch.std_v >= %s
            ORDER BY (y.view_count - ch.mean_v) / ch.std_v DESC
            LIMIT %s;
            """,
            (min_z_score, limit),
        )
        return [(r[0], r[1]) for r in cur.fetchall()]


def video_id_of(value: str) -> str:
    """The video id in a YouTube link, or the value itself when it is an id already."""
    found = _VIDEO_ID_RE.search(value)
    return found.group(1) if found else value.strip()


def replay_peaks(points: list[ReplayPoint], *, max_peaks: int = MAX_PEAKS) -> list[ReplayPoint]:
    """The most replayed stretches, highest first, as ``(start, end, top intensity)``.

    Taken one at a time: the highest point left, widened while its neighbours stay near its top. The points a stretch
    slopes down through belong to it, so its shoulder is not a second peak. The graph's opening slope is left out, since
    every view starts there. A stretch must stand above the graph's average.
    """
    if not points:
        return []
    pts = sorted(points)
    height = [p[2] for p in pts]
    average = sum(height) / len(height)
    used = [False] * len(pts)

    def claim(top: int) -> tuple[int, int]:
        ends = []
        for step in (-1, 1):
            edge = at = top
            while 0 <= at + step < len(pts) and not used[at + step] and height[at + step] <= height[at] + 0.02:
                at += step
                if height[at] >= _PEAK_SHARE * height[top] and abs(edge - at) == 1:
                    edge = at
                used[at] = True
            ends.append(edge)
        used[top] = True
        return ends[0], ends[1]

    if height[0] >= height[min(1, len(pts) - 1)]:
        claim(0)
    peaks: list[ReplayPoint] = []
    while len(peaks) < max_peaks:
        left = [i for i in range(len(pts)) if not used[i] and height[i] > average]
        if not left:
            break
        top = max(left, key=lambda i: height[i])
        lo, hi = claim(top)
        peaks.append((pts[lo][0], pts[hi][1], height[top]))
    return peaks


def _ytdlp_info(video_id: str) -> dict[str, Any]:
    import yt_dlp

    opts: dict[str, Any] = {"quiet": True, "no_warnings": True, "skip_download": True, "ignore_no_formats_error": True}
    require_vpn()
    with yt_dlp.YoutubeDL(opts) as ydl:
        # process=False: no format is chosen, so a video with no playable format still gives its graph.
        return ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False, process=False) or {}


def fetch_replay_points(
    video_id: str, *, extract: Callable[[str], dict[str, Any]] = _ytdlp_info
) -> list[ReplayPoint]:
    """YouTube's most-replayed graph for a video; empty when it shows none (too few views)."""
    return [
        (float(p["start_time"]), float(p["end_time"]), float(p["value"])) for p in extract(video_id).get("heatmap") or []
    ]


def upsert_replay_points(conn: Any, video_id: str, points: list[ReplayPoint]) -> list[ReplayPoint]:
    """Replace a video's graph and note that it was read; returns its peaks."""
    peaks = replay_peaks(points)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM bronze.bronze_youtube_most_replayed WHERE video_id = %s;", (video_id,))
        for start, end, intensity in points:
            rank = next((i for i, (lo, hi, _) in enumerate(peaks, 1) if lo <= start and end <= hi), None)
            cur.execute(
                """
                INSERT INTO bronze.bronze_youtube_most_replayed (
                    video_id, start_seconds, end_seconds, intensity, peak_rank, captured_at
                )
                VALUES (%s, %s, %s, %s, %s, NOW());
                """,
                (video_id, start, end, intensity, rank),
            )
        cur.execute(
            """
            INSERT INTO bronze.bronze_youtube_most_replayed_check (video_id, point_count, checked_at)
            VALUES (%s, %s, NOW())
            ON CONFLICT (video_id) DO UPDATE SET point_count = EXCLUDED.point_count, checked_at = NOW();
            """,
            (video_id, len(points)),
        )
    conn.commit()
    return peaks


def _without_replay_check(conn: Any, video_ids: list[str]) -> list[str]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT video_id FROM bronze.bronze_youtube_most_replayed_check WHERE video_id = ANY(%s);", (video_ids,)
        )
        read = {r[0] for r in cur.fetchall()}
    return [v for v in video_ids if v not in read]


def collect_peaks(
    conn: Any,
    video_ids: list[str],
    *,
    delay: float,
    extract: Callable[[str], dict[str, Any]] = _ytdlp_info,
    sleep: Callable[[float], None] = time.sleep,
) -> int:
    """Read and store each video's graph, stopping at the first block. Returns how many videos were read."""
    from scrapers.youtube.continuous import is_block_error
    from scrapers.youtube.vpn_guard import VpnRequiredError

    read = 0
    for i, vid in enumerate(video_ids):
        if i:
            sleep(delay)
        try:
            points = fetch_replay_points(vid, extract=extract)
        except VpnRequiredError:
            raise
        except Exception as exc:  # noqa: BLE001 - yt-dlp raises many types; a block ends the run, the rest skip a video
            if is_block_error(exc):
                logger.warning("YouTube refused at {}; stopping after {:,} videos: {}", vid, read, exc)
                break
            logger.warning("No graph read for {}: {}", vid, exc)
            continue
        peaks = upsert_replay_points(conn, vid, points)
        read += 1
        moments = ", ".join(
            f"{format_timestamp_label(int(lo))}-{format_timestamp_label(int(hi))} ({top:.2f})" for lo, hi, top in peaks
        )
        logger.info("https://www.youtube.com/watch?v={}: {}", vid, moments or "YouTube shows no graph")
    return read


@exit_if_vpn_off
def main(argv: list[str] | None = None) -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="YouTube viral signals collector")
    sub = parser.add_subparsers(dest="command", required=True)

    p_snap = sub.add_parser("snapshot-views", help="Snapshot daily video view/like/comment counts")
    p_snap.add_argument("--limit", type=int, default=500, help="Max videos to query via API")
    p_snap.add_argument("--recent-days", type=int, default=None, help="Only videos published in last N days")
    p_snap.add_argument("--video-ids", nargs="*", default=None, help="Explicit video IDs")
    p_snap.add_argument(
        "--bootstrap-from-bronze",
        action="store_true",
        help="Seed baseline snapshots from existing bronze_event_youtube view_count",
    )

    p_ts = sub.add_parser("fetch-timestamps", help="Extract privacy-safe comment timestamps")
    p_ts.add_argument("--limit", type=int, default=50, help="Max candidate videos to scan")
    p_ts.add_argument("--min-z-score", type=float, default=2.0, help="Minimum channel view z-score")
    p_ts.add_argument("--max-pages", type=int, default=5, help="Max comment pages (100/page) per video")
    p_ts.add_argument("--video-ids", nargs="*", default=None, help="Explicit video IDs")

    p_pk = sub.add_parser("fetch-peaks", help="Read YouTube's most-replayed graph and rank its peak moments")
    p_pk.add_argument("--limit", type=int, default=50, help="Max videos to read")
    p_pk.add_argument("--min-z-score", type=float, default=2.0, help="Minimum channel view z-score")
    p_pk.add_argument("--delay", type=float, default=10.0, help="Seconds between videos")
    p_pk.add_argument("--video-ids", nargs="*", default=None, help="Explicit video IDs or links (read again if held)")

    args = parser.parse_args(argv)
    db_url = (
        os.getenv("LOCAL_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or resolve_target_database_url()
    )
    today = datetime.now(UTC).date()

    conn = psycopg2.connect(db_url)
    try:
        ensure_bronze_tables(conn)

        if args.command == "snapshot-views":
            if args.bootstrap_from_bronze:
                seeded = bootstrap_snapshots_from_bronze(conn, today)
                logger.info("Bootstrapped {:,} baseline snapshots from bronze_event_youtube", seeded)
            api_key = os.getenv("YOUTUBE_API_KEY")
            if not api_key:
                logger.warning("YOUTUBE_API_KEY not set; skipping live YouTube API snapshot")
                return 0
            vids = _select_videos_for_snapshot(
                conn,
                limit=args.limit,
                recent_days=args.recent_days,
                video_ids=args.video_ids,
            )
            rows = fetch_video_statistics_batch(api_key, vids)
            written = upsert_snapshots(conn, rows, today)
            logger.success("Snapshotted {:,} videos for {}", written, today.isoformat())
            return 0

        if args.command == "fetch-peaks":
            if args.video_ids:
                vids = [video_id_of(v) for v in args.video_ids]
            else:
                # Every candidate, so ones read before don't use up the limit.
                found = _select_videos_for_timestamps(
                    conn, limit=100_000, min_z_score=args.min_z_score, video_ids=None
                )
                vids = _without_replay_check(conn, [v for v, _ in found])
            read = collect_peaks(conn, vids[: args.limit], delay=args.delay)
            logger.success("Read the most-replayed graph of {:,} videos", read)
            return 0

        if args.command == "fetch-timestamps":
            api_key = os.getenv("YOUTUBE_API_KEY")
            if not api_key:
                logger.error("YOUTUBE_API_KEY is required for fetch-timestamps")
                return 1
            targets = _select_videos_for_timestamps(
                conn,
                limit=args.limit,
                min_z_score=args.min_z_score,
                video_ids=args.video_ids,
            )
            total_ts = 0
            for vid, max_sec in targets:
                counts = fetch_comment_timestamps_for_video(
                    api_key,
                    vid,
                    max_seconds=max_sec,
                    max_pages=args.max_pages,
                )
                total_ts += upsert_comment_timestamps(conn, vid, counts, today)
            logger.success(
                "Stored {:,} aggregated timestamp buckets across {:,} videos",
                total_ts,
                len(targets),
            )
            return 0
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
