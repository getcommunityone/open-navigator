"""Save one public Facebook meeting video, by hand, so it can be read onto the topic maps (#3465).

Many towns post their council meetings only on Facebook. The owner decided (2026-12-13, AGENTS.md "Scraping") that a
person may save such a public government meeting one video at a time, for public-interest civic reporting. This is
that person's tool, not a crawler: it takes one video link the person pasted, never a page, profile, group or playlist,
and it never runs on a list by itself.

How it fetches: logged off (no cookies, no login), with a user agent naming open-navigator, one request at a time.
A login wall, bot check, 403 or 429 stops it; it never retries harder. Only the audio is kept, with the source link
and the time fetched (``bronze.bronze_manual_recording``).

    python -m ingestion.manual_recording.facebook list --state AL            # lookup meetings we hold no recording of
    python -m ingestion.manual_recording.facebook download --url URL --jurisdiction-id ID --date 2026-05-12
    python -m ingestion.manual_recording.facebook entries --state AL --out al-facebook.json   # paid-reader entries
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from loguru import logger

USER_AGENT = (
    "OpenNavigatorMeetingSaver/1.0 (open-navigator; a person saving one public meeting)"
)
PLATFORM = "facebook"
# the repository's data/cache, wherever the command runs from (the admin MCP server starts in any folder)
DEFAULT_DIR = (
    Path(__file__).resolve().parents[5]
    / "data"
    / "cache"
    / "manual_recordings"
    / "facebook"
)

_HOSTS = {
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "web.facebook.com",
    "fb.watch",
    "www.fb.watch",
}
# One video: /videos/<id>, /<page>/videos/<slug>/<id>, /watch?v=<id>, /reel/<id>, /share/v/<code>, /share/r/<code>,
# or an fb.watch short link.
_VIDEO_PATH = re.compile(
    r"^/(?:[^/]+/)?videos/(?:[^/]+/)?\d+/?$|^/reel/\d+/?$|^/share/[vr]/[A-Za-z0-9]+/?$"
)
_STOP_WORDS = (
    "login",
    "log in",
    "logged-in",
    "logged in",
    "cookies",
    "checkpoint",
    "captcha",
    "429",
    "403",
    "rate-limit",
    "rate limit",
    "too many requests",
    "forbidden",
)


class NotOneVideo(ValueError):
    """The link is not a single public Facebook video (a page, post, group, profile or playlist)."""


class StopFetch(RuntimeError):
    """Facebook showed a login wall, a bot check, a 403 or a 429: stop, don't retry harder."""


def check_video_url(url: str) -> str:
    """Return the link if it names exactly one Facebook video, else raise :class:`NotOneVideo`."""
    p = urlparse(url.strip())
    host = (p.hostname or "").lower()
    if p.scheme not in ("http", "https") or host not in _HOSTS:
        raise NotOneVideo(f"not a Facebook link: {url}")
    if host.endswith("fb.watch"):
        if re.fullmatch(r"/[A-Za-z0-9_-]+/?", p.path or ""):
            return url.strip()
        raise NotOneVideo(f"not one fb.watch video: {url}")
    if p.path.rstrip("/") == "/watch" and parse_qs(p.query).get("v", [""])[0].isdigit():
        return url.strip()
    if _VIDEO_PATH.match(p.path or ""):
        return url.strip()
    raise NotOneVideo(
        f"not a single Facebook video (a page, post, group or playlist?): {url}"
    )


def _ydl_options(dest_dir: Path) -> dict[str, Any]:
    return {
        "format": "bestaudio/best",
        "noplaylist": True,
        "playlist_items": "1",
        "http_headers": {"User-Agent": USER_AGENT},
        "outtmpl": str(dest_dir / "%(id)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "5",
            }
        ],
        "retries": 0,
        "extractor_retries": 0,
        "fragment_retries": 1,
        "sleep_interval_requests": 2,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
    }


def _ydl_fetch(url: str, dest_dir: Path) -> dict[str, Any]:
    import yt_dlp

    with yt_dlp.YoutubeDL(_ydl_options(dest_dir)) as ydl:
        info = ydl.extract_info(url, download=True)
    if info.get("_type") == "playlist":
        raise NotOneVideo(f"the link is a list of videos, not one: {url}")
    return info


def fetch_audio(
    url: str, dest_dir: Path, fetch: Callable[[str, Path], dict[str, Any]] = _ydl_fetch
) -> dict[str, Any]:
    """Save one video's audio into ``dest_dir``. Returns ``{"video_id", "title", "duration_seconds", "file_path"}``."""
    check_video_url(url)
    dest_dir.mkdir(parents=True, exist_ok=True)
    try:
        info = fetch(url, dest_dir)
    except NotOneVideo:
        raise
    except Exception as e:  # yt-dlp's DownloadError and friends
        msg = str(e).lower()
        if any(w in msg for w in _STOP_WORDS):
            raise StopFetch(
                f"Facebook refused or asked to log in; stopping, not retrying: {e}"
            ) from e
        raise
    vid = str(info["id"])
    path = dest_dir / f"{vid}.mp3"
    if not path.exists():
        raise RuntimeError(f"no audio file was written for {url}")
    dur = info.get("duration")
    return {
        "video_id": vid,
        "title": info.get("title"),
        "duration_seconds": int(dur) if dur else None,
        "file_path": str(path.resolve()),
    }


def recording_row(
    saved: dict[str, Any],
    url: str,
    jurisdiction_id: str,
    meeting_date: date,
    meeting_lookup_id: int | None = None,
) -> dict[str, Any]:
    return {
        "recording_id": f"{PLATFORM}:{saved['video_id']}",
        "platform": PLATFORM,
        "source_url": url,
        "meeting_lookup_id": meeting_lookup_id,
        "jurisdiction_id": jurisdiction_id,
        "meeting_date": meeting_date,
        "title": saved.get("title"),
        "duration_seconds": saved.get("duration_seconds"),
        "file_path": saved["file_path"],
    }


def batch_entry(rec: dict[str, Any]) -> dict[str, Any] | None:
    """One paid-reader entry (``llm.gemini.audio_extract batch``) for a saved recording, or None without a length."""
    if not rec.get("duration_seconds"):
        return None
    d = rec["meeting_date"]
    return {
        "video_id": rec["recording_id"],
        "media_url": rec["file_path"],
        "place": rec["place"],
        "state": rec["state_code"],
        "date": d.isoformat() if isinstance(d, date) else str(d),
        "minutes": math.ceil(rec["duration_seconds"] / 60),
    }


def download(
    conn,
    url: str,
    jurisdiction_id: str,
    meeting_date: date,
    meeting_lookup_id: int | None = None,
    root: Path = DEFAULT_DIR,
) -> dict[str, Any]:
    """Save one video and record it. The jurisdiction must exist; nothing is saved for an unknown place."""
    from ingestion.manual_recording import store

    store.ensure_table(conn)
    place = store.jurisdiction(conn, jurisdiction_id)
    if place is None:
        raise ValueError(f"unknown jurisdiction_id {jurisdiction_id}")
    saved = fetch_audio(url, root / place[1].lower())
    row = recording_row(saved, url, jurisdiction_id, meeting_date, meeting_lookup_id)
    store.save(conn, row)
    logger.success(
        "Saved {} ({}, {}) to {}",
        row["recording_id"],
        place[0],
        meeting_date,
        row["file_path"],
    )
    return {
        **row,
        "meeting_date": meeting_date.isoformat(),
        "place": place[0],
        "state_code": place[1],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="lookup meetings we hold no recording of")
    ls.add_argument("--state", required=True)
    dl = sub.add_parser("download", help="save one public Facebook meeting video")
    dl.add_argument("--url", required=True)
    dl.add_argument("--jurisdiction-id", required=True)
    dl.add_argument("--date", required=True, type=date.fromisoformat)
    dl.add_argument("--meeting-lookup-id", type=int)
    dl.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    en = sub.add_parser(
        "entries", help="write paid-reader entries for the saved recordings"
    )
    en.add_argument("--state")
    en.add_argument("--out", required=True, type=Path)
    ns = ap.parse_args(argv)

    from dotenv import load_dotenv

    from ingestion.manual_recording import store
    from ingestion.meeting_lookup.store import connect

    load_dotenv()
    with connect() as conn:
        store.ensure_table(conn)
        if ns.cmd == "list":
            print(
                json.dumps(store.unheld_meetings(conn, ns.state), indent=1, default=str)
            )
        elif ns.cmd == "download":
            try:
                out = download(
                    conn,
                    ns.url,
                    ns.jurisdiction_id,
                    ns.date,
                    ns.meeting_lookup_id,
                    ns.dir,
                )
            except (NotOneVideo, StopFetch) as e:
                logger.error("{}", e)
                return 2
            print(json.dumps(out, indent=1, default=str))
        else:
            entries = [
                e for e in map(batch_entry, store.saved_recordings(conn, ns.state)) if e
            ]
            ns.out.write_text(json.dumps(entries, indent=1))
            logger.success("Wrote {} entries to {}", len(entries), ns.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
