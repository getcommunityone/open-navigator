"""LocalView v27 from Harvard Dataverse into bronze (#2500).

LocalView (Barari, Simko & Reece; doi:10.7910/DVN/NJTBEM; CC0 1.0) publishes, since version 27 (2026-12-07), one
metadata parquet (``meta_localview.parquet``, 308,637 meetings 2008 to 2026-06) plus three tar files of plain-text
YouTube captions named ``<channel_id>__<id>.txt.gz`` (each file gzipped; the codebook says ``.txt``). The older yearly ``meetings.YYYY.parquet`` files that
``ingestion.localview.events`` reads are gone from the release, and our copy was lost (#1620).

Two steps, each idempotent and resumable:

* ``--meta``: upsert the meetings into ``bronze.bronze_events_localview``. New meetings are inserted; a meeting we
  already hold keeps its row. The video-to-channel mapping goes to ``intermediate.int_localview_youtube_video_channels``.
* ``--transcripts``: stream each tar from Dataverse (nothing is written to disk) into
  ``bronze.bronze_event_youtube_transcript`` with ``transcript_source = 'localview'``. Files saying
  "<No transcript available>" or under 100 characters are skipped, an existing transcript is never overwritten, and
  the run stops when Windows C: (where WSL's disk grows) has less than ``--min-free-gb`` free.

Requests identify as ``open-navigator``. The metadata file is checked against Dataverse's md5.

Usage:
    python -m ingestion.localview.dataverse --meta --dry-run
    python -m ingestion.localview.dataverse --meta
    python -m ingestion.localview.dataverse --transcripts --limit 200 --dry-run
    python -m ingestion.localview.dataverse --transcripts --parts 1,2,3 --min-free-gb 20
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import tarfile
import time
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from loguru import logger
from sqlalchemy import text
from sqlalchemy.engine import Engine

from ingestion.localview.events import infer_jurisdiction_type
from ingestion.openpublica.load import c_drive_free_gb
from ingestion.pgutil import get_engine

DOI = "doi:10.7910/DVN/NJTBEM"
API = "https://dataverse.harvard.edu/api"
USER_AGENT = "open-navigator (civic meeting research; https://www.communityone.com)"
CACHE_DIR = Path(__file__).resolve().parents[5] / "data" / "cache" / "localview" / "dataverse_v27"
NO_TRANSCRIPT = "<No transcript available>"
MIN_CHARS = 100

STATE_FIPS = {
    "01": "AL", "02": "AK", "04": "AZ", "05": "AR", "06": "CA", "08": "CO", "09": "CT", "10": "DE", "11": "DC",
    "12": "FL", "13": "GA", "15": "HI", "16": "ID", "17": "IL", "18": "IN", "19": "IA", "20": "KS", "21": "KY",
    "22": "LA", "23": "ME", "24": "MD", "25": "MA", "26": "MI", "27": "MN", "28": "MS", "29": "MO", "30": "MT",
    "31": "NE", "32": "NV", "33": "NH", "34": "NJ", "35": "NM", "36": "NY", "37": "NC", "38": "ND", "39": "OH",
    "40": "OK", "41": "OR", "42": "PA", "44": "RI", "45": "SC", "46": "SD", "47": "TN", "48": "TX", "49": "UT",
    "50": "VT", "51": "VA", "53": "WA", "54": "WV", "55": "WI", "56": "WY", "72": "PR",
}
STATE_NAME = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan",
    "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York", "NC": "North Carolina",
    "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania",
    "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas",
    "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin",
    "WY": "Wyoming", "PR": "Puerto Rico",
}
# Census place-name suffixes ("Aurora city", "Hempstead town") dropped for the display name.
_PLACE_SUFFIX = re.compile(r"\s+(city|town|village|borough|township|CDP|municipality|city and borough)$", re.IGNORECASE)
_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$")
_TRANSCRIPT_NAME = re.compile(r"(?:^|/)([^/]+?)__([^/]+?)\.txt(\.gz)?$")


# --- pure helpers (unit-tested) ---------------------------------------------------------------------------------


def duration_minutes(iso: str | None) -> float | None:
    """ISO 8601 duration ("PT1H37M2S") to minutes, or None."""
    m = _DURATION.match((iso or "").strip())
    if not m or not any(m.groups()):
        return None
    d, h, mi, s = (float(g) if g else 0.0 for g in m.groups())
    return round(d * 1440 + h * 60 + mi + s / 60, 2)


def _blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _int(v: Any) -> int | None:
    try:
        return None if _blank(v) else int(float(v))
    except (TypeError, ValueError):
        return None


def _ts(v: Any) -> datetime | None:
    if _blank(v):
        return None
    if isinstance(v, datetime):
        return v
    try:
        return datetime.fromisoformat(str(v).strip())
    except ValueError:
        return None


def meta_row(r: dict[str, Any], now: datetime | None = None) -> dict[str, Any] | None:
    """One ``meta_localview.parquet`` row as a ``bronze_events_localview`` row, or None without a video id."""
    vid = (r.get("id") or "").strip()
    if not vid:
        return None
    st_fips, place = pick_place(r.get("st_fips"), r.get("predicted_st_fips"), r.get("place_names"))
    state_code = STATE_FIPS.get(st_fips[:2]) if st_fips else None
    place_short = _PLACE_SUFFIX.sub("", place) if place else None
    gov = (r.get("government_type") or "").strip() or None
    meeting = _ts(r.get("meeting_date"))
    title = (r.get("title") or "").strip()
    return {
        "event_date": meeting,
        "jurisdiction_name": place_short,
        "jurisdiction_type": infer_jurisdiction_type(gov) if gov and gov.upper() != "UNKNOWN" else "unknown",
        "city": place_short,
        "city_name": place_short,
        "state_code": state_code,
        "state": STATE_NAME.get(state_code) if state_code else None,
        "meeting_type": gov,
        "title": title[:500] or None,
        "video_url": f"https://www.youtube.com/watch?v={vid}",
        "datasource": "localview",
        "datasource_id": vid,
        "loaded_at": now or datetime.now(UTC),
        "st_fips": st_fips,
        "place_govt": gov,
        "vid_title": title or None,
        "vid_desc": r.get("description") or None,
        "vid_length_min": duration_minutes(r.get("duration")),
        "vid_upload_date": _ts(r.get("published_at")),
        "vid_views": _int(r.get("view_count")),
        "vid_likes": _int(r.get("like_count")),
        "vid_comments": _int(r.get("comment_count")),
        "meeting_date_raw": str(r.get("meeting_date")) if not _blank(r.get("meeting_date")) else None,
        "channel_id": (r.get("channel_id") or "").strip() or None,
    }


def pick_place(st_fips: Any, predicted: Any, place_names: Any) -> tuple[str | None, str | None]:
    """One place for a meeting. LocalView lists several for a multi-place video ("41059; 4175650" with
    "Umatilla County; Umatilla city") and gives its best guess in ``predicted_st_fips``: use that one, with the place
    name in the same position; otherwise the first."""
    fips = [f.strip() for f in str(st_fips or "").split(";") if f.strip()]
    names = [n.strip() for n in str(place_names or "").split(";") if n.strip()]
    guess = str(predicted or "").strip()
    if not fips:
        return (guess or None), (names[0] if names else None)
    i = fips.index(guess) if guess in fips else 0
    return fips[i], (names[i] if i < len(names) else (names[0] if names else None))


def transcript_name(member: str) -> tuple[str, str] | None:
    """``<channel_id>__<id>.txt`` or ``.txt.gz`` (any folder) to (channel_id, video_id), or None for other members."""
    m = _TRANSCRIPT_NAME.search(member)
    return (m.group(1), m.group(2)) if m else None


def member_text(name: str, data: bytes) -> str:
    """A tar member's text: v27 gzips each transcript (``.txt.gz``), which the codebook doesn't say."""
    if name.endswith(".gz"):
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def usable_transcript(raw: str) -> str | None:
    """The transcript text, or None when LocalView has none or it is too short to be a meeting."""
    t = (raw or "").strip()
    if not t or t.startswith(NO_TRANSCRIPT) or len(t) < MIN_CHARS:
        return None
    return t


# --- Dataverse ----------------------------------------------------------------------------------------------------


def _client() -> httpx.Client:
    return httpx.Client(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=httpx.Timeout(120.0))


def dataverse_files(client: httpx.Client) -> dict[str, dict[str, Any]]:
    """filename -> {id, size, md5} for the latest published version."""
    r = client.get(f"{API}/datasets/:persistentId/", params={"persistentId": DOI})
    r.raise_for_status()
    v = r.json()["data"]["latestVersion"]
    logger.info("LocalView version {} released {}", v.get("versionNumber"), v.get("releaseTime"))
    out = {}
    for f in v["files"]:
        df = f["dataFile"]
        out[df["filename"]] = {"id": df["id"], "size": df.get("filesize"), "md5": df.get("md5")}
    return out


def ensure_meta(client: httpx.Client, files: dict[str, dict[str, Any]]) -> Path:
    """The metadata parquet in the cache, downloaded (and md5-checked) when missing or stale."""
    info = files["meta_localview.parquet"]
    path = CACHE_DIR / "meta_localview.parquet"
    if path.exists() and hashlib.md5(path.read_bytes()).hexdigest() == info["md5"]:
        return path
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with client.stream("GET", f"{API}/access/datafile/{info['id']}") as r:
        r.raise_for_status()
        with path.open("wb") as fh:
            for chunk in r.iter_bytes():
                fh.write(chunk)
    got = hashlib.md5(path.read_bytes()).hexdigest()
    if info["md5"] and got != info["md5"]:
        raise RuntimeError(f"meta_localview.parquet md5 {got} != Dataverse {info['md5']}")
    return path


# --- bronze -------------------------------------------------------------------------------------------------------

_META_COLS = [
    "event_date", "jurisdiction_name", "jurisdiction_type", "city", "city_name", "state_code", "state",
    "meeting_type", "title", "video_url", "datasource", "datasource_id", "loaded_at", "st_fips", "place_govt",
    "vid_title", "vid_desc", "vid_length_min", "vid_upload_date", "vid_views", "vid_likes", "vid_comments",
    "meeting_date_raw",
]
INSERT_MEETING = text(
    f"INSERT INTO bronze.bronze_events_localview ({', '.join(_META_COLS)}) "
    f"VALUES ({', '.join(':' + c for c in _META_COLS)}) "
    "ON CONFLICT (datasource_id) DO NOTHING"
)
UPSERT_CHANNEL = text(
    "INSERT INTO intermediate.int_localview_youtube_video_channels (video_id, youtube_url, channel_id, fetched_at) "
    "VALUES (:video_id, :youtube_url, :channel_id, :fetched_at) "
    "ON CONFLICT (video_id) DO UPDATE SET channel_id = EXCLUDED.channel_id, "
    "youtube_url = COALESCE(EXCLUDED.youtube_url, intermediate.int_localview_youtube_video_channels.youtube_url)"
)
# Never overwrite a transcript we hold; fill a row that has none (an empty or tombstoned row).
UPSERT_TRANSCRIPT = text(
    "INSERT INTO bronze.bronze_event_youtube_transcript "
    "(video_id, raw_text, language, is_auto_generated, transcript_source, has_transcript, created_at, last_updated) "
    "VALUES (:video_id, :raw_text, 'en', true, 'localview', true, now(), now()) "
    "ON CONFLICT (video_id) DO UPDATE SET raw_text = EXCLUDED.raw_text, transcript_source = 'localview', "
    "has_transcript = true, is_auto_generated = true, last_updated = now() "
    "WHERE length(coalesce(bronze.bronze_event_youtube_transcript.raw_text, '')) < " + str(MIN_CHARS)
)


def _batches(rows: Iterable[dict[str, Any]], size: int) -> Iterator[list[dict[str, Any]]]:
    buf: list[dict[str, Any]] = []
    for r in rows:
        buf.append(r)
        if len(buf) >= size:
            yield buf
            buf = []
    if buf:
        yield buf


def load_meta(path: Path, engine: Engine | None, limit: int | None = None) -> tuple[int, int]:
    """Insert the release's meetings (existing rows untouched). Returns (rows read, rows inserted)."""
    import pyarrow.parquet as pq

    now = datetime.now(UTC)
    table = pq.read_table(path)
    rows = [m for r in table.to_pylist() if (m := meta_row(r, now))]
    if limit:
        rows = rows[:limit]
    inserted = 0
    if engine is None:
        logger.info("dry run: {:,} meetings read; first: {}", len(rows), rows[0] if rows else None)
        return len(rows), 0
    for batch in _batches(rows, 2000):
        with engine.begin() as conn:
            res = conn.execute(INSERT_MEETING, [{c: r[c] for c in _META_COLS} for r in batch])
            inserted += res.rowcount or 0
            conn.execute(
                UPSERT_CHANNEL,
                [
                    {"video_id": r["datasource_id"], "youtube_url": r["video_url"], "channel_id": r["channel_id"],
                     "fetched_at": now}
                    for r in batch if r["channel_id"]
                ],
            )
    logger.success("{:,} LocalView meetings read, {:,} new in bronze_events_localview", len(rows), inserted)
    return len(rows), inserted


def _have_text(engine: Engine) -> set[str]:
    with engine.connect() as conn:
        return {
            r[0]
            for r in conn.execute(
                text("SELECT video_id FROM bronze.bronze_event_youtube_transcript "
                     f"WHERE length(coalesce(raw_text, '')) >= {MIN_CHARS}")
            )
        }


class _StreamReader:
    """A file-like view over an httpx byte stream, for tarfile's streaming mode."""

    def __init__(self, it: Iterator[bytes]) -> None:
        self._it, self._buf = it, b""

    def _next_chunk(self) -> bytes:
        return next(self._it)

    def read(self, n: int = -1) -> bytes:
        while n < 0 or len(self._buf) < n:
            try:
                self._buf += self._next_chunk()
            except StopIteration:
                break
        if n < 0:
            out, self._buf = self._buf, b""
        else:
            out, self._buf = self._buf[:n], self._buf[n:]
        return out


class _ResumableDownload(_StreamReader):
    """A Dataverse file as one byte stream that survives dropped connections: on a transport error it reopens the
    download with an HTTP Range request from the byte it had reached (Dataverse redirects to S3, which honours Range),
    up to ``max_retries`` times, waiting longer each time. tarfile never sees the break."""

    def __init__(self, client: httpx.Client, url: str, max_retries: int = 40, sleep=time.sleep) -> None:
        self._client, self._url, self._max, self._sleep = client, url, max_retries, sleep
        self.pos, self.retries = 0, 0
        self._cm = None
        super().__init__(iter(()))
        self._open()

    def _open(self) -> None:
        headers = {"Range": f"bytes={self.pos}-"} if self.pos else {}
        self._cm = self._client.stream("GET", self._url, headers=headers)
        resp = self._cm.__enter__()
        resp.raise_for_status()
        if self.pos and resp.status_code != 206:
            raise RuntimeError(f"server ignored Range from byte {self.pos} (HTTP {resp.status_code})")
        self._it = resp.iter_bytes(1 << 20)

    def close(self) -> None:
        if self._cm is not None:
            self._cm.__exit__(None, None, None)
            self._cm = None

    def _next_chunk(self) -> bytes:
        while True:
            try:
                chunk = next(self._it)
                self.pos += len(chunk)
                return chunk
            except StopIteration:
                raise
            except httpx.TransportError as e:
                self.retries += 1
                self.close()
                if self.retries > self._max:
                    raise
                wait = min(120, 5 * self.retries)
                logger.warning("Dataverse stream dropped at byte {:,} ({}); resuming in {} s (retry {}/{})",
                               self.pos, type(e).__name__, wait, self.retries, self._max)
                self._sleep(wait)
                self._open()


def load_transcripts(
    client: httpx.Client, files: dict[str, dict[str, Any]], parts: list[int], engine: Engine | None,
    limit: int | None, min_free_gb: float,
) -> dict[str, int]:
    """Stream the transcript tars into bronze. Returns counters."""
    have = _have_text(engine) if engine is not None else set()
    logger.info("{:,} transcripts already held", len(have))
    stats = {"files": 0, "loaded": 0, "already_held": 0, "no_transcript": 0}
    buf: list[dict[str, Any]] = []

    def flush() -> None:
        if buf and engine is not None:
            with engine.begin() as conn:
                conn.execute(UPSERT_TRANSCRIPT, buf)
        buf.clear()

    for part in parts:
        info = files[f"transcripts_localview_part{part}.tar"]
        logger.info("part {}: streaming {:.2f} GB from Dataverse", part, (info["size"] or 0) / 1e9)
        src = _ResumableDownload(client, f"{API}/access/datafile/{info['id']}")
        try:
            with tarfile.open(fileobj=src, mode="r|") as tar:
                for member in tar:
                    names = transcript_name(member.name) if member.isfile() else None
                    if not names:
                        continue
                    stats["files"] += 1
                    vid = names[1]
                    if vid in have:
                        stats["already_held"] += 1
                        continue
                    fh = tar.extractfile(member)
                    body = usable_transcript(member_text(member.name, fh.read()) if fh else "")
                    if body is None:
                        stats["no_transcript"] += 1
                        continue
                    buf.append({"video_id": vid, "raw_text": body})
                    have.add(vid)
                    stats["loaded"] += 1
                    if len(buf) >= 500:
                        flush()
                    if stats["loaded"] % 5000 == 0:
                        free = c_drive_free_gb()
                        logger.info("part {}: {:,} files, {:,} loaded; C: {} GB free", part, stats["files"],
                                    stats["loaded"], f"{free:.1f}" if free is not None else "?")
                        if free is not None and free < min_free_gb:
                            flush()
                            logger.warning("Stopping: {:.1f} GB free on C: (< {} GB). Re-run to resume.",
                                           free, min_free_gb)
                            return stats
                    if limit and stats["loaded"] >= limit:
                        flush()
                        return stats
        finally:
            src.close()
        flush()
        logger.success("part {} done ({} reconnects): {}", part, src.retries, stats)
    return stats


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--meta", action="store_true", help="Insert the release's meetings into bronze_events_localview.")
    p.add_argument("--transcripts", action="store_true", help="Stream the caption tars into the transcript table.")
    p.add_argument("--parts", default="1,2,3", help="Transcript tar parts to stream (default 1,2,3).")
    p.add_argument("--limit", type=int, default=None, help="Stop after this many rows (testing).")
    p.add_argument("--dry-run", action="store_true", help="Read and report; write nothing.")
    p.add_argument("--min-free-gb", type=float, default=20.0, help="Stop when Windows C: has less free (default 20).")
    return p


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if not (args.meta or args.transcripts):
        build_parser().error("give --meta and/or --transcripts")
    engine = None if args.dry_run else get_engine()
    with _client() as client:
        files = dataverse_files(client)
        if args.meta:
            load_meta(ensure_meta(client, files), engine, args.limit)
        if args.transcripts:
            free = c_drive_free_gb()
            if not args.dry_run and free is not None and free < args.min_free_gb:
                logger.warning("Not starting: {:.1f} GB free on C: (< {} GB)", free, args.min_free_gb)
                return
            stats = load_transcripts(
                client, files, [int(x) for x in args.parts.split(",") if x.strip()], engine, args.limit,
                args.min_free_gb,
            )
            logger.success("transcripts: {}", stats)


if __name__ == "__main__":
    main()
