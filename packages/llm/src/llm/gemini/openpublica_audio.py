"""Pass 1 audio for meetings that have no YouTube copy: OpenPublica's archive.org recording (#3217).

Pass 1 (``llm.gemini.audio_extract transcribe``) hands Gemini a YouTube URL. An OpenPublica meeting
(``video_id`` = ``openpublica:<meeting_id>``) has none, but OpenPublica keeps a copy of the government's recording on
archive.org (``bronze.bronze_openpublica_meeting.video_url``). For such a meeting the batch entry carries
``media_url`` and this module:

1. downloads the audio only, politely: the smallest MP3 derivative archive.org lists for the item (its metadata API),
   else the recording file itself, whose audio is then extracted locally and the video deleted (#3552); only a stream
   (HLS ``.m3u8``) or a host that gives no file is read through ffmpeg remotely. The government's own page (Granicus,
   CivicClerk, ``fallback_url``) is read only when archive.org has no copy (AGENTS.md "Public meeting platforms");
2. cuts it into the same slices Pass 1 sends for YouTube (ffmpeg, mono 16 kHz MP3);
3. uploads each slice to the Gemini Files API, which the Interactions request names by ``uri``, and deletes the upload
   once the slice's reply is in;
4. deletes the local audio when the meeting is done.

Requests identify as ``open-navigator``, go one at a time, and a 403 or a second 429 stops the download (AGENTS.md
"Scraping"). A 5xx (a gateway or server blip) is tried again a few times with growing waits, and a download never takes
the disk below :data:`MIN_FREE_BYTES` (#3552). Nothing here is paid: uploads are free, and the paid request, its cap
and its accounting stay in ``audio_extract.run_transcribe``.

It also holds the batch's duplicate rule: an OpenPublica meeting with a YouTube copy on the same place and date, read
already or in the same list, is skipped, so a meeting is read once and from YouTube first.

Usage (writes a batch meetings file for the scorer's kept OpenPublica meetings of one topic; read-only)::

    python -m llm.gemini.openpublica_audio meetings \\
        --scores data/cache/side_vote_score/al-all-years.jsonl --topic-id 100001 \\
        --out data/cache/gemini_audio/al-dc-op-meetings.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from loguru import logger

USER_AGENT = "open-navigator (+https://github.com/getcommunityone/open-navigator; public meeting record)"
OPENPUBLICA_PREFIX = "openpublica:"
#: archive.org file formats that are audio only, smallest first once sizes are compared.
ARCHIVE_AUDIO_FORMATS = ("VBR MP3", "MP3", "64Kbps MP3", "128Kbps MP3", "Ogg Vorbis")
#: The slice sent to Gemini: mono 16 kHz (what Gemini downsamples audio to anyway), as MP3.
SLICE_MIME = "audio/mp3"
SLICE_ARGS = ("-vn", "-ac", "1", "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "32k")
#: A 429 waits at most this long (its Retry-After, else this) and is tried once more; a second 429 stops.
MAX_429_WAIT_S = 120
FILE_ACTIVE_WAIT_S = 300
UPLOAD_RETRIES = 2


#: A 5xx from archive.org or a government host (a gateway or server blip, #3552) is tried again after each of these
#: waits in turn, one request at a time; after the last one the error fails the meeting.
SERVER_ERROR_STATUSES = frozenset({500, 502, 503, 504})
SERVER_ERROR_WAITS_S = (30, 90, 180)
SERVER_ERROR_RETRIES = len(SERVER_ERROR_WAITS_S)
#: A download never leaves less than this free on the work dir's disk (#3552: the machine's C: is nearly full).
MIN_FREE_BYTES = 20 * 10**9
#: A URL whose path ends in one of these is a file: it is downloaded (with resume) and its audio extracted locally.
MEDIA_FILE_SUFFIXES = (
    ".mp4",
    ".m4v",
    ".mov",
    ".webm",
    ".mkv",
    ".mpg",
    ".mpeg",
    ".mp3",
    ".m4a",
    ".wav",
    ".ogg",
)


class DownloadRefused(RuntimeError):
    """The host said no (403, or 429 twice): stop, never retry harder (AGENTS.md "Scraping")."""


class DiskSpaceLow(RuntimeError):
    """A download would leave less than :data:`MIN_FREE_BYTES` free: the meeting fails, nothing is written."""


class TooLarge(RuntimeError):
    """The host lists the file as larger than the caller's ``max_bytes``: nothing was downloaded (#4127)."""


def free_bytes(path: Path) -> int:
    """Free bytes on the filesystem that holds ``path``."""
    return shutil.disk_usage(path).free


def check_disk_space(dest_dir: Path, need_bytes: int | None) -> None:
    """Raise :class:`DiskSpaceLow` when writing ``need_bytes`` more into ``dest_dir`` would leave less than
    :data:`MIN_FREE_BYTES` free (an unknown size counts as 0: the disk must already have the margin)."""
    free = free_bytes(dest_dir)
    need = max(int(need_bytes or 0), 0)
    if free - need < MIN_FREE_BYTES:
        raise DiskSpaceLow(
            f"not downloading {need / 1e9:.1f} GB into {dest_dir}: {free / 1e9:.1f} GB free, "
            f"and at least {MIN_FREE_BYTES / 1e9:.0f} GB must stay free"
        )


def is_direct_media_url(url: str | None) -> bool:
    """True for a link to a recording file (``.mp4``, ``.mp3``, ...), False for a stream (``.m3u8``) or a page."""
    if not url:
        return False
    return Path(urlparse(url).path).suffix.lower() in MEDIA_FILE_SUFFIXES


def is_openpublica(video_id: str | None) -> bool:
    return bool(video_id) and str(video_id).startswith(OPENPUBLICA_PREFIX)


def archive_identifier(url: str | None) -> str | None:
    """The archive.org item of a ``https://archive.org/download/<item>/<file>`` (or ``/details/<item>``) URL."""
    if not url:
        return None
    p = urlparse(url)
    if (p.hostname or "").lower() not in ("archive.org", "www.archive.org"):
        return None
    parts = [x for x in p.path.split("/") if x]
    if len(parts) >= 2 and parts[0] in ("download", "details"):
        return parts[1]
    return None


#: An archive.org identifier: letters, digits, dot, dash and underscore (archive.org's own rule for item names).
_ARCHIVE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def archive_item_url(identifier: str) -> str:
    """The ``https://archive.org/details/<item>`` URL for an archive.org identifier (``--archive-item``, #3119).

    :func:`download_audio` reads that item's file list from ``archive.org/metadata/<item>`` and downloads its smallest
    audio derivative. Raises ``ValueError`` for anything that isn't a bare identifier (a URL, a path, spaces)."""
    ident = (identifier or "").strip()
    if not _ARCHIVE_ID.match(ident):
        raise ValueError(f"not an archive.org identifier: {identifier!r}")
    return f"https://archive.org/details/{ident}"


def diarization_route(media_url: str | None) -> str | None:
    """The route a Pass 1 read took (web_docs/docs/development/diarization-rollout.md, #3118): ``youtube_url`` with no
    recording given, ``archive_audio`` for an archive.org recording, and ``None`` for any other recording (a
    government's own file or stream, or one saved by hand), which the route table doesn't name."""
    if not media_url:
        return "youtube_url"
    if archive_identifier(media_url) is not None:
        return "archive_audio"
    return None


def pick_audio_file(files: Sequence[dict[str, Any]]) -> dict[str, Any] | None:
    """The smallest audio-only file an archive.org item lists (its MP3 derivative, usually), or ``None``."""
    audio = [
        f for f in files if f.get("format") in ARCHIVE_AUDIO_FORMATS and f.get("name")
    ]

    def size(f: dict[str, Any]) -> float:
        try:
            return float(f.get("size") or math.inf)
        except (TypeError, ValueError):
            return math.inf

    return min(audio, key=size) if audio else None


def _retry_wait(resp: httpx.Response) -> float:
    try:
        return min(
            float(resp.headers.get("retry-after") or MAX_429_WAIT_S), MAX_429_WAIT_S
        )
    except ValueError:
        return MAX_429_WAIT_S


def _refusal(resp: httpx.Response, url: str, attempt: int) -> float | None:
    """``None`` when the response is no refusal; raises on a 403 or a second 429; else the seconds to wait first."""
    host = urlparse(url).hostname
    if resp.status_code == 403:
        raise DownloadRefused(f"403 from {host}: stopping")
    if resp.status_code != 429:
        return None
    if attempt == 2:
        raise DownloadRefused(f"429 twice from {host}: stopping")
    wait = _retry_wait(resp)
    logger.warning("429 from {}: waiting {:.0f}s, then one more try", host, wait)
    return wait


class _Tries:
    """The 429s and 5xx answers one request has had so far (requests go one at a time, so this is per call)."""

    def __init__(self) -> None:
        self.refusal_attempt = 1
        self.server_errors = 0


def _wait_before_retry(resp: httpx.Response, url: str, tries: _Tries) -> float | None:
    """Seconds to wait before asking for ``url`` again, or ``None`` to go on with ``resp`` (a success, or an error with
    no try left, which the caller raises). A 403 or a second 429 raises :class:`DownloadRefused`; a 5xx is tried again
    after each of :data:`SERVER_ERROR_WAITS_S` (longer if the host's Retry-After asks for it)."""
    wait = _refusal(resp, url, tries.refusal_attempt)
    if wait is not None:
        tries.refusal_attempt += 1
        return wait
    if (
        resp.status_code not in SERVER_ERROR_STATUSES
        or tries.server_errors >= SERVER_ERROR_RETRIES
    ):
        return None
    wait = float(SERVER_ERROR_WAITS_S[tries.server_errors])
    if resp.headers.get("retry-after"):
        wait = max(wait, _retry_wait(resp))
    tries.server_errors += 1
    logger.warning(
        "{} from {}: waiting {:.0f}s, then trying again ({} of {})",
        resp.status_code,
        urlparse(url).hostname,
        wait,
        tries.server_errors,
        SERVER_ERROR_RETRIES,
    )
    return wait


def _raise_for_status(resp: httpx.Response) -> None:
    """``raise_for_status`` with the body read first, so whoever handles the error can read ``.text`` of a streamed
    response (#3552: an unread 502 raised ``ResponseNotRead`` in the batch's error handler and ended the batch)."""
    if resp.is_error:
        try:
            resp.read()
        except httpx.HTTPError:
            pass  # the body is lost; the status code still says what happened
        resp.raise_for_status()


def _get(client: httpx.Client, url: str, **kw: Any) -> httpx.Response:
    """One polite GET: a 429 waits (Retry-After, at most :data:`MAX_429_WAIT_S`) and is tried once more; a 403 or a
    second 429 raises :class:`DownloadRefused`; a 5xx is tried again after growing waits (#3552), and the last 5xx is
    returned for the caller to raise."""
    tries = _Tries()
    while True:
        resp = client.get(url, **kw)
        wait = _wait_before_retry(resp, url, tries)
        if wait is None:
            return resp
        time.sleep(wait)


#: A download archive.org drops part way resumes from the byte it reached, at most this many times (#3231).
MAX_RESUMES = 3
RESUME_WAIT_S = 15
#: Downloaded audio shorter than this share of the length archive.org lists for the file is incomplete (#3231).
MIN_LENGTH_SHARE = 0.95
#: ...and audio shorter than this share of the meeting's listed minutes (a looser check: listed lengths can be off).
MIN_LISTED_SHARE = 0.8


def _stream_to(client: httpx.Client, url: str, dest: Path) -> Path:
    """Stream ``url`` to ``dest``: one request at a time, 403/429/5xx handled as in :func:`_get`. A connection the host
    drops part way is resumed from the last byte with an HTTP Range request, after a wait, at most :data:`MAX_RESUMES`
    times; the file must end at the size the host announced. Once the size is known, a file that would leave less than
    :data:`MIN_FREE_BYTES` free is refused (:class:`DiskSpaceLow`) before a byte is written."""
    written = 0
    total: int | None = None
    resumes = 0
    tries = _Tries()
    fh = dest.open("wb")
    try:
        while True:
            headers = {"Range": f"bytes={written}-"} if written else {}
            try:
                with client.stream("GET", url, headers=headers) as resp:
                    wait = _wait_before_retry(resp, url, tries)
                    if wait is not None:
                        resp.close()  # never hold the connection open while waiting
                        time.sleep(wait)
                        continue
                    _raise_for_status(resp)
                    if written and resp.status_code != 206:
                        fh.close()  # the host ignored the range: start the file over
                        fh = dest.open("wb")
                        written = 0
                    if total is None and not written:
                        length = resp.headers.get("content-length")
                        total = int(length) if length and length.isdigit() else None
                        check_disk_space(dest.parent, total)
                    for chunk in (
                        resp.iter_bytes()
                    ):  # as received, so a drop loses nothing already sent
                        fh.write(chunk)
                        written += len(chunk)
                if total is not None and written < total:
                    raise httpx.RemoteProtocolError(
                        f"ended at {written} of {total} bytes"
                    )
                return dest
            except (
                httpx.RemoteProtocolError,
                httpx.ReadError,
                httpx.ReadTimeout,
            ) as err:
                if resumes >= MAX_RESUMES:
                    raise RuntimeError(
                        f"download incomplete after {resumes} resumes: {err}"
                    ) from err
                resumes += 1
                logger.warning(
                    "{} dropped at {:,} bytes ({}); resuming in {}s ({} of {})",
                    urlparse(url).hostname,
                    written,
                    err,
                    RESUME_WAIT_S * resumes,
                    resumes,
                    MAX_RESUMES,
                )
                time.sleep(RESUME_WAIT_S * resumes)
    finally:
        fh.close()


def archive_length_seconds(value: Any) -> float | None:
    """archive.org's ``length`` of a file ("2963.27", "49:23" or "1:02:03") in seconds, or ``None``."""
    if value in (None, ""):
        return None
    try:
        parts = [float(x) for x in str(value).split(":")]
    except ValueError:
        return None
    secs = 0.0
    for x in parts:
        secs = secs * 60 + x
    return secs or None


def check_complete(
    path: Path, expected_seconds: float | None, share: float, what: str
) -> None:
    """Raise when the audio at ``path`` is shorter than ``share`` of ``expected_seconds``: a download that stopped
    early is never transcribed as if it were the whole meeting (#3231)."""
    if not expected_seconds:
        return
    got = probe_seconds(path)
    if got is not None and got < share * expected_seconds:
        raise RuntimeError(
            f"download incomplete: the audio is {got:.0f} s, {what} is {expected_seconds:.0f} s"
        )


def check_media_url(client: httpx.Client, url: str) -> None:
    """Before ffmpeg reads a remote recording: one GET of its headers only (closed before the body), under the same
    403/429 rule, refusing anything that is not audio or video (a meeting's HTML page, a JSON listing). ffmpeg then
    reads the file itself, one connection at a time."""
    tries = _Tries()
    while True:
        with client.stream("GET", url) as resp:
            wait = _wait_before_retry(resp, url, tries)
            if wait is None:
                _raise_for_status(resp)
                kind = (
                    resp.headers.get("content-type", "").split(";")[0].strip().lower()
                )
                if (
                    not kind.startswith(("audio/", "video/"))
                    and kind
                    not in (
                        "application/octet-stream",
                        "application/mp4",
                        "binary/octet-stream",
                        "application/vnd.apple.mpegurl",  # an HLS stream (.m3u8), read by ffmpeg (#3552)
                        "application/x-mpegurl",
                    )
                ):
                    raise RuntimeError(
                        f"{url} is {kind or 'of no type'}, not a recording"
                    )
                return
        time.sleep(wait)


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError(
            "ffmpeg is not installed: it is needed to cut OpenPublica audio into slices"
        )
    return exe


def _run(cmd: Sequence[str]) -> None:
    proc = subprocess.run(list(cmd), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"{Path(cmd[0]).name} failed ({proc.returncode}): {proc.stderr.strip()[-400:]}"
        )


RECONNECT_ARGS = (
    "-reconnect",
    "1",
    "-reconnect_streamed",
    "1",
    "-reconnect_on_network_error",
    "1",
    "-reconnect_delay_max",
    "30",
)


def audio_from_url(url: str, dest: Path) -> Path:
    """The audio track of a remote recording, read by ffmpeg with the video dropped (one connection, our UA)."""
    _run(
        [
            _ffmpeg(),
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-user_agent",
            USER_AGENT,
            # a dropped connection resumes the same stream, with growing waits, instead of ending the file early
            *RECONNECT_ARGS,
            "-i",
            url,
            *SLICE_ARGS,
            str(dest),
        ]
    )
    return dest


def local_media_path(media_url: str) -> Path | None:
    """A saved file on this machine (an absolute path or a ``file://`` link, #3465), else None for a web link."""
    raw = media_url.removeprefix("file://")
    if "://" in raw or not raw.startswith("/"):
        return None
    path = Path(raw)
    if not path.is_file():
        raise FileNotFoundError(f"saved recording not found: {path}")
    return path


def local_audio(src: Path, dest: Path) -> Path:
    """A saved recording as the reader's audio file: an mp3 is copied, anything else goes through ffmpeg."""
    if src.suffix.lower() == ".mp3":
        shutil.copyfile(src, dest)
        return dest
    _run(
        [
            _ffmpeg(),
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(src),
            *SLICE_ARGS,
            str(dest),
        ]
    )
    return dest


def download_and_extract(
    client: httpx.Client,
    url: str,
    dest_dir: Path,
    *,
    size: int | None = None,
    extract: Callable[[Path, Path], Path] | None = None,
) -> Path:
    """Download the recording file at ``url`` into ``dest_dir`` (:func:`_stream_to`, which resumes a dropped connection
    with Range), extract its audio locally (:func:`local_audio`) and delete the downloaded file (#3552). An mp3 is kept
    as it is. Refused before any request when ``size`` (the host's listed bytes) would take the disk below
    :data:`MIN_FREE_BYTES`; :func:`_stream_to` checks again once the host announces the length."""
    check_disk_space(dest_dir, size)
    suffix = Path(urlparse(url).path).suffix.lower() or ".bin"
    src = dest_dir / ("download" + suffix)
    logger.info(
        "Downloading {} ({} bytes) to extract its audio locally",
        url,
        "unknown" if size is None else f"{size:,}",
    )
    try:
        _stream_to(client, url, src)
        if suffix == ".mp3":
            return src.rename(dest_dir / "audio.mp3")
        return (extract or local_audio)(src, dest_dir / "audio.mp3")
    finally:
        # the video (or a partial download) never stays on disk
        src.unlink(missing_ok=True)


def _listed_size(entry: dict[str, Any] | None) -> int | None:
    try:
        return int((entry or {}).get("size"))
    except (TypeError, ValueError):
        return None


def check_size(size: int | None, max_bytes: int | None) -> None:
    """Raise :class:`TooLarge` when the host lists more than ``max_bytes`` (no limit, or no listed size: go on)."""
    if max_bytes is not None and size is not None and size > max_bytes:
        raise TooLarge(f"{size / 1e6:,.0f} MB is over the {max_bytes / 1e6:,.0f} MB limit")


def download_audio(
    media_url: str,
    dest_dir: Path,
    *,
    fallback_url: str | None = None,
    client: httpx.Client | None = None,
    extract: Callable[[Path, Path], Path] | None = None,
    max_bytes: int | None = None,
) -> Path:
    """Download the meeting's audio into ``dest_dir`` and return its path.

    ``extract`` turns a downloaded video into audio (default: the mp3 Pass 1 reads). With ``max_bytes``, an archive.org
    file listed as larger raises :class:`TooLarge` before it is downloaded (#4127).

    An archive.org ``media_url``: the item's smallest audio derivative, else the recording file itself, downloaded and
    its audio extracted locally (:func:`download_and_extract`, #3552). Only when archive.org has no copy (404, or an item
    with no files) is ``fallback_url`` (the government's own recording) read, the same way; any other archive.org error
    raises. Any other ``media_url`` that names a file (``.mp4``, ``.mp3``, ...) is downloaded the same way; a stream
    (``.m3u8``) or a page that gives no file is read through ffmpeg, checked first (:func:`check_media_url`)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    local = local_media_path(media_url)
    if local is not None:  # a recording a person saved by hand (#3465): no fetch at all
        return local_audio(local, dest_dir / "audio.mp3")
    own = client is None
    client = client or httpx.Client(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=120
    )

    def read_recording(
        url: str,
        expected: float | None = None,
        size: int | None = None,
        *,
        is_file: bool = False,
    ) -> Path:
        if is_file or is_direct_media_url(url):
            out = download_and_extract(
                client, url, dest_dir, size=size, extract=extract
            )
        else:
            check_media_url(client, url)
            logger.info("Reading the audio track of {} (a stream, not a file)", url)
            out = audio_from_url(url, dest_dir / "audio.mp3")
        check_complete(
            out, expected, MIN_LENGTH_SHARE, "archive.org's length for the recording"
        )
        return out

    try:
        item = archive_identifier(media_url)
        if item is None:
            return read_recording(media_url)
        meta = _get(client, f"https://archive.org/metadata/{item}")
        if meta.status_code != 404:
            meta.raise_for_status()
        files = (meta.json() or {}).get("files") if meta.status_code == 200 else None
        if files:
            pick = pick_audio_file(files)
            if pick is not None:
                url = f"https://archive.org/download/{item}/{pick['name']}"
                logger.info(
                    "Downloading {} ({} bytes) from archive.org",
                    pick["name"],
                    pick.get("size"),
                )
                check_size(_listed_size(pick), max_bytes)
                check_disk_space(dest_dir, _listed_size(pick))
                out = _stream_to(
                    client, url, dest_dir / ("source" + Path(pick["name"]).suffix)
                )
                check_complete(
                    out,
                    archive_length_seconds(pick.get("length")),
                    MIN_LENGTH_SHARE,
                    "archive.org's length for it",
                )
                return out
            logger.info(
                "archive.org item {} has no audio derivative: downloading the recording to extract its audio",
                item,
            )
            original = next(
                (
                    f
                    for f in files
                    if f.get("name") == Path(urlparse(media_url).path).name
                ),
                None,
            )
            check_size(_listed_size(original), max_bytes)
            return read_recording(
                media_url,
                archive_length_seconds((original or {}).get("length")),
                _listed_size(original),
                # archive.org lists it: a file, not a stream
                is_file=original is not None,
            )
        if not fallback_url:
            raise RuntimeError(
                f"archive.org has no copy of {item} and no government recording was given"
            )
        logger.warning(
            "archive.org has no copy of {}: reading the government's recording {}",
            item,
            fallback_url,
        )
        return read_recording(fallback_url)
    finally:
        if own:
            client.close()


def probe_seconds(path: Path) -> float | None:
    """The audio's length in seconds (ffprobe), or ``None`` when it can't be read."""
    exe = shutil.which("ffprobe")
    if not exe:
        return None
    proc = subprocess.run(
        [
            exe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float(proc.stdout.strip())
    except ValueError:
        return None


def cut_slice(src: Path, start: int, end: int, dest: Path) -> Path:
    """Seconds ``start``..``end`` of ``src`` as a mono 16 kHz MP3 at ``dest``."""
    _run(
        [
            _ffmpeg(),
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            str(start),
            "-t",
            str(end - start),
            "-i",
            str(src),
            *SLICE_ARGS,
            str(dest),
        ]
    )
    return dest


#: One Gemini client per key, kept for the process: a ``genai.Client`` closes its HTTP client when it is garbage
#: collected, so returning only ``Client(...).files`` left a closed client behind (#3222).
_CLIENTS: dict[str, Any] = {}


def _genai_files(key: str) -> Any:
    from google import genai

    if key not in _CLIENTS:
        _CLIENTS[key] = genai.Client(api_key=key)
    return _CLIENTS[key].files


def upload_audio(
    key: str, path: Path, *, files: Any = None, wait_s: float = FILE_ACTIVE_WAIT_S
) -> tuple[str, str]:
    """Upload one slice to the Gemini Files API under ``key``'s project; ``(name, uri)`` once it is ACTIVE."""
    files = files or _genai_files(key)
    # Retry only the free upload, never an HTTP refusal, activation poll or paid request.
    for attempt in range(UPLOAD_RETRIES + 1):
        try:
            f = files.upload(
                file=str(path),
                config={"mime_type": SLICE_MIME, "display_name": path.name},
            )
            break
        except (
            httpx.RemoteProtocolError,
            httpx.NetworkError,
            httpx.TimeoutException,
        ) as err:
            if attempt == UPLOAD_RETRIES:
                raise
            delay = 2**attempt
            logger.warning(
                "Audio upload interrupted ({}); retrying in {}s ({} of {})",
                type(err).__name__,
                delay,
                attempt + 1,
                UPLOAD_RETRIES,
            )
            time.sleep(delay)
    waited = 0.0
    while _state(f) == "PROCESSING" and waited < wait_s:
        time.sleep(2)
        waited += 2
        f = files.get(name=f.name)
    if _state(f) != "ACTIVE":
        delete_upload(key, f.name, files=files)
        raise RuntimeError(
            f"uploaded audio {f.name} is {_state(f)} after {waited:.0f}s"
        )
    return f.name, f.uri


def _state(f: Any) -> str:
    s = getattr(f, "state", None)
    return str(getattr(s, "name", None) or s or "ACTIVE").upper().replace("STATE_", "")


def delete_upload(key: str, name: str, *, files: Any = None) -> None:
    """Delete an uploaded slice; a failure is logged, never raised (the file expires on its own after 48 hours)."""
    try:
        (files or _genai_files(key)).delete(name=name)
    except Exception as err:  # noqa: BLE001 - a paid reply is never lost over a cleanup call
        logger.warning(
            "Uploaded audio {} not deleted ({}); it expires on its own in 48 hours",
            name,
            err,
        )


class MeetingAudio:
    """One meeting's audio for Pass 1: downloaded once, cut and uploaded a slice at a time, all of it deleted at the end.

    ``slice_input(start, end)`` returns the Interactions input block for that slice and a cleanup to call once the
    slice's request has ended (it deletes the upload and the local slice). :meth:`close` deletes the local audio."""

    def __init__(
        self,
        media_url: str,
        work_dir: Path,
        key: str,
        *,
        fallback_url: str | None = None,
        download: Callable[..., Path] = download_audio,
        files: Any = None,
        listed_seconds: float | None = None,
    ) -> None:
        self.media_url = media_url
        self.work_dir = work_dir
        self.key = key
        self.fallback_url = fallback_url
        self._download = download
        self._files = files
        self.path: Path | None = None
        self.seconds: float | None = None
        self.listed_seconds = listed_seconds
        #: True while a slice's request is sent and unresolved: its upload is then kept (it expires after 48 hours),
        #: since the background interaction may still be reading it.
        self.in_flight = False

    def fetch(self) -> Path:
        if self.path is None:
            self.path = self._download(
                self.media_url, self.work_dir, fallback_url=self.fallback_url
            )
            self.seconds = probe_seconds(self.path)
            listed = self.listed_seconds
            if (
                listed
                and self.seconds is not None
                and self.seconds < MIN_LISTED_SHARE * listed
            ):
                raise RuntimeError(
                    f"download incomplete: the audio is {self.seconds:.0f} s, the meeting is listed at {listed:.0f} s"
                )
            logger.info(
                "Audio ready: {} ({} s)",
                self.path.name,
                None if self.seconds is None else round(self.seconds),
            )
        return self.path

    def slice_input(
        self, start: int, end: int
    ) -> tuple[dict[str, Any], Callable[[], None]]:
        src = self.fetch()
        part = cut_slice(src, start, end, self.work_dir / f"slice-{start:05d}.mp3")
        try:
            name, uri = upload_audio(self.key, part, files=self._files)
        except Exception as err:
            part.unlink(missing_ok=True)
            raise RuntimeError(f"audio upload failed: {err}") from err

        def cleanup() -> None:
            if self.in_flight:
                logger.warning(
                    "Keeping uploaded audio {}: its request is unresolved (it expires in 48 hours)",
                    name,
                )
            else:
                delete_upload(self.key, name, files=self._files)
            part.unlink(missing_ok=True)

        return {"type": "audio", "uri": uri, "mime_type": SLICE_MIME}, cleanup

    def close(self) -> None:
        shutil.rmtree(self.work_dir, ignore_errors=True)


# --- the duplicate guard --------------------------------------------------------------------------------------------
#
# A simple guard until #3218's meeting_key matching lands. OpenPublica's dates are often wrong (owner, 12-11), so a
# YouTube copy is looked for on the same place within DATE_WINDOW_DAYS of any date the meeting carries (its listed
# date, OpenPublica's own, the date said in the meeting, the date in its title). A window match alone proves nothing:
# it is a duplicate only when the spoken lines overlap (OpenPublica's transcript against the read YouTube copy's Pass 1
# transcript), and a real meeting is never skipped on a date. Without that evidence the case is "unclear" and is read
# last, so it is read only when the budget allows.

DATE_WINDOW_DAYS = 3
SHINGLE_WORDS = 6
#: Share of the shorter transcript's 6-word runs found in the other: at or above this the two are the same meeting.
DUPLICATE_OVERLAP = 0.15
#: At or below this they are different meetings (boilerplate such as the pledge and roll call stays well under it).
UNIQUE_OVERLAP = 0.03
MIN_SHINGLES = 200

_MONTHS = {
    m: i
    for i, m in enumerate(
        (
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ),
        start=1,
    )
}
_TITLE_DATE = re.compile(
    r"\b(" + "|".join(_MONTHS) + r")\.?\s+(\d{1,2}),?\s+(\d{4})\b", re.IGNORECASE
)


def _norm_place(place: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (place or "").lower()).strip()


def title_date(title: str | None) -> str | None:
    """The date written in a title ("... - April 28, 2026"), ISO, or ``None``."""
    m = _TITLE_DATE.search(title or "")
    if not m:
        return None
    try:
        return date(
            int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2))
        ).isoformat()
    except ValueError:
        return None


def meeting_dates(m: dict[str, Any]) -> list[date]:
    """Every date a meeting entry carries: ``date`` and ``alt_dates``."""
    out: list[date] = []
    for d in [m.get("date"), *(m.get("alt_dates") or [])]:
        try:
            v = date.fromisoformat(str(d)[:10])
        except ValueError:
            continue
        if v not in out:
            out.append(v)
    return out


def read_youtube_meetings(audio_root: Path) -> list[dict[str, Any]]:
    """The YouTube meetings Pass 2 has read (``passed``/``failed_checks`` rows of the batch progress files in
    ``audio_root``), one row per video, with their place, state, date and Pass 1 transcript file."""
    seen: dict[str, dict[str, Any]] = {}
    for path in sorted(audio_root.glob("*-progress.json")):
        try:
            rows = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        for r in rows if isinstance(rows, list) else []:
            if (
                not isinstance(r, dict)
                or not r.get("video_id")
                or is_openpublica(r.get("video_id"))
            ):
                continue
            if r.get("status") in ("passed", "failed_checks"):
                seen.setdefault(str(r["video_id"]), r)
    return list(seen.values())


def window_matches(
    m: dict[str, Any], youtube: Iterable[dict[str, Any]], days: int = DATE_WINDOW_DAYS
) -> list[dict[str, Any]]:
    """YouTube meetings on the same place and state within ``days`` of any date ``m`` carries."""
    place, state = _norm_place(m.get("place")), str(m.get("state") or "").upper()
    mine = meeting_dates(m)
    out = []
    for y in youtube:
        if (
            _norm_place(y.get("place")) != place
            or str(y.get("state") or "").upper() != state
        ):
            continue
        theirs = meeting_dates(y)
        if any(abs((a - b).days) <= days for a in mine for b in theirs):
            out.append(y)
    return out


def shingles(text: str, n: int = SHINGLE_WORDS) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9']+", (text or "").lower())
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def text_overlap(a: str, b: str) -> float | None:
    """Share of the shorter text's word runs found in the other, or ``None`` when either is too short to judge."""
    sa, sb = shingles(a), shingles(b)
    if min(len(sa), len(sb)) < MIN_SHINGLES:
        return None
    return round(len(sa & sb) / min(len(sa), len(sb)), 4)


def transcript_text(path: str | Path | None) -> str:
    """The spoken text of a Pass 1 transcript file (``abs_sec | speaker | role | name | text`` lines)."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines() if path else []
    except OSError:
        return ""
    return "\n".join(ln.split("|", 4)[4] for ln in lines if ln.count("|") >= 4)


def duplicate_check(
    m: dict[str, Any],
    candidates: Sequence[dict[str, Any]],
    own_text: str | None,
    read_text: Callable[[dict], str],
) -> dict[str, Any]:
    """The guard's decision for one OpenPublica meeting: ``duplicate`` (skip; the spoken lines overlap a read YouTube
    copy in the window), ``unique`` (no YouTube copy in the window, or none whose lines overlap) or ``unclear``
    (a copy in the window but no text, or an overlap in between: read last). With the evidence for the PR."""
    if not candidates:
        return {
            "decision": "unique",
            "reason": f"no read YouTube meeting of this place within {DATE_WINDOW_DAYS} days",
        }
    checked = []
    for y in candidates:
        ov = text_overlap(own_text or "", read_text(y)) if own_text else None
        checked.append(
            {"youtube_id": y["video_id"], "youtube_date": y.get("date"), "overlap": ov}
        )
    best = max(checked, key=lambda c: -1 if c["overlap"] is None else c["overlap"])
    if best["overlap"] is not None and best["overlap"] >= DUPLICATE_OVERLAP:
        decision = "duplicate"
    elif all(
        c["overlap"] is not None and c["overlap"] <= UNIQUE_OVERLAP for c in checked
    ):
        decision = "unique"
    else:
        decision = "unclear"
    return {
        "decision": decision,
        "youtube_id": best["youtube_id"],
        "candidates": checked,
    }


def order_by_duplicate_guard(
    meetings: Sequence[dict[str, Any]], youtube_read: Sequence[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Apply the guard in the batch: returns (to read, in order with the unclear ones last; skipped duplicates;
    unclear ones). An entry's ``duplicate_check`` (written by ``meetings`` with the text evidence) decides; an entry
    without one that has a YouTube copy in the window, read or in the same list, is unclear (a date alone never skips)."""
    youtube = list(youtube_read) + [
        m for m in meetings if not is_openpublica(m.get("video_id"))
    ]
    clear: list[dict[str, Any]] = []
    unclear: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for m in meetings:
        if not is_openpublica(m.get("video_id")):
            clear.append(m)
            continue
        check = m.get("duplicate_check") or {}
        decision = check.get("decision")
        if decision is None:
            near = window_matches(m, youtube)
            decision = "unclear" if near else "unique"
            if near:
                m = {
                    **m,
                    "duplicate_check": {
                        "decision": "unclear",
                        "youtube_id": near[0]["video_id"],
                        "reason": "a YouTube copy in the date window, no text checked",
                    },
                }
        if decision == "duplicate":
            dropped.append(m)
        elif decision == "unclear":
            unclear.append(m)
        else:
            clear.append(m)
    return clear + unclear, dropped, unclear


# --- the meetings file ----------------------------------------------------------------------------------------------


def scored_openpublica_ids(rows: Iterable[dict[str, Any]], topic_id: int) -> list[str]:
    """OpenPublica meeting ids the scorer kept (``predicted`` read) for ``topic_id``, highest score first."""
    best: dict[str, float] = {}
    for r in rows:
        vid = str(r.get("video_id") or "")
        if (
            not is_openpublica(vid)
            or int(r.get("topic_id") or 0) != topic_id
            or r.get("predicted") != "read"
        ):
            continue
        best[vid] = max(best.get(vid, -math.inf), float(r.get("score") or 0))
    return [v[len(OPENPUBLICA_PREFIX) :] for v in sorted(best, key=lambda v: -best[v])]


MEETINGS_SQL = """
select m.meeting_id, coalesce(m.jurisdiction_name, m.government_id) as place, m.state_code,
       m.meeting_date::text as meeting_date, m.openpublica_meeting_date::text as openpublica_meeting_date,
       m.spoken_meeting_date::text as spoken_meeting_date, m.title, m.duration_seconds, m.video_url, m.source_url,
       (select d.content from gold.event_documents as d
        where d.video_id = 'openpublica:' || m.meeting_id and d.content is not null
        order by d.content_length desc nulls last limit 1) as transcript
from gold.meeting_openpublica as m
where m.meeting_id = any(%s)
"""


def meeting_entry(row: dict[str, Any]) -> dict[str, Any] | None:
    """The batch entry (#3217 contract) for one ``gold.meeting_openpublica`` row, or ``None`` without a recording.
    ``alt_dates`` holds the other dates the meeting carries (OpenPublica's, the spoken one, the title's)."""
    media = (row.get("video_url") or "").strip() or None
    source = (row.get("source_url") or "").strip() or None
    if not media and not source:
        return None
    minutes = math.ceil(float(row.get("duration_seconds") or 0) / 60) or 60
    entry: dict[str, Any] = {
        "video_id": OPENPUBLICA_PREFIX + row["meeting_id"],
        "media_url": media or source,
        "place": row["place"],
        "state": row["state_code"],
        "date": row["meeting_date"],
        "minutes": minutes,
        # #3413: 60 above is a stand-in for slicing when the length is unknown; the coverage check must not trust it
        "minutes_known": bool(row.get("duration_seconds")),
    }
    if media and source:
        entry["fallback_url"] = source
    alt = []
    for d in (
        row.get("openpublica_meeting_date"),
        row.get("spoken_meeting_date"),
        title_date(row.get("title")),
    ):
        if (
            d
            and str(d)[:10] != str(row["meeting_date"])[:10]
            and str(d)[:10] not in alt
        ):
            alt.append(str(d)[:10])
    if alt:
        entry["alt_dates"] = alt
    return entry


def _youtube_text(y: dict[str, Any], audio_root: Path) -> str:
    """The read YouTube copy's spoken lines: its Pass 1 transcript (the progress row's, else the newest on disk)."""
    text = transcript_text(y.get("transcript"))
    if text:
        return text
    files = sorted((audio_root / str(y["video_id"])).glob("transcribe-*[0-9a-f].txt"))
    return transcript_text(files[-1]) if files else ""


def run_meetings(ns: argparse.Namespace) -> int:
    import psycopg2
    import psycopg2.extras

    from llm.claude.side_vote_score import load_rows
    from llm.gemini.audio_extract import _audio_root
    from llm.typesafe.screen_transcripts import _database_url

    ids = scored_openpublica_ids(load_rows(ns.scores), ns.topic_id)
    if not ids:
        logger.warning(
            "No OpenPublica meetings the scorer kept for topic {}", ns.topic_id
        )
    conn = psycopg2.connect(_database_url(ns.database_url or ""))
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(MEETINGS_SQL, (ids,))
            by_id = {r["meeting_id"]: dict(r) for r in cur.fetchall()}
    finally:
        conn.close()
    root = Path(ns.audio_root) if ns.audio_root else _audio_root()
    youtube = read_youtube_meetings(root)
    entries = []
    for i in ids:
        if i not in by_id or (e := meeting_entry(by_id[i])) is None:
            continue
        e["duplicate_check"] = duplicate_check(
            e,
            window_matches(e, youtube),
            by_id[i].get("transcript"),
            lambda y: _youtube_text(y, root),
        )
        c = e["duplicate_check"]
        logger.info(
            "{} {} {}: {} {}",
            e["video_id"],
            e["place"],
            e["date"],
            c["decision"],
            c.get("candidates") or c.get("reason"),
        )
        entries.append(e)
    Path(ns.out).write_text(json.dumps(entries, indent=1))
    counts = {
        d: sum(1 for e in entries if e["duplicate_check"]["decision"] == d)
        for d in ("unique", "unclear", "duplicate")
    }
    logger.success(
        "{} of {} OpenPublica meetings written to {} ({})",
        len(entries),
        len(ids),
        ns.out,
        counts,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser(
        "meetings",
        help="write a batch meetings file for the scorer's kept OpenPublica meetings",
    )
    m.add_argument("--scores", required=True, help="side_vote_score JSONL")
    m.add_argument("--topic-id", type=int, required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--database-url", default="")
    m.add_argument(
        "--audio-root",
        default="",
        help="default: data/cache/gemini_audio (the read YouTube copies)",
    )
    ns = ap.parse_args(argv)
    return {"meetings": run_meetings}[ns.cmd](ns)


if __name__ == "__main__":
    raise SystemExit(main())
