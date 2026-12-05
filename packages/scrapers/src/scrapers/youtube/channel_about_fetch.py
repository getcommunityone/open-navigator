"""Fetch each linked YouTube channel's own description and website links (#1854).

The wrong-town check (``scrapers.discovery.channel_government_mismatch``) used to
read video titles only, so a channel titled "Covington City Council …" could not be
placed, even though its own page says "News from the City of Covington, WA" and
links covingtonwa.gov. This module stores that text so the check can read it.

Source: YouTube Data API ``channels.list`` (``part=snippet,brandingSettings``), 50
ids per call, 1 quota unit each, so the ~1,350 linked channels cost about 30 units.
The API returns the description verbatim; website links are the URLs written in
it (the About-page link list is not in the API, so links already stored by the
About-page enricher are kept).

Writes, only where the value is missing:
  * ``bronze.bronze_event_youtube.channel_description`` / ``channel_external_links`` /
    ``channel_external_links_fetched_at`` on every video row of the channel;
  * the same columns on an existing ``bronze.bronze_events_channels`` row.
No new channel rows are created, so the channel catalog does not change.

Usage::

    python -m scrapers.youtube.channel_about_fetch            # dry run: counts only
    python -m scrapers.youtube.channel_about_fetch --apply
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Iterable, Sequence
from typing import Any

from loguru import logger

API_URL = "https://www.googleapis.com/youtube/v3/channels"
BATCH = 50
_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(r"(?<![@\w.])((?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:gov|us|org|com|net))\b(/[^\s<>\"')\]]*)?", re.IGNORECASE)

LINKED_CHANNELS_SQL = """
    SELECT channel_id FROM (
        SELECT coalesce(youtube_channel_id, channel_id) AS channel_id,
               bool_or(jurisdiction_id IS NOT NULL) AS linked,
               bool_or(nullif(channel_description, '') IS NOT NULL) AS has_description
        FROM bronze.bronze_event_youtube
        GROUP BY 1
    ) s
    WHERE linked AND NOT has_description AND channel_id LIKE 'UC%%'
"""

VIDEO_ROWS_SQL = """
    UPDATE bronze.bronze_event_youtube
    SET channel_description = coalesce(nullif(channel_description, ''), %(description)s),
        channel_external_links = coalesce(channel_external_links, %(links)s::jsonb),
        channel_external_links_fetched_at = coalesce(channel_external_links_fetched_at, now())
    WHERE coalesce(youtube_channel_id, channel_id) = %(channel_id)s
      AND (nullif(channel_description, '') IS NULL OR channel_external_links IS NULL)
"""

CHANNEL_ROW_SQL = """
    UPDATE bronze.bronze_events_channels
    SET channel_description = coalesce(nullif(channel_description, ''), %(description)s),
        channel_external_links = coalesce(channel_external_links, %(links)s::jsonb),
        channel_external_links_fetched_at = coalesce(channel_external_links_fetched_at, now()),
        last_updated = now()
    WHERE channel_id = %(channel_id)s
      AND (nullif(channel_description, '') IS NULL OR channel_external_links IS NULL)
"""


def links_from_description(description: str) -> list[dict[str, str]]:
    """URLs written in a channel description, in the stored ``[{url, title}]`` shape.

    Full ``http(s)://`` URLs first, then bare domains such as ``covingtonwa.gov``;
    de-duplicated by host + path, trailing punctuation trimmed.
    """
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    text = description or ""
    found = [m.group(0) for m in _URL_RE.finditer(text)]
    rest = _URL_RE.sub(" ", text)
    found += ["https://" + m.group(1) + (m.group(2) or "") for m in _BARE_DOMAIN_RE.finditer(rest)]
    for url in found:
        url = url.rstrip(".,;:!?")
        key = re.sub(r"^https?://(www\.)?", "", url.lower()).rstrip("/")
        if key and key not in seen:
            seen.add(key)
            out.append({"url": url, "title": "from channel description"})
    return out


def parse_channels_response(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """``channels.list`` JSON -> {channel_id: {title, description, links}}."""
    out: dict[str, dict[str, Any]] = {}
    for item in payload.get("items") or []:
        snippet = item.get("snippet") or {}
        branding = (item.get("brandingSettings") or {}).get("channel") or {}
        description = (snippet.get("description") or branding.get("description") or "").strip()
        out[item["id"]] = {
            "title": snippet.get("title"),
            "description": description,
            "links": links_from_description(description),
        }
    return out


def api_keys(env: dict[str, str] | None = None) -> list[str]:
    env = env if env is not None else dict(os.environ)
    names = ["YOUTUBE_API_KEY"] + [f"YOUTUBE_API_KEY_{i}" for i in range(1, 10)]
    keys: list[str] = []
    for n in names:
        k = (env.get(n) or "").strip()
        if k and k not in keys:
            keys.append(k)
    return keys


def fetch(channel_ids: Sequence[str], keys: Sequence[str], *, session: Any = None) -> dict[str, dict[str, Any]]:
    """Fetch channels in batches of 50, moving to the next key on a 403 (quota)."""
    import requests

    http = session or requests.Session()
    http.headers.setdefault("User-Agent", "open-navigator (channel about fetch, #1854)")
    out: dict[str, dict[str, Any]] = {}
    key_i = 0
    for start in range(0, len(channel_ids), BATCH):
        batch = list(channel_ids[start : start + BATCH])
        while True:
            if key_i >= len(keys):
                logger.warning("No YouTube API key left with quota; stopped at {}/{}", start, len(channel_ids))
                return out
            r = http.get(
                API_URL,
                params={"part": "snippet,brandingSettings", "id": ",".join(batch), "maxResults": BATCH, "key": keys[key_i]},
                timeout=30,
            )
            if r.status_code == 403:
                key_i += 1
                continue
            r.raise_for_status()
            out.update(parse_channels_response(r.json()))
            break
    return out


def write(conn: Any, channels: dict[str, dict[str, Any]]) -> tuple[int, int]:
    """Fill missing description/links; returns (video rows, channel rows) updated."""
    videos = rows = 0
    cur = conn.cursor()
    try:
        cur.execute("SET LOCAL lock_timeout = '10s'")
        for cid, ch in channels.items():
            if not ch["description"]:
                continue
            params = {"channel_id": cid, "description": ch["description"], "links": json.dumps(ch["links"]) if ch["links"] else None}
            cur.execute(VIDEO_ROWS_SQL, params)
            videos += cur.rowcount or 0
            cur.execute(CHANNEL_ROW_SQL, params)
            rows += cur.rowcount or 0
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
    return videos, rows


def _ids(conn: Any, only: Iterable[str] = ()) -> list[str]:
    only = [c for c in only if c]
    if only:
        return list(dict.fromkeys(only))
    cur = conn.cursor()
    try:
        cur.execute(LINKED_CHANNELS_SQL)
        return sorted(r[0] for r in cur.fetchall())
    finally:
        cur.close()


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    parser = argparse.ArgumentParser(description="Fetch linked channels' own descriptions and website links (#1854).")
    parser.add_argument("--apply", action="store_true", help="Write the missing values (default: dry run)")
    parser.add_argument("--channel-id", action="append", default=[], help="Only this channel (repeatable)")
    args = parser.parse_args(argv)

    dsn = os.environ.get("OPEN_NAVIGATOR_DATABASE_URL") or os.environ["DATABASE_URL"]
    keys = api_keys()
    if not keys:
        parser.error("no YOUTUBE_API_KEY* in the environment")
    with psycopg2.connect(dsn) as conn:
        ids = _ids(conn, args.channel_id)
        conn.rollback()
        logger.info("{:,} linked channels have no stored description", len(ids))
        channels = fetch(ids, keys)
        with_desc = sum(1 for c in channels.values() if c["description"])
        with_links = sum(1 for c in channels.values() if c["links"])
        logger.info("API returned {:,} channels: {:,} with a description, {:,} with links in it", len(channels), with_desc, with_links)
        if not args.apply:
            logger.success("Dry run. Re-run with --apply to write.")
            return 0
        videos, rows = write(conn, channels)
        logger.success("Updated {:,} video rows and {:,} channel rows", videos, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
