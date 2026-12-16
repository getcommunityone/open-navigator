"""Flag channels whose public RSS upload is newer than bronze (#2682).

``python -m scrapers.youtube.channel_freshness --states AL``

One RSS request at a time, through the VPN, identified as ``open-navigator``.
Exits 1 when any channel is behind, 0 when none are, 5 when the VPN is down, and 6 when
YouTube refuses (403 or 429): the run stops at once rather than asking for the next channel.
"""

from __future__ import annotations

import argparse
import functools
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from loguru import logger

# Default STATES in packages/scrapers/scripts/youtube_run_priority_states_last_n.sh.
DEFAULT_FRESHNESS_STATES = ("AL", "FL", "GA", "IN", "MA", "MT", "WA", "WI")

NEWEST_PUBLISHED_SQL = """
SELECT jurisdiction_id, channel_id, state_code, MAX(published_at) AS newest_published
FROM bronze.bronze_event_youtube
WHERE datasource = 'youtube'
  AND channel_id IS NOT NULL
  AND video_url IS NOT NULL
  AND state_code = ANY(%s)
GROUP BY jurisdiction_id, channel_id, state_code
ORDER BY state_code, jurisdiction_id, channel_id
"""

REQUEST_GAP_SECONDS = 2.0
REFUSED_EXIT_CODE = 6


@dataclass(frozen=True)
class ChannelRow:
    jurisdiction_id: str
    channel_id: str
    state_code: str
    newest_published: date | None


@dataclass(frozen=True)
class BehindChannel:
    jurisdiction_id: str
    channel_id: str
    state_code: str
    bronze_published: date | None
    rss_published: date


def as_date(value: datetime | date | str | None) -> date | None:
    """Calendar date of a publish time, or None."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    return date.fromisoformat(text[:10])


def channels_behind(
    rows: Sequence[ChannelRow],
    rss_published: Mapping[str, date | None],
) -> list[BehindChannel]:
    """Channels whose RSS newest upload is after the newest ``published_at`` in bronze.

    A feed that did not answer is not flagged. A channel with no stored publish time is
    behind when the feed has a date: nothing on record matches that upload.
    """
    behind: list[BehindChannel] = []
    for row in rows:
        rss = rss_published.get(row.channel_id)
        if rss is None:
            continue
        if row.newest_published is None or rss > row.newest_published:
            behind.append(
                BehindChannel(
                    jurisdiction_id=row.jurisdiction_id,
                    channel_id=row.channel_id,
                    state_code=row.state_code,
                    bronze_published=row.newest_published,
                    rss_published=rss,
                )
            )
    return behind


def check_channels(
    rows: Sequence[ChannelRow],
    fetch_rss_date: Callable[[str], str | None],
    *,
    gap_seconds: float = REQUEST_GAP_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> list[BehindChannel]:
    """One RSS read per channel id, ``gap_seconds`` apart.

    ``fetch_rss_date`` returns ``YYYY-MM-DD`` or None. It is called with the channel id only.
    """
    order: list[str] = []
    seen: set[str] = set()
    for row in rows:
        if row.channel_id not in seen:
            seen.add(row.channel_id)
            order.append(row.channel_id)
    rss: dict[str, date | None] = {}
    for index, channel_id in enumerate(order):
        if index and gap_seconds > 0:
            sleep(gap_seconds)
        rss[channel_id] = as_date(fetch_rss_date(channel_id))
    return channels_behind(rows, rss)


def format_behind(row: BehindChannel) -> str:
    bronze = row.bronze_published.isoformat() if row.bronze_published else "-"
    return (
        f"{row.state_code}\t{row.jurisdiction_id}\t{row.channel_id}\t"
        f"{bronze}\t{row.rss_published.isoformat()}"
    )


def load_channel_rows(states: Sequence[str]) -> list[ChannelRow]:
    """Newest ``published_at`` per channel in ``states``, from bronze. Read-only."""
    import psycopg2

    from scrapers.youtube.load_youtube_events_to_postgres import (
        resolve_loader_database_url,
    )

    conn = psycopg2.connect(resolve_loader_database_url())
    try:
        cur = conn.cursor()
        try:
            cur.execute(NEWEST_PUBLISHED_SQL, (list(states),))
            return [
                ChannelRow(
                    jurisdiction_id=str(jurisdiction_id),
                    channel_id=str(channel_id),
                    state_code=str(state_code),
                    newest_published=as_date(newest),
                )
                for jurisdiction_id, channel_id, state_code, newest in cur.fetchall()
            ]
        finally:
            cur.close()
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    """Print channels that are behind and return 1 when the list is not empty."""
    from scrapers.youtube.vpn_guard import VPN_EXIT_CODE, VpnRequiredError
    from scrapers.youtube.youtube_channel_page import (
        FeedRefused,
        fetch_latest_upload_date_from_rss,
    )

    parser = argparse.ArgumentParser(
        description=(
            "Flag channels whose public RSS upload is newer than the newest video in bronze."
        )
    )
    parser.add_argument(
        "--states",
        default=",".join(DEFAULT_FRESHNESS_STATES),
        help="Comma-separated state codes (default: the priority-state catalog).",
    )
    parser.add_argument(
        "--gap-seconds",
        type=float,
        default=REQUEST_GAP_SECONDS,
        help="Seconds between RSS requests (default 2).",
    )
    args = parser.parse_args(argv)
    states = [part.strip().upper() for part in args.states.split(",") if part.strip()]
    if not states:
        logger.error("No state codes given")
        return 2
    rows = load_channel_rows(states)
    try:
        behind = check_channels(
            rows,
            functools.partial(fetch_latest_upload_date_from_rss, raise_on_refusal=True),
            gap_seconds=args.gap_seconds,
        )
    except VpnRequiredError as exc:
        logger.error("{}", exc)
        return VPN_EXIT_CODE
    except FeedRefused as exc:
        logger.error("{}: stopped. Try again later.", exc)
        return REFUSED_EXIT_CODE
    print("state_code\tjurisdiction_id\tchannel_id\tbronze_published\trss_published")
    for row in behind:
        print(format_behind(row))
    if behind:
        logger.warning(
            "{} channel row(s) have a newer RSS upload than bronze", len(behind)
        )
        return 1
    logger.info("No channel in {} is behind its RSS feed", ",".join(states))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
