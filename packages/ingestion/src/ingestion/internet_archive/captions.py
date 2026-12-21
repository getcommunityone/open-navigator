"""Fetch free SRT/VTT captions from archive.org for matched meetings (#5012).

Politeness (AGENTS.md, "Scraping"): named ``open-navigator`` User-Agent, one request
at a time, at least ``--delay`` seconds apart. A 403 or a second 429 stops the run
cleanly and preserves everything already fetched.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from loguru import logger

METADATA_FILES_URL = "https://archive.org/metadata/{identifier}/files"
DOWNLOAD_URL = "https://archive.org/download/{identifier}/{filename}"
USER_AGENT = "open-navigator/1.0 (civic research; https://github.com/getcommunityone/open-navigator)"
DEFAULT_DELAY = 0.75
MAX_WAIT = 300.0

_TIMECODE_RE = re.compile(
    r"^\s*\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}\s*-->\s*\d{1,2}:\d{2}(?::\d{2})?[.,]\d{3}"
)
_TAG_RE = re.compile(r"<[^>]+>")


class Blocked(RuntimeError):
    """archive.org returned 403 or a second/untimed 429: stop cleanly."""


@dataclass
class CaptionResult:
    identifier: str
    jurisdiction_id: str | None
    caption_file: str | None
    saved_path: str | None
    text_path: str | None
    chars: int
    cue_count: int
    error: str | None = None


def pick_caption_file(files: Sequence[dict[str, Any]]) -> str | None:
    """Pick the best free caption file: prefer .en.vtt > .vtt > .en.asr.srt > .en.srt > .srt."""
    candidates: list[tuple[int, str]] = []
    for entry in files:
        name = str(entry.get("name") or "").strip()
        low = name.lower()
        if not name or not low.endswith((".vtt", ".srt")):
            continue
        if low.endswith(".en.vtt"):
            rank = 0
        elif ".en." in low and low.endswith(".vtt"):
            rank = 1
        elif low.endswith(".vtt"):
            rank = 2
        elif low.endswith(".en.asr.srt"):
            rank = 3
        elif low.endswith(".en.srt"):
            rank = 4
        else:
            rank = 5
        candidates.append((rank, name))
    if not candidates:
        return None
    candidates.sort(key=lambda pair: (pair[0], pair[1]))
    return candidates[0][1]


def parse_caption_text(raw: str) -> tuple[str, int]:
    """Strip VTT/SRT headers, cue numbers, timestamps, and inline tags into plain text."""
    lines: list[str] = []
    cues = 0
    last = ""
    for line in raw.splitlines():
        s = line.strip()
        if (
            not s
            or s.upper() == "WEBVTT"
            or s.startswith(("Kind:", "Language:", "NOTE "))
        ):
            continue
        if s.isdigit():
            continue
        if _TIMECODE_RE.match(s):
            cues += 1
            continue
        cleaned = re.sub(r"\s+", " ", _TAG_RE.sub("", s)).strip()
        if not cleaned or cleaned == last:
            continue
        last = cleaned
        lines.append(cleaned)
    return "\n".join(lines), cues


class PoliteClient:
    """One request at a time, ``delay`` seconds apart; stops on 403 or a second 429."""

    def __init__(
        self,
        client: httpx.Client,
        *,
        delay: float = DEFAULT_DELAY,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.client = client
        self.delay = delay
        self.sleep = sleep
        self._last = 0.0
        self._waited_429 = False

    def get(self, url: str) -> httpx.Response:
        gap = self.delay - (time.monotonic() - self._last)
        if gap > 0:
            self.sleep(gap)
        self._last = time.monotonic()
        resp = self.client.get(url)
        if resp.status_code == 403:
            raise Blocked(f"403 from {url}")
        if resp.status_code == 429:
            retry_raw = resp.headers.get("Retry-After")
            wait = None
            if retry_raw:
                try:
                    wait = max(0.0, float(retry_raw))
                except ValueError:
                    wait = None
            if self._waited_429 or wait is None or wait > MAX_WAIT:
                raise Blocked(f"429 from {url} (Retry-After={retry_raw!r})")
            self._waited_429 = True
            self.sleep(wait)
            return self.get(url)
        return resp


def safe_stem(identifier: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", identifier)[:160]


def fetch_one(
    client: PoliteClient,
    identifier: str,
    jurisdiction_id: str | None,
    out_dir: Path,
) -> CaptionResult:
    """Fetch one meeting's best SRT/VTT caption file and save raw + plain-text copies."""
    stem = safe_stem(identifier)
    txt_path = out_dir / "text" / f"{stem}.txt"
    if txt_path.exists():
        text = txt_path.read_text(encoding="utf-8")
        return CaptionResult(
            identifier=identifier,
            jurisdiction_id=jurisdiction_id,
            caption_file=None,
            saved_path=None,
            text_path=str(txt_path),
            chars=len(text),
            cue_count=0,
        )
    try:
        meta = client.get(
            METADATA_FILES_URL.format(identifier=quote(identifier, safe=""))
        )
        meta.raise_for_status()
        files = meta.json().get("result") or []
        chosen = pick_caption_file(files)
        if not chosen:
            return CaptionResult(
                identifier=identifier,
                jurisdiction_id=jurisdiction_id,
                caption_file=None,
                saved_path=None,
                text_path=None,
                chars=0,
                cue_count=0,
                error="no srt/vtt file listed",
            )
        dl = client.get(
            DOWNLOAD_URL.format(
                identifier=quote(identifier, safe=""),
                filename=quote(chosen, safe="/"),
            )
        )
        dl.raise_for_status()
        ext = ".vtt" if chosen.lower().endswith(".vtt") else ".srt"
        raw_path = out_dir / "raw" / f"{stem}{ext}"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        txt_path.parent.mkdir(parents=True, exist_ok=True)
        raw_path.write_text(dl.text, encoding="utf-8")
        plain, cues = parse_caption_text(dl.text)
        txt_path.write_text(plain, encoding="utf-8")
        return CaptionResult(
            identifier=identifier,
            jurisdiction_id=jurisdiction_id,
            caption_file=chosen,
            saved_path=str(raw_path),
            text_path=str(txt_path),
            chars=len(plain),
            cue_count=cues,
        )
    except Blocked:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        return CaptionResult(
            identifier=identifier,
            jurisdiction_id=jurisdiction_id,
            caption_file=None,
            saved_path=None,
            text_path=None,
            chars=0,
            cue_count=0,
            error=f"{type(exc).__name__}: {exc}"[:240],
        )


def query_targets(
    jurisdiction_ids: Sequence[str],
    limit: int,
) -> list[tuple[str, str]]:
    """Select matched archive.org meetings with caption/transcript formats."""
    from ingestion.news.store import connect

    conn = connect()
    with conn.cursor() as cur:
        if jurisdiction_ids:
            cur.execute(
                """
                SELECT m.identifier, m.jurisdiction_id
                FROM public.meeting_internet_archive m
                JOIN staging.stg_bronze_internet_archive_item s USING (identifier)
                WHERE array_to_string(s.formats, ',') ~* 'srt|vtt|subrip|caption|transcript'
                  AND m.jurisdiction_id = ANY(%s)
                ORDER BY m.meeting_date DESC NULLS LAST, m.identifier
                LIMIT %s
                """,
                (list(jurisdiction_ids), limit),
            )
        else:
            cur.execute(
                """
                SELECT m.identifier, m.jurisdiction_id
                FROM public.meeting_internet_archive m
                JOIN staging.stg_bronze_internet_archive_item s USING (identifier)
                WHERE array_to_string(s.formats, ',') ~* 'srt|vtt|subrip|caption|transcript'
                ORDER BY m.meeting_date DESC NULLS LAST, m.identifier
                LIMIT %s
                """,
                (limit,),
            )
        return [(row[0], row[1]) for row in cur.fetchall()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m ingestion.internet_archive.captions",
        description="Fetch free SRT/VTT captions from archive.org for matched meetings.",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jurisdiction-id", action="append", default=[])
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    args = parser.parse_args(argv)

    targets = query_targets(args.jurisdiction_id, args.limit)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = args.out / "manifest.jsonl"
    logger.info(
        "Fetching captions for {} archive.org meetings into {}", len(targets), args.out
    )
    ok = 0
    with (
        httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=httpx.Timeout(60, connect=20),
            follow_redirects=True,
        ) as http_client,
        manifest.open("a", encoding="utf-8") as mf,
    ):
        client = PoliteClient(http_client, delay=args.delay)
        for i, (ident, jid) in enumerate(targets, 1):
            try:
                res = fetch_one(client, ident, jid, args.out)
            except Blocked as exc:
                logger.warning("Stopped at {}/{} ({})", i, len(targets), exc)
                return 3
            mf.write(json.dumps(asdict(res)) + "\n")
            mf.flush()
            if res.text_path and res.chars > 0:
                ok += 1
            if i % 10 == 0 or i == len(targets):
                logger.info("{}/{} fetched ({} with caption text)", i, len(targets), ok)
    logger.success("Done: {}/{} meetings have caption text", ok, len(targets))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
