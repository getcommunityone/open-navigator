"""Client for the Open Publica public-meeting API (#2190, story #2186).

Open Publica (https://www.openpublica.com/api-docs) publishes machine transcripts, AI summaries and topic tags for
U.S. city, county and district meetings. The API is free, needs no key, and is "offered free for public-interest,
research, and civic projects". Its rules, which this client keeps:

- respect ``Cache-Control``, keep requests bounded: at most one request per ``min_interval`` seconds (default 1.0);
- honour ``429`` ``Retry-After`` with backoff, and back off on ``5xx``;
- identify ourselves (``USER_AGENT``), never a spoofed browser (AGENTS.md, "Privacy and data ethics" -> Scraping);
- cite each meeting by title and date with a link to its page (``meeting_page_url``).

Endpoints used (GET only, ``{data, meta}`` envelope):
    /v1/governments?limit=&page=            offset pages of tracked governments
    /v1/meetings?government_id=&limit=&page=  one government's meetings, newest first

Transcripts (``transcript_url``, JSON on S3) are fetched one at a time on demand, not in bulk: see
``fetch_transcript``. Their ``speaker_names`` map is dropped here and never stored: speakers stay "Speaker N".
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterator
from typing import Any, Self
from urllib.parse import parse_qs, urlparse

import httpx
from loguru import logger

API_BASE = "https://api.openpublica.com/v1"
SITE_BASE = "https://www.openpublica.com"
DATA_SOURCE = "Open Publica"
USER_AGENT = "open-navigator (civic research; https://github.com/getcommunityone/open-navigator)"

GOVERNMENT_PAGE_SIZE = 50  # API max for /v1/governments
MEETING_PAGE_SIZE = 100  # API max for offset pages of /v1/meetings
MAX_PAGE = 1000  # API cap on ``page``
MAX_RETRIES = 5
MAX_RETRY_AFTER_S = 300.0

_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_ALLOWED_HOST_RE = re.compile(r"^(openpublica\.s3[.a-z0-9-]*\.amazonaws\.com|([a-z0-9-]+\.)*openpublica\.com)$")


class OpenPublicaBlocked(RuntimeError):
    """Open Publica answered 403: we stop, never retry harder (AGENTS.md, Scraping)."""


def allowed_url(url: str | None) -> bool:
    """Only https URLs on Open Publica's own hosts are fetched."""
    if not url:
        return False
    try:
        p = urlparse(url)
    except ValueError:
        return False
    return p.scheme == "https" and bool(_ALLOWED_HOST_RE.match((p.hostname or "").lower()))


def youtube_video_id(url: str | None) -> str | None:
    """The 11-character YouTube id in a watch / youtu.be / live / embed / shorts URL, else None."""
    if not url:
        return None
    try:
        p = urlparse(url.strip())
    except ValueError:
        return None
    host = (p.hostname or "").lower()
    cand: str | None = None
    if host == "youtu.be":
        cand = p.path.lstrip("/").split("/")[0]
    elif host.endswith(("youtube.com", "youtube-nocookie.com")):
        if p.path == "/watch":
            cand = (parse_qs(p.query).get("v") or [None])[0]
        else:
            parts = [s for s in p.path.split("/") if s]
            if len(parts) >= 2 and parts[0] in {"live", "embed", "shorts", "v"}:
                cand = parts[1]
    return cand if cand and _YT_ID_RE.match(cand) else None


def meeting_page_url(meeting_id: str) -> str:
    """The meeting's page on openpublica.com, the link their citation rule asks for."""
    return f"{SITE_BASE}/meetings/{meeting_id}"


def _retry_after_seconds(value: str | None, attempt: int) -> float:
    """Seconds to wait: the ``Retry-After`` header when it is a number, else exponential backoff."""
    if value:
        try:
            return min(max(float(value), 1.0), MAX_RETRY_AFTER_S)
        except ValueError:
            pass
    return min(2.0 ** attempt, MAX_RETRY_AFTER_S)


class OpenPublicaClient:
    """Polite, rate-limited GET client. Use as a context manager."""

    def __init__(
        self,
        min_interval: float = 1.0,
        timeout: float = 60.0,
        http_factory: Callable[..., Any] = httpx.Client,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.min_interval = min_interval
        self._sleep = sleep
        self._clock = clock
        self._last = 0.0
        self.requests = 0
        self._http = http_factory(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json", "Accept-Encoding": "gzip"},
            follow_redirects=True,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        close = getattr(self._http, "close", None)
        if close:
            close()

    def _throttle(self) -> None:
        wait = self.min_interval - (self._clock() - self._last)
        if wait > 0:
            self._sleep(wait)
        self._last = self._clock()

    def get_json(self, url: str, params: dict[str, Any] | None = None) -> Any:
        """GET ``url`` and decode JSON, retrying 429 (after ``Retry-After``), 5xx and network errors."""
        for attempt in range(MAX_RETRIES + 1):
            self._throttle()
            self.requests += 1
            try:
                resp = self._http.get(url, params=params)
            except httpx.TransportError as err:
                if attempt == MAX_RETRIES:
                    raise
                wait = _retry_after_seconds(None, attempt)
                logger.warning("Open Publica network error ({}); retry in {:.0f}s", err.__class__.__name__, wait)
                self._sleep(wait)
                continue
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == MAX_RETRIES:
                    resp.raise_for_status()
                wait = _retry_after_seconds(resp.headers.get("Retry-After"), attempt)
                logger.warning("Open Publica HTTP {}; waiting {:.0f}s", resp.status_code, wait)
                self._sleep(wait)
                continue
            if resp.status_code == 403:
                raise OpenPublicaBlocked(f"HTTP 403 from {urlparse(url).hostname}")
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            return resp.json()
        raise RuntimeError("unreachable")

    # --- governments -------------------------------------------------------------------------------------------

    def iter_governments(self, max_pages: int | None = None) -> Iterator[dict[str, Any]]:
        page = 1
        while page <= (max_pages or MAX_PAGE):
            body = self.get_json(f"{API_BASE}/governments", {"limit": GOVERNMENT_PAGE_SIZE, "page": page})
            rows = (body or {}).get("data") or []
            yield from rows
            if len(rows) < GOVERNMENT_PAGE_SIZE:
                return
            page += 1

    # --- meetings ----------------------------------------------------------------------------------------------

    def iter_meetings(
        self, government_id: str, start_date: str | None = None
    ) -> Iterator[dict[str, Any]]:
        """Every meeting of one government, newest first (offset pages, following ``meta.has_more``)."""
        page = 1
        while page <= MAX_PAGE:
            params: dict[str, Any] = {"government_id": government_id, "limit": MEETING_PAGE_SIZE, "page": page}
            if start_date:
                params["start_date"] = start_date
            body = self.get_json(f"{API_BASE}/meetings", params) or {}
            rows = body.get("data") or []
            yield from rows
            has_more = (body.get("meta") or {}).get("has_more")
            if not rows or has_more is False or (has_more is None and len(rows) < MEETING_PAGE_SIZE):
                return
            page += 1

    # --- transcripts -------------------------------------------------------------------------------------------

    def fetch_transcript_raw(self, transcript_url: str) -> dict[str, Any] | None:
        """One transcript response exactly as Open Publica sends it (``text``, ``segments``, ``speaker_names``,
        ``metadata``), or None. The loader keeps it whole in bronze (#2295) and serves only ``reduce_transcript``."""
        if not allowed_url(transcript_url):
            raise ValueError("not an Open Publica URL")
        raw = self.get_json(transcript_url)
        return raw if isinstance(raw, dict) else None

    def fetch_transcript(self, transcript_url: str) -> dict[str, Any] | None:
        """One transcript, reduced to ``{text, segments:[{start, end, speaker, text}]}``; ``speaker_names`` dropped."""
        return reduce_transcript(self.fetch_transcript_raw(transcript_url))


def reduce_transcript(raw: Any) -> dict[str, Any] | None:
    """The served form: timed text and the diarizer's number as "Speaker N". ``speaker_names``, ``metadata`` and every
    other key are left out, so the cache the API reads never carries a name. The whole response is kept in bronze
    (``bronze_openpublica_transcript.raw``, #2295), never served."""
    if not isinstance(raw, dict):
        return None
    segments = []
    for s in raw.get("segments") or []:
        if not isinstance(s, dict):
            continue
        text = (s.get("text") or "").strip()
        if not text:
            continue
        spk = s.get("speaker")
        start, end = s.get("start"), s.get("end")
        segments.append(
            {
                "start": float(start) if isinstance(start, (int, float)) else None,
                "end": float(end) if isinstance(end, (int, float)) else None,
                "speaker": f"Speaker {spk}" if isinstance(spk, int) and not isinstance(spk, bool) else None,
                "text": text.replace("\x00", ""),
            }
        )
    text = " ".join(s["text"] for s in segments)
    return {"text": text, "segments": segments}
