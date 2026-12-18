"""Detect government YouTube catalog month counts that went down (#4332).

Compares each government channel's per-month video counts in
``bronze.bronze_event_youtube`` to the previous nightly snapshot under
``data/cache/youtube_catalog_month_counts.json``. A past month whose count fell
is reported (channel id, month, was → now). The current calendar month is ignored
(it may still be filling).

Usage::

    python -m scrapers.youtube.check_channel_catalog_months            # report; update snapshot
    python -m scrapers.youtube.check_channel_catalog_months --dry-run  # report only
    python -m scrapers.youtube.check_channel_catalog_months --fail     # exit 1 when any drop

Nightly crawl: run after the YouTube catalog step; a drop names the channel and month.
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional, Sequence

from loguru import logger

SNAPSHOT_NAME = "youtube_catalog_month_counts.json"


@dataclass(frozen=True)
class MonthCount:
    channel_id: str
    calendar_month: str  # YYYY-MM
    video_count: int
    channel_title: Optional[str] = None
    state_code: Optional[str] = None


@dataclass(frozen=True)
class Drop:
    channel_id: str
    calendar_month: str
    was: int
    now: int
    channel_title: Optional[str] = None
    state_code: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "channel_id": self.channel_id,
            "calendar_month": self.calendar_month,
            "was": self.was,
            "now": self.now,
            "channel_title": self.channel_title,
            "state_code": self.state_code,
        }


def cache_dir() -> Path:
    # .../packages/scrapers/src/scrapers/youtube/this.py → repo root is parents[6]
    root = Path(os.getenv("OPEN_NAVIGATOR_ROOT") or Path(__file__).resolve().parents[6])
    return root / "data" / "cache"


def snapshot_path(out_dir: Optional[Path] = None) -> Path:
    return (out_dir or cache_dir()) / SNAPSHOT_NAME


def current_month_label(today: Optional[date] = None) -> str:
    d = today or date.today()
    return f"{d.year:04d}-{d.month:02d}"


def load_snapshot(path: Path) -> dict[str, dict[str, int]]:
    """``{channel_id: {YYYY-MM: count}}``."""
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text())
    channels = raw.get("channels") if isinstance(raw, dict) else None
    if not isinstance(channels, dict):
        return {}
    out: dict[str, dict[str, int]] = {}
    for channel_id, months in channels.items():
        if not isinstance(months, dict):
            continue
        out[str(channel_id)] = {
            str(month): int(count)
            for month, count in months.items()
            if isinstance(count, (int, float))
        }
    return out


def save_snapshot(path: Path, counts: Sequence[MonthCount], *, previous: dict[str, dict[str, int]]) -> None:
    """Write the new snapshot.

    Merges current counts onto the previous map so a vanished month (absent from
    the GROUP BY result) keeps its last non-zero count and the next night still
    alerts until the catalog is refilled or an operator edits the JSON.
    """
    merged: dict[str, dict[str, int]] = {cid: dict(months) for cid, months in previous.items()}
    for row in counts:
        merged.setdefault(row.channel_id, {})[row.calendar_month] = row.video_count
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "channels": merged,
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def find_drops(
    current: Sequence[MonthCount],
    previous: dict[str, dict[str, int]],
    *,
    today: Optional[date] = None,
) -> list[Drop]:
    """Past months whose stored count fell since the last snapshot."""
    skip = current_month_label(today)
    now_by_channel: dict[str, dict[str, MonthCount]] = {}
    for row in current:
        now_by_channel.setdefault(row.channel_id, {})[row.calendar_month] = row

    drops: list[Drop] = []
    for channel_id, months in previous.items():
        for month, was in months.items():
            if month >= skip or was <= 0:
                continue
            row = now_by_channel.get(channel_id, {}).get(month)
            now = row.video_count if row else 0
            if now < was:
                drops.append(
                    Drop(
                        channel_id=channel_id,
                        calendar_month=month,
                        was=was,
                        now=now,
                        channel_title=row.channel_title if row else None,
                        state_code=row.state_code if row else None,
                    )
                )
    drops.sort(key=lambda d: (d.channel_id, d.calendar_month))
    return drops


_MONTHLY_SQL = """
WITH government_channels AS (
    SELECT channel_id, channel_title, state_code
    FROM public.events_channels_search
    WHERE coalesce(is_government, false)
      AND channel_id IS NOT NULL
)
SELECT
    y.channel_id,
    to_char(date_trunc('month', coalesce(y.event_date, y.published_at)::timestamp), 'YYYY-MM') AS calendar_month,
    count(*)::integer AS video_count,
    max(g.channel_title) AS channel_title,
    max(g.state_code) AS state_code
FROM bronze.bronze_event_youtube AS y
INNER JOIN government_channels AS g ON g.channel_id = y.channel_id
WHERE coalesce(y.event_date, y.published_at) IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2
"""


def fetch_month_counts(cur: Any) -> list[MonthCount]:
    cur.execute(_MONTHLY_SQL)
    return [
        MonthCount(
            channel_id=str(r[0]),
            calendar_month=str(r[1]),
            video_count=int(r[2]),
            channel_title=r[3],
            state_code=r[4],
        )
        for r in cur.fetchall()
    ]


def warehouse_dsn() -> str:
    for key in ("SURVEY_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL", "NEON_DATABASE_URL_DEV", "DATABASE_URL"):
        value = os.getenv(key)
        if value and value.startswith("postgres"):
            return value
    raise RuntimeError(
        "No database URL configured: set SURVEY_DATABASE_URL, OPEN_NAVIGATOR_DATABASE_URL, or NEON_DATABASE_URL_DEV."
    )


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="report drops without updating the snapshot")
    parser.add_argument("--fail", action="store_true", help="exit 1 when any past-month count went down")
    parser.add_argument("--dsn", help="warehouse DSN (default: local warehouse)")
    parser.add_argument("--out-dir", type=Path, help="directory for the snapshot JSON")
    args = parser.parse_args(argv)

    path = snapshot_path(args.out_dir)
    previous = load_snapshot(path)
    conn = psycopg2.connect(args.dsn or warehouse_dsn())
    try:
        with conn.cursor() as cur:
            current = fetch_month_counts(cur)
    finally:
        conn.close()

    drops = find_drops(current, previous)
    if not previous:
        logger.info("no prior snapshot at {}; writing baseline ({} channel-months)", path, len(current))
    elif not drops:
        logger.success("no government channel lost videos in a past month ({} channel-months)", len(current))
    else:
        logger.error("{} government channel-month(s) lost videos since the last snapshot:", len(drops))
        for drop in drops:
            logger.error(
                "  {} ({}, {}) {}: {} → {}",
                drop.channel_id,
                drop.state_code or "?",
                drop.channel_title or "?",
                drop.calendar_month,
                drop.was,
                drop.now,
            )

    if not args.dry_run:
        save_snapshot(path, current, previous=previous)
        logger.info("wrote snapshot {}", path)

    if args.fail and drops:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
