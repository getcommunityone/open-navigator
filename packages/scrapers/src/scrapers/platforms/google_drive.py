"""Read public meeting agendas and minutes from governments' public Google Drive folders (#4573).

The #4379 website survey found 474 governments across 40 states linking agendas or minutes to a Google Drive folder
(``bronze.bronze_jurisdiction_page_link``, kind ``meeting_documents``, host ``drive.google.com``). A Drive folder page is
rendered in the browser, so the HTML survey cannot list its files. This reader queries the Google Drive API v3
``files.list`` endpoint with an API key only (no sign-in) for folders a government linked on its own website.

Strictly read-only: it never uploads, copies, modifies, or writes any file to Google Drive, and it never guesses folder
IDs. Files are kept only when their name mentions ``agenda`` or ``minutes`` (case-insensitive) and carries a single
parseable meeting date. Folders that return 401/403/404 or ask for sign-in/access are skipped and counted. A 429 or an
API-key/quota error stops the run cleanly without retrying harder (AGENTS.md, Scraping).

Usage::

    python -m scrapers.platforms.google_drive --limit 20           # dry run (default)
    python -m scrapers.platforms.google_drive --limit 20 --apply   # write to bronze_platform_meeting
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

import httpx
from core_lib.http import USER_AGENT
from loguru import logger

from scrapers.platforms.dates import all_dates, url_date
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "google_drive"
FOUND_VIA = "survey"
DRIVE_HOST = "drive.google.com"
DRIVE_API_FILES_URL = "https://www.googleapis.com/drive/v3/files"
FOLDER_MIME = "application/vnd.google-apps.folder"
API_KEY_ENV = "GOOGLE_DRIVE_API_KEY"
LINK_TABLE = "bronze.bronze_jurisdiction_page_link"

DEFAULT_PAGE_SIZE = 100
DEFAULT_MIN_INTERVAL_S = 1.0
DEFAULT_TIMEOUT_S = 30.0
MAX_PAGES_PER_FOLDER = 20
MAX_DAYS_AHEAD = 400
FILES_FIELDS = "nextPageToken,files(id,name,mimeType,webViewLink,modifiedTime,size,parents)"

_FOLDER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,}$")
_FOLDER_PATH_RE = re.compile(
    r"^/drive(?:/u/\d+)?(?:/mobile)?/folders/([A-Za-z0-9_-]+)(?:/|$)"
)
_QUERY_FOLDER_PATHS = frozenset({"/open", "/folderview", "/embeddedfolderview"})
_FILE_EXTENSION_RE = re.compile(r"\.(?:pdf|docx?|rtf|odt|xlsx?|csv|txt)$", re.IGNORECASE)
_AGENDA_RE = re.compile(r"\bagendas?\b", re.IGNORECASE)
_MINUTES_RE = re.compile(r"\bminutes\b", re.IGNORECASE)
_MINUTES_AS_TIME_RE = re.compile(r"\b\d+\s*[- ]?\s*minutes?\b", re.IGNORECASE)
_REVISED_RE = re.compile(
    r"\b(?:amended|revised|corrected|supplement(?:al)?|addendum|updated|late)\b", re.IGNORECASE
)
_BODY_WORDS = frozenset({
    "council", "commission", "commissioners", "board", "committee", "authority", "trustees",
    "selectmen", "selectboard", "supervisors",
})
_NOISE_WORDS = frozenset({
    "agenda", "agendas", "minutes", "packet", "packets", "meeting", "meetings", "draft",
    "approved", "revised", "amended", "regular", "special", "work", "session", "workshop",
    "annual", "public", "hearing", "final", "summary", "notice", "the", "and", "pdf", "doc",
    "docx", "rtf", "odt", "of", "a", "for", "to", "in", "on", "view", "download",
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
    "january", "february", "march", "april", "june", "july", "august", "september", "october",
    "november", "december", "mtg", "regularly", "scheduled", "emergency", "called", "adjourned",
    "organizational", "reorganization", "combined", "complete", "full", "posted", "file",
    "document", "documents", "no", "st", "nd", "rd", "th",
})
_FATAL_GOOGLE_REASONS = frozenset({
    "rateLimitExceeded",
    "userRateLimitExceeded",
    "dailyLimitExceeded",
    "quotaExceeded",
    "keyInvalid",
    "keyExpired",
    "accessNotConfigured",
    "ipRefererBlocked",
    "deletedProject",
})
_LOGIN_MARKERS = ("accounts.google.com", "sign in to continue", "you need access", "request access")


# --------------------------------------------------------------------------------------------- secrets & URLs


def _redact_secret(text: str, secret: str) -> str:
    """Remove the API key (raw or URL-encoded) from any log, exception, or stored detail string."""
    if not text or not secret:
        return text
    redacted = text.replace(secret, "***")
    encoded = quote(secret, safe="")
    if encoded != secret:
        redacted = redacted.replace(encoded, "***")
    return redacted


def resolve_api_key(explicit: str | None = None) -> str:
    """Return ``GOOGLE_DRIVE_API_KEY`` from ``explicit`` or the environment, raising a clear error if missing."""
    raw = explicit if explicit is not None else os.getenv(API_KEY_ENV)
    key = (raw or "").strip()
    if not key:
        raise RuntimeError(
            f"{API_KEY_ENV} is not set. Add {API_KEY_ENV} to your environment or .env file (never commit it)."
        )
    return key


def extract_folder_id(url: str | None) -> str | None:
    """Extract the Google Drive folder ID from a public folder URL, or ``None`` if not a folder URL.

    Accepts ``/drive/folders/<id>``, ``/drive/u/0/folders/<id>``, ``/drive/mobile/folders/<id>``,
    ``/open?id=<id>``, ``/folderview?id=<id>``, and ``/embeddedfolderview?id=<id>`` on ``drive.google.com``.
    Single-file links (``/file/d/<id>``) and other hosts return ``None``.
    """
    raw = (url or "").strip()
    if not raw:
        return None
    parts = urlsplit(raw if "://" in raw else f"https://{raw}")
    host = (parts.hostname or "").lower().removeprefix("www.")
    if host != DRIVE_HOST:
        return None
    match = _FOLDER_PATH_RE.match(parts.path)
    if match:
        candidate = match.group(1)
        return candidate if _FOLDER_ID_RE.fullmatch(candidate) else None
    path = parts.path.rstrip("/")
    if path in _QUERY_FOLDER_PATHS:
        ids = parse_qs(parts.query).get("id") or []
        candidate = ids[0].strip() if ids else ""
        return candidate if _FOLDER_ID_RE.fullmatch(candidate) else None
    return None


def portal_name(folder_id: str) -> str:
    """Canonical bronze ``portal`` value for a Drive folder."""
    return f"{DRIVE_HOST}/drive/folders/{folder_id}"


def portal_url(folder_id: str) -> str:
    """Public browser URL for a Drive folder."""
    return f"https://{portal_name(folder_id)}"


def file_view_url(file_obj: dict[str, Any]) -> str:
    """The file's ``webViewLink`` from Drive API, falling back to its canonical ``/file/d/<id>/view`` URL."""
    link = str(file_obj.get("webViewLink") or "").strip()
    if link:
        return link
    fid = str(file_obj.get("id") or "").strip()
    return f"https://{DRIVE_HOST}/file/d/{fid}/view"


# -------------------------------------------------------------------------------------- filename parsing


def _clean_stem(name: str) -> str:
    stem = _FILE_EXTENSION_RE.sub("", (name or "").strip())
    return re.sub(r"[_\-+/.,:;()\[\]|]+", " ", stem)


def document_kind(name: str) -> str | None:
    """``agenda`` or ``minutes`` from a Drive file name, or ``None`` if it names neither.

    A file that says both ("Agenda and Minutes") is kept as ``agenda`` so a real meeting document is not dropped.
    Time expressions such as "10 minutes" are ignored.
    """
    cleaned = _MINUTES_AS_TIME_RE.sub(" ", _clean_stem(name))
    has_agenda = bool(_AGENDA_RE.search(cleaned))
    has_minutes = bool(_MINUTES_RE.search(cleaned))
    if has_agenda:
        return "agenda"
    if has_minutes:
        return "minutes"
    return None


def meeting_date_from_name(name: str) -> date | None:
    """The single parseable meeting date in a Drive file name, or ``None`` if undated or a date range."""
    raw = (name or "").strip()
    if not raw:
        return None
    stem = _FILE_EXTENSION_RE.sub("", raw).replace("_", " ").replace("+", " ")
    dates = all_dates(stem)
    if len(dates) > 1:
        return None
    if len(dates) == 1:
        return next(iter(dates))
    # Handle compact 8-digit stamps such as Agenda_12022026.pdf or 20261202_Minutes.pdf.
    return url_date(f"https://{DRIVE_HOST}/{quote(raw)}")


def body_from_name(name: str | None) -> str | None:
    """Whose meeting a file name refers to, e.g. ``City Council Agenda 2026-12-02.pdf`` -> ``City Council``."""
    if not name:
        return None
    words = re.findall(r"[a-z']+", _clean_stem(name).lower())
    idx = next((i for i, w in enumerate(words) if w in _BODY_WORDS), None)
    if idx is None:
        return None
    start = idx
    while start > 0 and idx - start < 3 and words[start - 1] not in _NOISE_WORDS:
        start -= 1
    end = idx + 1
    if words[end : end + 1] == ["of"] and end + 1 < len(words) and words[end + 1] not in _NOISE_WORDS:
        end += 2
        if end < len(words) and words[end] in _BODY_WORDS:
            end += 1
    phrase = words[start:end]
    return " ".join(phrase).title() if phrase else None


def body_slug(body: str | None) -> str:
    """Lowercase hyphenated body slug used in ``meeting_uid`` (``meeting`` when unnamed)."""
    return re.sub(r"[^a-z0-9]+", "-", (body or "meeting").lower()).strip("-") or "meeting"


def _parse_modified(value: Any) -> datetime | None:
    raw = str(value or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def meetings_from_files(
    files: Iterable[dict[str, Any]],
    *,
    folder_id: str,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    since: date | None = None,
    today: date | None = None,
) -> tuple[list[PlatformMeeting], dict[str, int]]:
    """Group Drive files into one :class:`PlatformMeeting` per ``(body, date)``.

    Returns ``(meetings, stats)`` where ``stats`` counts ``files_listed``, ``subfolders_skipped``, ``files_kept``,
    and ``files_dropped``. ``meeting_uid`` is ``<folder_id>:<YYYY-MM-DD>:<body-slug>``, adding ``:<file_id>`` only when
    a second file of the same kind exists for the same body and date.
    """
    today = today or date.today()
    newest = today + timedelta(days=MAX_DAYS_AHEAD)
    portal = portal_name(folder_id)
    folder_url = portal_url(folder_id)

    stats = {"files_listed": 0, "subfolders_skipped": 0, "files_kept": 0, "files_dropped": 0}
    candidates: list[tuple[date, bool, str, str, str, str | None, dict[str, Any]]] = []
    seen_ids: set[str] = set()

    for f in files:
        if not isinstance(f, dict):
            continue
        fid = str(f.get("id") or "").strip()
        if not fid or fid in seen_ids:
            continue
        seen_ids.add(fid)
        stats["files_listed"] += 1
        if str(f.get("mimeType") or "") == FOLDER_MIME:
            stats["subfolders_skipped"] += 1
            continue
        name = " ".join(str(f.get("name") or "").split())
        kind = document_kind(name)
        when = meeting_date_from_name(name)
        if kind is None or when is None or (since and when < since) or when > newest:
            stats["files_dropped"] += 1
            continue
        body = body_from_name(name)
        is_revised = bool(_REVISED_RE.search(name))
        candidates.append((when, is_revised, name, fid, kind, body, f))

    # Deterministic order regardless of API page ordering: originals before revisions, then name/id.
    candidates.sort(key=lambda item: (item[0], item[1], item[2].lower(), item[3]))

    meetings: dict[str, PlatformMeeting] = {}
    for when, _is_revised, name, fid, kind, body, f in candidates:
        slug = body_slug(body)
        base_uid = f"{folder_id}:{when.isoformat()}:{slug}"
        uid = base_uid
        found = meetings.get(uid)
        if found is not None and getattr(found, f"{kind}_url"):
            uid = f"{base_uid}:{fid}"
            found = None
        if found is None:
            found = meetings[uid] = PlatformMeeting(
                platform=PLATFORM,
                meeting_uid=uid,
                portal=portal,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                body_name=body,
                title=f"{body} meeting" if body else None,
                meeting_date=when,
                detail_url=folder_url,
                raw={"folder_id": folder_id, "files": []},
            )
        link = file_view_url(f)
        setattr(found, f"{kind}_url", link)
        mod = _parse_modified(f.get("modifiedTime"))
        if mod is not None and (found.source_modified_at is None or mod > found.source_modified_at):
            found.source_modified_at = mod
        found.raw["files"].append({
            "id": fid,
            "name": name,
            "kind": kind,
            "mime_type": f.get("mimeType"),
            "url": link,
            "modified_time": f.get("modifiedTime"),
            "size": f.get("size"),
        })
        stats["files_kept"] += 1

    ordered = sorted(meetings.values(), key=lambda m: (m.meeting_date or date.min, m.meeting_uid))
    return ordered, stats


# -------------------------------------------------------------------------------------- Drive API client


@dataclass
class FolderListOutcome:
    """Result of calling Drive API ``files.list`` for one folder."""

    status: str  # ok | access_denied | not_found | rate_limited | fatal_error | error
    files: list[dict[str, Any]] = field(default_factory=list)
    requests_made: int = 0
    detail: str | None = None
    truncated: bool = False
    retry_after: str | None = None


def _google_error_info(resp: httpx.Response) -> tuple[str | None, str]:
    """Extract ``(reason, message)`` from a Google API JSON error response."""
    try:
        payload = resp.json()
    except ValueError:
        return None, (resp.text or "").strip()[:300]
    err = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(err, dict):
        return None, ""
    message = str(err.get("message") or "").strip()
    reason: str | None = None
    errors = err.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        reason = str(errors[0].get("reason") or "").strip() or None
    return reason, message[:300]


def _looks_like_login_wall(resp: httpx.Response) -> bool:
    ctype = (resp.headers.get("content-type") or "").lower()
    if "html" not in ctype:
        return False
    snippet = (resp.text or "")[:4000].lower()
    return any(marker in snippet for marker in _LOGIN_MARKERS)


class DriveClient:
    """Polite, read-only Google Drive API v3 client using an API key (no sign-in)."""

    def __init__(
        self,
        api_key: str,
        *,
        client: httpx.Client | None = None,
        min_interval_s: float = DEFAULT_MIN_INTERVAL_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        page_size: int = DEFAULT_PAGE_SIZE,
        max_pages: int = MAX_PAGES_PER_FOLDER,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._api_key = resolve_api_key(api_key)
        self._owns_client = client is None
        self._client = client or httpx.Client(
            timeout=timeout_s,
            follow_redirects=False,
            headers={"User-Agent": USER_AGENT},
        )
        self.min_interval_s = min_interval_s
        self.page_size = page_size
        self.max_pages = max_pages
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self.requests_made = 0

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "DriveClient":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def _pace(self) -> None:
        if self._last_request is not None and self.min_interval_s > 0:
            wait = self._last_request + self.min_interval_s - self._clock()
            if wait > 0:
                self._sleep(wait)

    def _headers(self) -> dict[str, str]:
        return {"User-Agent": USER_AGENT, "X-Goog-Api-Key": self._api_key}

    def list_folder_files(self, folder_id: str) -> FolderListOutcome:
        """List all direct children of a public Google Drive folder via ``files.list``."""
        if not _FOLDER_ID_RE.fullmatch(folder_id or ""):
            return FolderListOutcome(status="error", detail=f"invalid folder id: {folder_id!r}")

        files: list[dict[str, Any]] = []
        seen_tokens: set[str] = set()
        page_token: str | None = None
        reqs = 0
        query = f"'{folder_id}' in parents and trashed = false"

        for _ in range(max(1, self.max_pages)):
            params: dict[str, str] = {
                "q": query,
                "fields": FILES_FIELDS,
                "pageSize": str(self.page_size),
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if page_token:
                params["pageToken"] = page_token

            self._pace()
            try:
                resp = self._client.get(DRIVE_API_FILES_URL, params=params, headers=self._headers())
            except httpx.HTTPError as exc:
                reqs += 1
                self.requests_made += 1
                self._last_request = self._clock()
                detail = _redact_secret(str(exc), self._api_key)[:300]
                return FolderListOutcome(status="error", files=files, requests_made=reqs, detail=detail)

            reqs += 1
            self.requests_made += 1
            self._last_request = self._clock()

            if resp.status_code == 429:
                retry_after = (resp.headers.get("retry-after") or "").strip() or None
                reason, msg = _google_error_info(resp)
                note = f"HTTP 429 ({reason or msg or 'rate limit'})"
                if retry_after:
                    note += f"; Retry-After: {retry_after}"
                return FolderListOutcome(
                    status="rate_limited",
                    files=files,
                    requests_made=reqs,
                    detail=_redact_secret(note, self._api_key)[:300],
                    retry_after=retry_after,
                )

            if resp.status_code == 404:
                reason, msg = _google_error_info(resp)
                detail = f"HTTP 404 ({reason or msg or 'not found'})"
                return FolderListOutcome(
                    status="not_found",
                    files=files,
                    requests_made=reqs,
                    detail=_redact_secret(detail, self._api_key)[:300],
                )

            if resp.status_code in (401, 403):
                reason, msg = _google_error_info(resp)
                if reason in _FATAL_GOOGLE_REASONS:
                    detail = f"HTTP {resp.status_code} ({reason}: {msg or 'quota or API key error'})"
                    return FolderListOutcome(
                        status="fatal_error",
                        files=files,
                        requests_made=reqs,
                        detail=_redact_secret(detail, self._api_key)[:300],
                    )
                detail = f"HTTP {resp.status_code} ({reason or msg or 'access denied'})"
                return FolderListOutcome(
                    status="access_denied",
                    files=files,
                    requests_made=reqs,
                    detail=_redact_secret(detail, self._api_key)[:300],
                )

            if resp.status_code >= 400:
                reason, msg = _google_error_info(resp)
                detail = f"HTTP {resp.status_code} ({reason or msg or 'request failed'})"
                return FolderListOutcome(
                    status="error",
                    files=files,
                    requests_made=reqs,
                    detail=_redact_secret(detail, self._api_key)[:300],
                )

            if _looks_like_login_wall(resp):
                return FolderListOutcome(
                    status="access_denied",
                    files=files,
                    requests_made=reqs,
                    detail="sign-in or access wall returned",
                )

            try:
                data = resp.json()
            except ValueError as exc:
                return FolderListOutcome(
                    status="error",
                    files=files,
                    requests_made=reqs,
                    detail=_redact_secret(f"invalid JSON response: {exc}", self._api_key)[:300],
                )

            page_files = data.get("files") if isinstance(data, dict) else None
            if not isinstance(page_files, list):
                return FolderListOutcome(
                    status="error",
                    files=files,
                    requests_made=reqs,
                    detail="unexpected Drive API answer: missing files list",
                )
            files.extend(f for f in page_files if isinstance(f, dict))

            next_token = str(data.get("nextPageToken") or "").strip() or None
            if not next_token:
                return FolderListOutcome(status="ok", files=files, requests_made=reqs)
            if next_token in seen_tokens:
                return FolderListOutcome(
                    status="ok",
                    files=files,
                    requests_made=reqs,
                    detail="stopped on repeated nextPageToken",
                    truncated=True,
                )
            seen_tokens.add(next_token)
            page_token = next_token

        return FolderListOutcome(
            status="ok",
            files=files,
            requests_made=reqs,
            detail=f"stopped after {self.max_pages} pages",
            truncated=True,
        )


# -------------------------------------------------------------------------------------- warehouse input


@dataclass(frozen=True)
class FolderSource:
    """One public Google Drive folder linked from a government's own site."""

    folder_id: str
    url: str
    jurisdiction_id: str | None = None
    state_code: str | None = None


def load_folder_sources(
    limit: int = 0,
    dsn: str | None = None,
) -> tuple[list[FolderSource], int]:
    """Read Google Drive folder links from ``bronze.bronze_jurisdiction_page_link``.

    Only ``kind = 'meeting_documents'`` rows on ``drive.google.com`` are selected; folders are never guessed.
    Returns ``(sources, non_folder_links_skipped)``.
    """
    import psycopg2

    if not dsn:
        from scrapers.discovery.survey_meeting_sources import warehouse_dsn

        dsn = warehouse_dsn()

    sql = (
        f"SELECT jurisdiction_id, state_code, url FROM {LINK_TABLE} "
        "WHERE kind = 'meeting_documents' "
        "AND url ~* '^https?://(www\\.)?drive\\.google\\.com(/|$)' "
        "ORDER BY jurisdiction_id, url"
    )
    conn = psycopg2.connect(dsn)
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(sql)
            rows = cur.fetchall()
    finally:
        conn.close()

    sources: list[FolderSource] = []
    seen: set[tuple[str | None, str]] = set()
    non_folder = 0
    for jid, state_code, url in rows:
        folder_id = extract_folder_id(url)
        if folder_id is None:
            non_folder += 1
            continue
        key = (jid, folder_id)
        if key in seen:
            continue
        seen.add(key)
        sources.append(FolderSource(folder_id=folder_id, url=url, jurisdiction_id=jid, state_code=state_code))
        if limit and len(sources) >= limit:
            break
    return sources, non_folder


# -------------------------------------------------------------------------------------- orchestration


def read_folder(
    client: DriveClient,
    source: FolderSource,
    *,
    since: date | None = None,
    today: date | None = None,
) -> tuple[PortalResult, FolderListOutcome, dict[str, int]]:
    """Read one Drive folder into a :class:`PortalResult` and per-folder file stats."""
    outcome = client.list_folder_files(source.folder_id)
    result = PortalResult(
        platform=PLATFORM,
        portal=portal_name(source.folder_id),
        portal_url=portal_url(source.folder_id),
        jurisdiction_id=source.jurisdiction_id,
        state_code=source.state_code,
        found_via=FOUND_VIA,
    )
    empty_stats = {"files_listed": 0, "subfolders_skipped": 0, "files_kept": 0, "files_dropped": 0}
    if outcome.status != "ok":
        result.status = outcome.status
        result.detail = outcome.detail
        return result, outcome, empty_stats

    meetings, stats = meetings_from_files(
        outcome.files,
        folder_id=source.folder_id,
        jurisdiction_id=source.jurisdiction_id,
        state_code=source.state_code,
        since=since,
        today=today,
    )
    result.meetings = meetings
    result.status = "ok" if meetings else "empty"
    parts = [
        f"{len(meetings)} meetings from {stats['files_kept']} kept / {stats['files_listed']} listed"
    ]
    if stats["subfolders_skipped"]:
        parts.append(f"{stats['subfolders_skipped']} subfolders skipped")
    if outcome.detail:
        parts.append(outcome.detail)
    result.detail = "; ".join(parts)[:500]
    return result, outcome, stats


def run_sources(
    sources: Sequence[FolderSource],
    client: DriveClient,
    *,
    store: Any = None,
    apply: bool = False,
    since: date | None = None,
    today: date | None = None,
    non_folder_links_skipped: int = 0,
) -> tuple[dict[str, Any], list[PortalResult]]:
    """Read a sequence of Drive folders sequentially, stopping cleanly on 429 or API-key/quota errors."""
    today = today or date.today()
    started = time.monotonic()
    results: list[PortalResult] = []
    status_counts: Counter[str] = Counter()
    totals = Counter(
        files_listed=0,
        subfolders_skipped=0,
        files_kept=0,
        files_dropped=0,
        api_requests=0,
    )
    stopped_reason: str | None = None

    for idx, src in enumerate(sources, 1):
        res, outcome, stats = read_folder(client, src, since=since, today=today)
        results.append(res)
        status_counts[res.status] += 1
        totals["api_requests"] += outcome.requests_made
        for k, v in stats.items():
            totals[k] += v

        if store is not None and apply and res.status not in ("fatal_error", "rate_limited"):
            store.write_portal(res)

        logger.info(
            "[{}/{}] {} {} ({}): {}",
            idx,
            len(sources),
            src.jurisdiction_id or "-",
            src.folder_id,
            res.status,
            res.detail or "",
        )
        if outcome.status in ("rate_limited", "fatal_error"):
            stopped_reason = f"{outcome.status}: {outcome.detail or 'stopped'}"
            logger.warning("Stopping Drive reader: {}", stopped_reason)
            break

    meetings = [m for r in results for m in r.meetings]
    summary: dict[str, Any] = {
        "folders_total": len(sources),
        "folders_processed": len(results),
        "folders_ok": status_counts["ok"],
        "folders_empty": status_counts["empty"],
        "folders_skipped_access": status_counts["access_denied"],
        "folders_not_found": status_counts["not_found"],
        "folders_rate_limited": status_counts["rate_limited"],
        "folders_fatal_error": status_counts["fatal_error"],
        "folders_error": status_counts["error"],
        "non_folder_links_skipped": non_folder_links_skipped,
        "api_requests": totals["api_requests"],
        "files_listed": totals["files_listed"],
        "subfolders_skipped": totals["subfolders_skipped"],
        "files_kept": totals["files_kept"],
        "files_dropped": totals["files_dropped"],
        "meetings": len(meetings),
        "agenda_files": sum(1 for m in meetings if m.agenda_url),
        "minutes_files": sum(1 for m in meetings if m.minutes_url),
        "upcoming_meetings": sum(1 for m in meetings if m.meeting_date and m.meeting_date >= today),
        "applied": bool(apply),
        "stopped_reason": stopped_reason,
        "seconds": round(time.monotonic() - started, 2),
    }
    return summary, results


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--limit", type=int, default=0, help="read at most N unique public folders")
    p.add_argument("--apply", action="store_true", help="write meetings to bronze.bronze_platform_meeting (default: dry run)")
    p.add_argument("--since", type=date.fromisoformat, default=None, help="keep files dated on or after YYYY-MM-DD")
    p.add_argument("--min-interval", type=float, default=DEFAULT_MIN_INTERVAL_S,
                   help=f"seconds between Drive API requests (default {DEFAULT_MIN_INTERVAL_S})")
    p.add_argument("--max-pages", type=int, default=MAX_PAGES_PER_FOLDER,
                   help=f"maximum API pages per folder (default {MAX_PAGES_PER_FOLDER})")
    p.add_argument("--dsn", default=None, help="warehouse DSN (default: local warehouse)")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    try:
        api_key = resolve_api_key()
    except RuntimeError as exc:
        logger.error("{}", exc)
        return 2

    sources, non_folder = load_folder_sources(limit=args.limit, dsn=args.dsn)
    logger.info(
        "{:,} public Google Drive folders queued ({:,} non-folder drive.google.com links skipped); apply={}",
        len(sources),
        non_folder,
        bool(args.apply),
    )

    store = None
    if args.apply:
        from scrapers.platforms.store import PlatformStore

        store = PlatformStore(args.dsn)
        store.ensure_tables()

    try:
        with DriveClient(api_key, min_interval_s=args.min_interval, max_pages=args.max_pages) as client:
            summary, _results = run_sources(
                sources,
                client,
                store=store,
                apply=bool(args.apply),
                since=args.since,
                non_folder_links_skipped=non_folder,
            )
    finally:
        if store is not None:
            store.close()

    logger.success("Summary: {}", json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
