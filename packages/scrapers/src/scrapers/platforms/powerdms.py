"""Read public meeting agendas and minutes from a government's PowerDMS public library (#538).

PowerDMS is a document store. A government that keeps its agendas there links its public page,
``https://public.powerdms.com/<site>/tree``. That page fills its list from ``/<site>/documents``, one JSON list of every
public document with its folders; each document's own URL serves the PDF. No login is involved.

The owner approved this source on 2026-12-17 for **public meeting agendas and minutes only** (``AGENTS.md``, #4374). The
same library can hold policies, forms and directories, so a document is kept only when its name carries a meeting date and
its name or folder says agenda or minutes. Everything else in the list is dropped and never fetched or stored.

One list request per site. The PDFs are read by :mod:`scrapers.platforms.doctext`, as for every other vendor.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from datetime import date
from typing import Any
from urllib.parse import urlsplit

from scrapers.discovery.survey_meeting_sources import STATE_NAMES
from scrapers.platforms.dates import all_dates
from scrapers.platforms.http import PlatformFetchError, PoliteClient
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "powerdms"
READABLE = frozenset({PLATFORM})
HOST = "public.powerdms.com"

_SITE_KEY = re.compile(r"^[A-Za-z0-9_-]+$")
_AGENDA = re.compile(r"\bagendas?\b", re.IGNORECASE)
_MINUTES = re.compile(r"\bminutes\b", re.IGNORECASE)
# Words in a folder name that say what it holds rather than whose meetings they are.
_FOLDER_NOISE = re.compile(
    r"\b(?:agendas?|minutes|meetings?|packets?|archives?|approved|previous years?|and|of)\b|&|\b(?:19|20)\d\d\b", re.IGNORECASE
)


def site_key(url_or_key: str | None) -> str | None:
    """``TuscaloosaAL`` from a library URL (or the key itself), else None."""
    raw = (url_or_key or "").strip()
    if _SITE_KEY.fullmatch(raw):
        return raw
    parts = urlsplit(raw if "//" in raw else "https://" + raw)
    if (parts.hostname or "").lower() != HOST:
        return None
    segs = [s for s in parts.path.split("/") if s]
    return segs[0] if segs and _SITE_KEY.fullmatch(segs[0]) else None


def portal_name(key: str) -> str:
    """The portal's name in bronze. Every library shares one host, so the site key is part of it."""
    return f"{HOST}/{key}"


def _folders(doc: dict[str, Any]) -> list[str]:
    for crumb in doc.get("breadcrumbs") or []:
        names = [str(t.get("name") or "").strip() for t in (crumb.get("trail") or [])]
        if any(names):
            return [n for n in names if n]
    return []


def document_kind(name: str, folders: Iterable[str]) -> str | None:
    """``agenda`` or ``minutes``, or None when the document is neither or the folder names both."""
    for text in (name, *reversed(list(folders))):
        agenda, minutes = bool(_AGENDA.search(text)), bool(_MINUTES.search(text))
        if agenda != minutes:
            return "agenda" if agenda else "minutes"
        if agenda and minutes:
            return None
    return None


def body_name(folders: Iterable[str]) -> str | None:
    """Whose meetings a folder holds: ``Commission Agendas and Minutes`` gives ``Commission``."""
    for folder in folders:
        if _AGENDA.search(folder) or _MINUTES.search(folder):
            left = " ".join(_FOLDER_NOISE.sub(" ", folder).split()).strip(" -/,")
            return left or None
    return None


def meetings_from_documents(
    documents: Iterable[dict[str, Any]],
    *,
    key: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
) -> list[PlatformMeeting]:
    """One meeting per body and date, with its agenda and minutes. Undated documents and other papers are left out."""
    portal = portal_name(key)
    meetings: dict[str, PlatformMeeting] = {}
    # Oldest paper first, whatever order the library lists them in, so a meeting keeps its uid between runs. Keyed by id,
    # because a paper filed in two folders is listed twice.
    unique = {str(d.get("id") or "").strip(): d for d in documents}
    for doc_id in sorted((i for i in unique if i.isdigit()), key=int):
        doc = unique[doc_id]
        name = " ".join(str(doc.get("name") or "").split())
        dates = all_dates(name)
        folders = _folders(doc)
        kind = document_kind(name, folders)
        if kind is None or len(dates) != 1:
            continue
        when = dates.pop()
        if since and when < since:
            continue
        body = body_name(folders)
        slug = re.sub(r"[^a-z0-9]+", "-", (body or "meeting").lower()).strip("-")
        uid = f"{portal}:{when.isoformat()}:{slug}"
        url = f"https://{HOST}/{key}/documents/{doc_id}"
        found = meetings.get(uid)
        if found is not None and getattr(found, f"{kind}_url"):
            # A second paper of the same kind that day ("Minutes amendment"): its own row, so neither is lost.
            uid = f"{uid}:{doc_id}"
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
                detail_url=url,
                raw={"documents": []},
            )
        setattr(found, f"{kind}_url", url)
        found.raw["documents"].append({"id": doc_id, "name": name, "kind": kind, "folders": folders})
    return sorted(meetings.values(), key=lambda m: (m.meeting_date or date.min, m.meeting_uid))


def library_is_for(jurisdiction_id: str | None, state_code: str | None, key: str, site_name: str | None) -> bool:
    """The library's own name is this government's (``beloit_5506500`` and "City of Beloit").

    A government can link another agency's library, and those meetings are not its own. The name must appear as whole
    words, and a state or a kind of government that the library names must be the right one.
    """
    match = re.fullmatch(r"(.+)_(\d+)", (jurisdiction_id or "").lower())
    label = site_name or ""
    if not match or not label:
        return False
    name, geoid = " ".join(re.findall(r"[a-z]+", match.group(1))), match.group(2)
    words = " ".join(re.findall(r"[a-z]+", label.lower()))
    if not name or not re.search(rf"\b{re.escape(name)}\b", words):
        return False
    shown = set(re.findall(r"\b[A-Z]{2}\b", label)) | set(re.findall(r"(?<=[a-z])[A-Z]{2}$", key))
    states = shown & set(STATE_NAMES)
    if states and (state_code or "").upper() not in states:
        return False
    county = bool(re.search(r"\bcounty\b", words))
    place = bool(re.search(r"\b(?:city|town|village|borough)\b", words))
    if county != place:  # a county's geoid has 5 digits, a city's or town's 7 or more
        return county == (len(geoid) == 5)
    return True


async def read_portal(
    http: PoliteClient,
    *,
    url: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    found_via: str = "survey",
    data_center: bool = False,
) -> PortalResult:
    """Read one PowerDMS library's meeting documents: one request, and one more for its name when a survey found it."""
    key = site_key(url)
    result = PortalResult(
        platform=PLATFORM,
        portal=portal_name(key) if key else url,
        portal_url=f"https://{HOST}/{key}/tree" if key else url,
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        found_via=found_via,
        data_center=data_center,
    )
    if key is None:
        result.status, result.detail = "error", "not a PowerDMS public library"
        return result
    try:
        if found_via not in ("registered", "manual"):
            info = json.loads((await http.get(f"https://{HOST}/{key}/info")).text).get("data") or {}
            if not library_is_for(jurisdiction_id, state_code, key, info.get("siteName")):
                result.status = "error"
                result.detail = f"the library is {info.get('siteName')!r}, not {jurisdiction_id}"[:500]
                return result
        page = await http.get(f"https://{HOST}/{key}/documents")
        documents = json.loads(page.text).get("data")
    except PlatformFetchError as exc:
        result.status, result.detail = exc.status, str(exc)[:500]
        return result
    except (ValueError, AttributeError) as exc:
        result.status, result.detail = "error", f"unexpected answer: {exc}"[:500]
        return result
    if not isinstance(documents, list):
        result.status, result.detail = "error", "the answer has no document list"
        return result
    result.meetings = meetings_from_documents(
        documents, key=key, since=since, jurisdiction_id=jurisdiction_id, state_code=state_code
    )
    result.status = "ok" if result.meetings else "empty"
    result.detail = f"{len(result.meetings)} meetings from {len(documents)} public documents"
    return result
