"""Capture one still frame per non-YouTube meeting recording, for the map's meeting popup (#3500).

The popup shows a still of the recording (#3494). YouTube serves its own thumbnails by video id; other sources
(Granicus, Swagit, Cablecast, Open Publica's archive.org copies) don't, so this captures one frame per recording, once.

How it fetches (AGENTS.md "Scraping", public meeting platforms): a user agent naming open-navigator, one recording at a
time with a pause between, and only the few seconds ffmpeg needs to decode one frame. A 403, 429, login page or bot
check stops the whole run; it never retries harder. A recording whose frame is already on disk is skipped.

Frames go to ``data/cache/meeting_thumbnails/<meeting_id>.jpg``; ``bronze.bronze_meeting_thumbnail`` records the
meeting id, source URL, frame path and when it was captured.

    python -m ingestion.meetings.thumbnails capture --meeting-id ID --url URL     # one recording
    python -m ingestion.meetings.thumbnails batch --input recordings.jsonl        # {"meeting_id", "source_url"} lines
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from loguru import logger

USER_AGENT = "OpenNavigatorThumbnails/1.0 (open-navigator; one frame per public meeting recording)"
DEFAULT_DIR = (
    Path(__file__).resolve().parents[5] / "data" / "cache" / "meeting_thumbnails"
)
# a frame two minutes in is past the slate and the empty chamber most recordings open on
DEFAULT_OFFSET_SECONDS = 120
DEFAULT_DELAY_SECONDS = 5.0
FRAME_WIDTH = 480

_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
    "www.youtube-nocookie.com",
}
# a bot check or a login wall; a page that merely has a "Log in" link in its header is not one
_STOP_WORDS = (
    "captcha", "just a moment", "verify you are human", "are you a robot", "please log in", "please sign in",
    "sign in to continue", "log in to continue",
)  # fmt: skip
_SAFE_ID = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_meeting_thumbnail (
    meeting_id text PRIMARY KEY,
    source_url text NOT NULL,
    frame_path text NOT NULL,
    captured_at timestamptz NOT NULL DEFAULT now()
);
"""

UPSERT_SQL = """
INSERT INTO bronze.bronze_meeting_thumbnail (meeting_id, source_url, frame_path, captured_at)
VALUES (%(meeting_id)s, %(source_url)s, %(frame_path)s, now())
ON CONFLICT (meeting_id) DO UPDATE SET
    source_url = EXCLUDED.source_url, frame_path = EXCLUDED.frame_path, captured_at = now()
"""


class StopFetch(RuntimeError):
    """The host refused us (403, 429, login or bot check): stop the run, never retry harder."""


class Skip(ValueError):
    """This recording can't give a frame here (YouTube, not a media file, bad id); go on to the next."""


@dataclass(frozen=True)
class Probe:
    status: int
    content_type: str
    head: bytes


Fetch = Callable[[str], Probe]
Runner = Callable[[list[str]], int]


def is_youtube(url: str) -> bool:
    return (urlparse(url).hostname or "").lower() in _YOUTUBE_HOSTS


def frame_path(meeting_id: str, dest_dir: Path) -> Path:
    if not _SAFE_ID.match(meeting_id):
        raise Skip(f"meeting id {meeting_id!r} is not a safe file name")
    return dest_dir / f"{meeting_id}.jpg"


def http_probe(url: str) -> Probe:
    """Read the first 2 KB of the URL, as open-navigator, to see what it is before ffmpeg opens it."""
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Range": "bytes=0-2047"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return Probe(
                resp.status, resp.headers.get("Content-Type", ""), resp.read(2048)
            )
    except urllib.error.HTTPError as e:
        return Probe(
            e.code, e.headers.get("Content-Type", "") if e.headers else "", b""
        )


def check_url(url: str, fetch: Fetch = http_probe) -> None:
    """Raise StopFetch on a refusal, Skip on anything that isn't a media file we may read."""
    if urlparse(url).scheme not in ("http", "https"):
        raise Skip(f"not an http(s) link: {url}")
    if is_youtube(url):
        raise Skip("YouTube serves its own thumbnail by video id")
    probe = fetch(url)
    if probe.status in (401, 403, 429):
        raise StopFetch(f"{probe.status} from {urlparse(url).hostname}: stopping")
    if probe.status >= 400:
        raise Skip(f"{probe.status} for {url}")
    ctype = probe.content_type.lower()
    if "html" in ctype or "text/" in ctype:
        text = probe.head.decode("utf-8", "ignore").lower()
        if any(w in text for w in _STOP_WORDS):
            raise StopFetch(f"login or bot check at {urlparse(url).hostname}: stopping")
        raise Skip(f"a web page, not a media file: {url}")


def ffmpeg_command(
    url: str,
    out: Path,
    offset_seconds: int = DEFAULT_OFFSET_SECONDS,
    *,
    width: int = FRAME_WIDTH,
) -> list[str]:
    """One frame, seeked to before the input opens so only the bytes around the offset are read."""
    return [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-user_agent", USER_AGENT,
        "-ss", str(offset_seconds), "-i", url,
        "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "4", "-y", str(out),
    ]  # fmt: skip


def _run(cmd: list[str]) -> int:
    try:
        return subprocess.run(cmd, check=False, timeout=180).returncode
    except subprocess.TimeoutExpired:
        logger.warning("ffmpeg took over 180 s; no frame")
        return 1


def capture(
    meeting_id: str,
    url: str,
    dest_dir: Path = DEFAULT_DIR,
    *,
    fetch: Fetch = http_probe,
    run: Runner = _run,
    offset_seconds: int = DEFAULT_OFFSET_SECONDS,
) -> dict[str, Any] | None:
    """Capture one frame. Returns the bronze row, or None when the frame was already on disk."""
    out = frame_path(meeting_id, dest_dir)
    if out.exists() and out.stat().st_size > 0:
        logger.info("Frame for {} already captured", meeting_id)
        return None
    check_url(url, fetch)
    dest_dir.mkdir(parents=True, exist_ok=True)
    code = run(ffmpeg_command(url, out, offset_seconds))
    if code != 0 or not out.exists() or out.stat().st_size == 0:
        # a recording shorter than the offset gives no frame: try its first seconds once
        code = run(ffmpeg_command(url, out, 5))
    if code != 0 or not out.exists() or out.stat().st_size == 0:
        out.unlink(missing_ok=True)
        raise Skip(f"ffmpeg gave no frame for {meeting_id}")
    return {"meeting_id": meeting_id, "source_url": url, "frame_path": str(out)}


def read_jsonl(lines: Iterable[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for line in lines:
        if line.strip():
            rec = json.loads(line)
            out.append((str(rec["meeting_id"]), str(rec["source_url"])))
    return out


def batch(
    items: Iterable[tuple[str, str]],
    dest_dir: Path = DEFAULT_DIR,
    *,
    save: Callable[[dict[str, Any]], None] = lambda row: None,
    fetch: Fetch = http_probe,
    run: Runner = _run,
    sleep: Callable[[float], None] = time.sleep,
    delay_seconds: float = DEFAULT_DELAY_SECONDS,
    limit: int | None = None,
) -> dict[str, int]:
    """One recording at a time, a pause between fetches; the first refusal ends the run."""
    counts = {"captured": 0, "already": 0, "skipped": 0, "stopped": 0}
    fetched = 0
    for meeting_id, url in items:
        if limit is not None and fetched >= limit:
            break
        if fetched:
            sleep(delay_seconds)
        try:
            row = capture(meeting_id, url, dest_dir, fetch=fetch, run=run)
        except StopFetch as e:
            logger.error("{}", e)
            counts["stopped"] = 1
            break
        except Skip as e:
            logger.warning("Skipped {}: {}", meeting_id, e)
            counts["skipped"] += 1
            fetched += not is_youtube(url)
            continue
        if row is None:
            counts["already"] += 1
            continue
        fetched += 1
        save(row)
        counts["captured"] += 1
    logger.success("Thumbnails: {}", counts)
    return counts


def ensure_table(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()


def save_row(conn, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(UPSERT_SQL, row)
    conn.commit()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    one = sub.add_parser("capture", help="capture one recording's frame")
    one.add_argument("--meeting-id", required=True)
    one.add_argument("--url", required=True)
    many = sub.add_parser(
        "batch", help="capture frames for a JSON-lines file of meeting_id, source_url"
    )
    many.add_argument("--input", required=True, type=Path)
    many.add_argument("--limit", type=int)
    many.add_argument("--delay", type=float, default=DEFAULT_DELAY_SECONDS)
    for p in (one, many):
        p.add_argument("--dir", type=Path, default=DEFAULT_DIR)
        p.add_argument(
            "--no-db",
            action="store_true",
            help="write frames only, record nothing in bronze",
        )
    ns = ap.parse_args(argv)

    items = (
        [(ns.meeting_id, ns.url)]
        if ns.cmd == "capture"
        else read_jsonl(ns.input.read_text(encoding="utf-8").splitlines())
    )
    if ns.no_db:
        counts = batch(
            items,
            ns.dir,
            delay_seconds=getattr(ns, "delay", 0),
            limit=getattr(ns, "limit", None),
        )
    else:
        from dotenv import load_dotenv

        from ingestion.meeting_lookup.store import connect

        load_dotenv()
        with connect() as conn:
            ensure_table(conn)
            counts = batch(
                items,
                ns.dir,
                save=lambda row: save_row(conn, row),
                delay_seconds=getattr(ns, "delay", 0),
                limit=getattr(ns, "limit", None),
            )
    return 2 if counts["stopped"] else 0


if __name__ == "__main__":
    sys.exit(main())
