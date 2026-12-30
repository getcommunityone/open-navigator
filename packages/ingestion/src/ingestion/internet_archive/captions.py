"""Fetch free SRT/VTT captions from archive.org and load them, with their times, into bronze (#5012, #5699).

Politeness (AGENTS.md, "Scraping"): named ``open-navigator`` User-Agent, one request
at a time, at least ``--delay`` seconds apart. A 403 or a second 429 stops the run
cleanly and preserves everything already fetched.

One meeting is usually one request: 95 in 100 items name their captions after themselves
(``guess_caption_file``), so that file is asked for first and the item's file list only when it isn't there.
The raw file is kept compressed in ``raw_gz/``, and ``manifest.jsonl`` has one line per meeting asked for, so
a stopped run carries on where it left off.

    python -m ingestion.internet_archive.captions --out data/cache/ia_captions --limit 500
    python -m ingestion.internet_archive.captions load data/cache/ia_captions
"""

from __future__ import annotations

import argparse
import fcntl
import gzip
import json
import re
import shutil
import time
import zlib
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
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
#: A run stops when the disk has less than this left: the captions of 100,000 meetings take about 14 GB.
MIN_FREE_GB = 20.0
#: Under WSL the disk that fills is Windows' C:, not the one Linux reports.
WINDOWS_DISK = Path("/mnt/c")
#: Errors in a row (a dropped connection, a 5xx) before a run stops. Each one waits 30 seconds longer than the last.
MAX_ERRORS_IN_A_ROW = 6
#: Held by the run that is fetching.
LOCK_FILE = ".fetch.lock"

_CUE_RE = re.compile(
    r"^\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{1,2}):(\d{2})[.,](\d{3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_PREFIX_RE = re.compile(r"^[A-Za-z0-9]+-")
_LANGUAGE_RE = re.compile(r"\.([a-z]{2,3}(?:-[A-Za-z]+)?)(?:\.asr)?\.(?:vtt|srt)$")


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


def guess_caption_file(identifier: str) -> str:
    """The caption file's name when the item is a mirrored YouTube video: ``<channel>-<name>`` holds ``<name>.en.vtt``."""
    return _PREFIX_RE.sub("", identifier, count=1) + ".en.vtt"


def caption_language(caption_file: str | None) -> str | None:
    """``en`` for ``meeting.en.vtt`` and ``meeting.en.asr.srt``; None when the name doesn't say."""
    found = _LANGUAGE_RE.search(caption_file or "")
    return found.group(1) if found else None


def is_captions(text: str) -> bool:
    """archive.org can answer 200 with nothing in it for a file that doesn't exist."""
    return "-->" in text


def _seconds(hours: str | None, minutes: str, seconds: str, millis: str) -> float:
    return (
        int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000
    )


def parse_captions(raw: str) -> tuple[str, int, list[dict[str, Any]]]:
    """``(text, number of cues, segments)`` of a VTT or SRT file, read once.

    Headers, cue numbers, times and inline tags are left out of the text, and a line YouTube repeats while it scrolls
    comes once. A segment is ``{text, start, duration}``, as in ``bronze_event_youtube_transcript.segments``.
    """
    lines: list[str] = []
    segments: list[dict[str, Any]] = []
    cues, start, duration, last = 0, 0.0, 0.0, ""
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.isdigit():
            continue
        if "-->" in s:
            times = _CUE_RE.match(s)
            if times:
                cues += 1
                begin = _seconds(*times.group(1, 2, 3, 4))
                start = round(begin, 3)
                duration = round(
                    max(_seconds(*times.group(5, 6, 7, 8)) - begin, 0.0), 3
                )
                continue
        if s.startswith(("Kind:", "Language:", "NOTE ")) or s.upper() == "WEBVTT":
            continue
        if "<" in s:
            s = _TAG_RE.sub("", s)
        text = " ".join(s.split())
        if not text or text == last:
            continue
        last = text
        lines.append(text)
        if cues:
            segments.append({"text": text, "start": start, "duration": duration})
    return "\n".join(lines), cues, segments


def parse_caption_text(raw: str) -> tuple[str, int]:
    """The text of a caption file, and how many cues it has."""
    text, cues, _segments = parse_captions(raw)
    return text, cues


def parse_caption_segments(raw: str) -> list[dict[str, Any]]:
    """The same lines with their times."""
    return parse_captions(raw)[2]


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


def read_caption_file(path: Path) -> str:
    """A saved caption file, compressed or not."""
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            return fh.read()
    return path.read_text(encoding="utf-8")


def _download(client: PoliteClient, identifier: str, filename: str) -> httpx.Response:
    return client.get(
        DOWNLOAD_URL.format(
            identifier=quote(identifier, safe=""), filename=quote(filename, safe="/")
        )
    )


def fetch_one(
    client: PoliteClient,
    identifier: str,
    jurisdiction_id: str | None,
    out_dir: Path,
) -> CaptionResult:
    """Fetch one meeting's best caption file and save it compressed. A dropped connection or a 5xx is raised, not recorded."""

    def nothing(error: str, caption_file: str | None = None) -> CaptionResult:
        return CaptionResult(
            identifier, jurisdiction_id, caption_file, None, None, 0, 0, error
        )

    chosen: str | None = guess_caption_file(identifier)
    got = _download(client, identifier, chosen)
    if got.status_code == 404 or (got.is_success and not is_captions(got.text)):
        meta = client.get(
            METADATA_FILES_URL.format(identifier=quote(identifier, safe=""))
        )
        if meta.status_code == 404:
            return nothing("404")
        meta.raise_for_status()
        chosen = pick_caption_file(meta.json().get("result") or [])
        if not chosen:
            return nothing("no srt/vtt file listed")
        got = _download(client, identifier, chosen)
        if got.status_code == 404:
            return nothing("404", chosen)
    got.raise_for_status()
    if not is_captions(got.text):
        return nothing("the caption file is empty", chosen)
    ext = ".vtt.gz" if chosen.lower().endswith(".vtt") else ".srt.gz"
    raw_path = out_dir / "raw_gz" / f"{safe_stem(identifier)}{ext}"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(raw_path, "wt", encoding="utf-8") as fh:
        fh.write(got.text)
    plain, cues = parse_caption_text(got.text)
    return CaptionResult(
        identifier,
        jurisdiction_id,
        chosen,
        str(raw_path.relative_to(out_dir)),
        None,
        len(plain),
        cues,
    )


def read_manifest(folder: Path) -> dict[str, dict[str, Any]]:
    """One record per meeting asked for; a line with text wins over one without, and a later line over an earlier one."""
    manifest = folder / "manifest.jsonl"
    out: dict[str, dict[str, Any]] = {}
    if not manifest.exists():
        return out
    with manifest.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except ValueError:  # a line cut short by a stop
                continue
            ident = str(rec.get("identifier") or "").strip()
            if not ident:
                continue
            prev = out.get(ident)
            if prev and prev.get("chars") and not rec.get("chars"):
                continue
            if prev:
                rec = {
                    **rec,
                    **{
                        k: v
                        for k, v in prev.items()
                        if k != "error" and rec.get(k) in (None, 0, "")
                    },
                }
            out[ident] = rec
    return out


def free_gb(folder: Path) -> float:
    return (
        shutil.disk_usage(WINDOWS_DISK if WINDOWS_DISK.is_dir() else folder).free
        / 2**30
    )


@dataclass
class FetchSummary:
    asked: int = 0
    with_text: int = 0
    stopped: str | None = None  # why the run ended before the list did
    busy: bool = False  # another run was fetching, so this one asked for nothing


@contextmanager
def only_run(folder: Path) -> Iterator[bool]:
    """True for the one run that may fetch into ``folder``: two at once would ask archive.org two things at a time."""
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / LOCK_FILE).open("a") as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True  # closing the file lets go of the lock


def fetch_many(
    targets: Sequence[tuple[str, str | None]],
    out_dir: Path,
    *,
    delay: float = DEFAULT_DELAY,
    client: PoliteClient | None = None,
    sleep: Callable[[float], None] = time.sleep,
    free: Callable[[Path], float] = free_gb,
) -> FetchSummary:
    """Fetch the captions of ``targets`` in order, skipping what the manifest already answers. One run at a time."""
    with only_run(out_dir) as mine:
        if not mine:
            logger.warning("Another run is fetching into {}: nothing asked", out_dir)
            return FetchSummary(busy=True)
        return _fetch_many(targets, out_dir, delay, client, sleep, free)


def _fetch_many(
    targets: Sequence[tuple[str, str | None]],
    out_dir: Path,
    delay: float,
    client: PoliteClient | None,
    sleep: Callable[[float], None],
    free: Callable[[Path], float],
) -> FetchSummary:
    done = {
        i
        for i, rec in read_manifest(out_dir).items()
        if rec.get("chars") or rec.get("error")
    }
    todo = [t for t in targets if t[0] not in done]
    summary = FetchSummary()
    logger.info(
        "Fetching captions of {:,} archive.org meetings into {}", len(todo), out_dir
    )
    http_client = None
    if client is None:
        http_client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=httpx.Timeout(60, connect=20),
            follow_redirects=True,
        )
        client = PoliteClient(http_client, delay=delay, sleep=sleep)
    errors = 0
    try:
        with (out_dir / "manifest.jsonl").open("a", encoding="utf-8") as manifest:
            for i, (ident, jid) in enumerate(todo):
                if i % 50 == 0 and free(out_dir) < MIN_FREE_GB:
                    summary.stopped = f"less than {MIN_FREE_GB:.0f} GB free"
                    break
                try:
                    res = fetch_one(client, ident, jid, out_dir)
                except Blocked as exc:
                    summary.stopped = f"archive.org refused ({exc})"
                    break
                except (
                    httpx.HTTPError,
                    ValueError,
                ) as exc:  # not in the manifest, so the next run asks again
                    errors += 1
                    logger.warning("{}: {}", ident, type(exc).__name__)
                    if errors >= MAX_ERRORS_IN_A_ROW:
                        summary.stopped = f"{errors} errors in a row"
                        break
                    sleep(30.0 * errors)
                    continue
                errors = 0
                manifest.write(json.dumps(asdict(res)) + "\n")
                manifest.flush()
                summary.asked += 1
                summary.with_text += res.chars > 0
                if summary.asked % 100 == 0:
                    logger.info(
                        "{:,} of {:,} ({:,} with text)",
                        summary.asked,
                        len(todo),
                        summary.with_text,
                    )
    finally:
        if http_client is not None:
            http_client.close()
    if summary.stopped:
        logger.warning("Stopped after {:,}: {}", summary.asked, summary.stopped)
    return summary


#: Meetings with a caption file we don't hold, best first: every place's newest one, then every place's second, and so
#: on. The ones we can't place (or a school's) come after. A meeting whose YouTube transcript we hold is left out.
TARGETS_SQL = """
    WITH missing AS (
        SELECT m.identifier, p.jurisdiction_id, m.meeting_date,
               p.jurisdiction_id IS NULL AS is_unplaced,
               coalesce(p.jurisdiction_id, m.creator, '') AS place
        FROM intermediate.int_internet_archive_meeting AS m
        LEFT JOIN intermediate.int_internet_archive__meeting_place AS p USING (identifier)
        WHERE array_to_string(m.formats, '|') ~* 'SubRip|Web Video Text'
          AND m.creator IS DISTINCT FROM 'OpenPublica'
          AND (p.identifier IS NOT NULL OR m.is_government_meeting)
          AND (%(places)s::text[] IS NULL OR p.jurisdiction_id = ANY(%(places)s::text[]))
          AND NOT EXISTS (
              SELECT 1 FROM bronze.bronze_internet_archive_transcript AS t WHERE t.identifier = m.identifier
          )
          AND NOT EXISTS (
              SELECT 1 FROM public.event_documents AS d
              WHERE d.video_id = m.youtube_video_id AND d.document_type = 'transcript' AND d.content_length > 500
          )
    )
    SELECT identifier, jurisdiction_id
    FROM missing
    ORDER BY is_unplaced,
             row_number() OVER (PARTITION BY place ORDER BY meeting_date DESC NULLS LAST, identifier),
             place
    LIMIT %(limit)s
"""


def query_targets(
    jurisdiction_ids: Sequence[str],
    limit: int,
    conn: Any = None,
) -> list[tuple[str, str | None]]:
    """The archive.org meetings to fetch next (``TARGETS_SQL``)."""
    if conn is None:
        from ingestion.news.store import connect

        conn = connect()
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            TARGETS_SQL, {"places": list(jurisdiction_ids) or None, "limit": limit}
        )
        rows = [(row[0], row[1]) for row in cur.fetchall()]
    conn.commit()  # the table's lock goes before a fetch that runs for hours
    return rows


TRANSCRIPT_TABLE = "bronze.bronze_internet_archive_transcript"

DDL = f"""
    CREATE SCHEMA IF NOT EXISTS bronze;
    CREATE TABLE IF NOT EXISTS {TRANSCRIPT_TABLE} (
        identifier      text PRIMARY KEY,
        caption_file    text,
        transcript_text text,
        chars           integer NOT NULL DEFAULT 0,
        cue_count       integer NOT NULL DEFAULT 0,
        status          text NOT NULL DEFAULT 'ok',
        fetched_at      timestamptz NOT NULL DEFAULT now()
    );
    ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS segments jsonb;
    ALTER TABLE {TRANSCRIPT_TABLE} ADD COLUMN IF NOT EXISTS language text;
"""

# A transcript we hold is never replaced by an answer without one.
UPSERT_TRANSCRIPT = f"""
    INSERT INTO {TRANSCRIPT_TABLE}
        (identifier, caption_file, transcript_text, chars, cue_count, status, language, segments)
    VALUES %s
    ON CONFLICT (identifier) DO UPDATE SET
        caption_file    = COALESCE(EXCLUDED.caption_file, {TRANSCRIPT_TABLE}.caption_file),
        transcript_text = EXCLUDED.transcript_text,
        chars           = EXCLUDED.chars,
        cue_count       = EXCLUDED.cue_count,
        status          = EXCLUDED.status,
        language        = COALESCE(EXCLUDED.language, {TRANSCRIPT_TABLE}.language),
        segments        = COALESCE(EXCLUDED.segments, {TRANSCRIPT_TABLE}.segments),
        fetched_at      = now()
    WHERE EXCLUDED.status = 'ok' OR {TRANSCRIPT_TABLE}.status <> 'ok'
"""

LOAD_PAGE = 200


def _saved_file(folder: Path, value: str | None, subfolder: str) -> Path | None:
    """The file a manifest line names: absolute, relative to the folder, or moved with it."""
    if not value:
        return None
    path = Path(value)
    for candidate in (
        path if path.is_absolute() else folder / path,
        folder / subfolder / path.name,
    ):
        if candidate.is_file():
            return candidate
    return None


def load_row(folder: Path, ident: str, rec: dict[str, Any]) -> tuple[Any, ...]:
    """One bronze row. The raw file gives the text and its times; a line that only has the text gives the text."""
    text, cues, segments = None, int(rec.get("cue_count") or 0), None
    raw_path = _saved_file(folder, rec.get("saved_path"), "raw_gz")
    txt_path = _saved_file(folder, rec.get("text_path"), "text")
    if raw_path:
        raw = read_caption_file(raw_path).replace("\x00", "")
        text, cues, segments = parse_captions(raw)
    elif txt_path:
        text = txt_path.read_text(encoding="utf-8").replace("\x00", "")
    if text is None:
        status = "error" if rec.get("error") else "missing"
    else:
        status = "ok" if text else "empty"
    return (
        ident,
        rec.get("caption_file"),
        text,
        len(text or ""),
        cues,
        status,
        caption_language(rec.get("caption_file")),
        json.dumps(segments, ensure_ascii=False) if segments else None,
    )


def load_rows(folder: Path, skip: Iterable[str] = ()) -> Iterator[tuple[Any, ...]]:
    """Bronze rows of the folder's manifest, without the meetings in ``skip``.

    A meeting with no answer yet and one whose saved file is damaged get no row, so they can be asked for again.
    """
    if not (folder / "manifest.jsonl").exists():
        raise FileNotFoundError(f"missing {folder / 'manifest.jsonl'}")
    held = set(skip)
    for ident, rec in read_manifest(folder).items():
        if ident in held:
            continue
        try:
            row = load_row(folder, ident, rec)
        except (OSError, EOFError, UnicodeDecodeError, zlib.error) as exc:
            logger.warning(
                "{}: the saved file can't be read ({})", ident, type(exc).__name__
            )
            continue
        if row[5] != "missing":
            yield row


def load_folder(folder: Path, *, dry_run: bool = False, conn: Any = None) -> int:
    """Load what bronze doesn't hold yet, ``LOAD_PAGE`` meetings at a time; returns how many have text."""
    if dry_run:
        rows = list(load_rows(folder))
        ok = sum(1 for row in rows if row[5] == "ok")
        logger.info(
            "Dry run: {:,} meetings, {:,} with text, in {}", len(rows), ok, folder
        )
        return ok
    from psycopg2.extras import execute_values

    if conn is None:
        from ingestion.news.store import connect

        conn = connect()
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            f"SELECT identifier FROM {TRANSCRIPT_TABLE} WHERE segments IS NOT NULL OR status = 'error'"
        )
        held = [row[0] for row in cur.fetchall()]
    conn.commit()
    total = ok = 0
    page: list[tuple[Any, ...]] = []

    def write() -> None:
        nonlocal total, ok
        with conn.cursor() as cur:
            execute_values(cur, UPSERT_TRANSCRIPT, page, page_size=50)
        conn.commit()
        total += len(page)
        ok += sum(1 for row in page if row[5] == "ok")
        page.clear()

    for row in load_rows(folder, held):
        page.append(row)
        if len(page) >= LOAD_PAGE:
            write()
    if page:
        write()
    logger.success(
        "Loaded {:,} meetings ({:,} with text) into {}", total, ok, TRANSCRIPT_TABLE
    )
    return ok


def main(argv: list[str] | None = None) -> int:
    import sys

    args_in = list(sys.argv[1:] if argv is None else argv)
    if args_in and args_in[0] == "load":
        lp = argparse.ArgumentParser(
            prog="python -m ingestion.internet_archive.captions load",
            description="Load fetched archive.org captions into bronze.bronze_internet_archive_transcript.",
        )
        lp.add_argument("folder", type=Path)
        lp.add_argument("--dry-run", action="store_true")
        largs = lp.parse_args(args_in[1:])
        load_folder(largs.folder, dry_run=largs.dry_run)
        return 0

    parser = argparse.ArgumentParser(
        prog="python -m ingestion.internet_archive.captions",
        description="Fetch free SRT/VTT captions from archive.org for matched meetings.",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--jurisdiction-id", action="append", default=[])
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    args = parser.parse_args(args_in)

    targets = query_targets(args.jurisdiction_id, args.limit)
    summary = fetch_many(targets, args.out, delay=args.delay)
    logger.success(
        "Done: {:,} asked for, {:,} with text", summary.asked, summary.with_text
    )
    return 3 if summary.stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
