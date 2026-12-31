"""Read a government's public PrimeGov portal, ``<tenant>.primegov.com`` (#5748).

The portal page fills its two tables from a public JSON list, with no sign-in:

- ``/api/v2/PublicPortal/ListUpcomingMeetings``
- ``/api/v2/PublicPortal/ListArchivedMeetings?year=<yyyy>``

One request for the upcoming list and one for each year from ``since`` to this year. A document's address is the one the
portal's own script builds (``getHref`` in ``/Scripts/Custom/Public/_Upcoming.js``, read 2026-12-30): its ``link`` when
it has one, else ``/Public/CompiledDocument?meetingTemplateId=<templateId>&compileOutputType=<type>`` for a file, or
``/Portal/Meeting?meetingTemplateId=<templateId>`` for an HTML page. A document with no template is asked for by its own
id (``compiledMeetingDocumentFileId``). ``compileOutputType`` 1 is PDF, 2 Word and 3 HTML.

A document is an agenda or minutes only when its name says so. The PDF is preferred, else the HTML; Word is left out.
PrimeGov's robots.txt and the 2 second pace are handled in :mod:`scrapers.platforms.http`.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date
from typing import Any
from urllib.parse import urljoin, urlsplit

from loguru import logger

from scrapers.platforms.http import Blocked, PlatformFetchError, PoliteClient
from scrapers.platforms.model import PlatformMeeting

PLATFORM = "primegov"
DOMAIN = "primegov.com"
# The vendor's own sites. Some government pages link its help desk, which is nobody's portal.
NOT_PORTALS = frozenset({DOMAIN, f"www.{DOMAIN}", f"support.{DOMAIN}"})

_PDF, _HTML = 1, 3
_TENANT_RE = re.compile(r"[a-z0-9-]+")
# Both spellings ("Cancelation" too). "Subject to cancellation" is not a cancelled meeting.
_CANCELED_RE = re.compile(
    r"\bcancell?ed\b|^\W*cancell?ation\b|\bnotice of (?:meeting )?cancell?ation\b|\bmeeting cancell?ation\b",
    re.IGNORECASE,
)
_OTHER_LANGUAGE_RE = re.compile(
    r"espa[nñ]ol|spanish|chinese|vietnamese|korean|tagalog|[\u4e00-\u9fff]",
    re.IGNORECASE,
)
_ADD_ON_RE = re.compile(
    r"supplement|addend|draft", re.IGNORECASE
)  # not the whole document, or not the final one
_AMENDED_RE = re.compile(r"amend|revised", re.IGNORECASE)
# Swagit's /events/<id> is a live-stream page; a recording is /videos/<id>.
_LIVE_PAGE_RE = re.compile(r"//[^/]*\.swagit\.com/events/", re.IGNORECASE)


class NotAPortal(PlatformFetchError):
    """The host is the vendor's own, not a government's portal."""

    status = "not_configured"


def tenant(value: str) -> str | None:
    """The tenant of a PrimeGov portal address, or of a bare tenant name; ``None`` when it is neither."""
    raw = (value or "").strip().lower()
    if not raw:
        return None
    host = urlsplit(raw if "//" in raw else "https://" + raw).hostname or ""
    slug = host.removesuffix(f".{DOMAIN}") if host.endswith(f".{DOMAIN}") else raw
    if not _TENANT_RE.fullmatch(slug) or f"{slug}.{DOMAIN}" in NOT_PORTALS:
        return None
    return slug


def portal_url(host: str) -> str:
    return f"https://{host}/public/portal"


def document_url(host: str, doc: dict[str, Any]) -> str | None:
    """The address the portal's own page opens for one ``documentList`` entry."""
    base = f"https://{host}/"
    link = doc.get("link")
    if isinstance(link, str) and link.strip():
        url = urljoin(base, link.strip())
        return url if url.startswith(("https://", "http://")) else None
    template_id, document_id = doc.get("templateId"), doc.get("id")
    if isinstance(template_id, int) and template_id > 0:
        param = f"meetingTemplateId={template_id}"
    elif isinstance(document_id, int) and document_id > 0:
        param = f"compiledMeetingDocumentFileId={document_id}"
    else:
        return None
    if doc.get("compileOutputType") == _HTML:
        return f"{base}Portal/Meeting?{param}"
    return f"{base}Public/CompiledDocument?{param}&compileOutputType={doc.get('compileOutputType')}"


def _name(doc: dict[str, Any]) -> str:
    return " ".join(str(doc.get("templateName") or "").split())


def _rank(doc: dict[str, Any], kind: str) -> tuple[Any, ...]:
    """Lowest first: English, a whole final document, PDF before HTML, then the plainest of them."""
    name = _name(doc).lower()
    return (
        bool(_OTHER_LANGUAGE_RE.search(name)),
        bool(_ADD_ON_RE.search(name)),
        doc.get("compileOutputType") != _PDF,
        "packet" in name
        if kind == "agenda"
        else "action" in name,  # "Action Minutes" list only the votes
        not _AMENDED_RE.search(name),
        doc.get("templateSortOrder") or 0,
        doc.get("id") or 0,
    )


def document_of(host: str, documents: list[dict[str, Any]], kind: str) -> str | None:
    """The one ``agenda`` or ``minutes`` address among a meeting's documents."""
    found: list[tuple[tuple[Any, ...], str]] = []
    for doc in documents:
        name = _name(doc).lower()
        named = (
            "minutes" if "minute" in name else "agenda" if "agenda" in name else None
        )
        if named != kind or doc.get("compileOutputType") not in (_PDF, _HTML):
            continue
        url = document_url(host, doc)
        if url:
            found.append((_rank(doc, kind), url))
    return min(found)[1] if found else None


def _date(value: Any) -> date | None:
    """``dateTime`` is local time with no zone, so its first ten characters are the meeting's day."""
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _video(event: dict[str, Any]) -> str | None:
    """``videoUrl`` when the portal's page shows its video button (``isShowVideoIcon``)."""
    url = str(event.get("videoUrl") or "").strip()
    if not event.get("isShowVideoIcon") or not url.startswith(("https://", "http://")):
        return None
    # Some portals save "watch?v=<id>?feature=share", which hides the id inside "v".
    head, sep, query = url.partition("?")
    return head + sep + query.replace("?", "&")


def parse_meetings(
    events: list[dict[str, Any]],
    *,
    host: str,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    today: date | None = None,
) -> list[PlatformMeeting]:
    """One meeting per id in the lists. A meeting in both lists keeps the later entry and the documents of both."""
    today = today or date.today()
    by_id: dict[Any, dict[str, Any]] = {}
    for event in events:
        if not isinstance(event, dict) or event.get("id") is None:
            continue
        held = by_id.get(event["id"], {})
        docs = {
            (d.get("id"), d.get("templateId"), d.get("compileOutputType")): d
            for d in [
                *(held.get("documentList") or []),
                *(event.get("documentList") or []),
            ]
            if isinstance(d, dict)
        }
        by_id[event["id"]] = {**held, **event, "documentList": list(docs.values())}

    meetings: list[PlatformMeeting] = []
    for event_id, event in by_id.items():
        when = _date(event.get("dateTime"))
        if since and when and when < since:
            continue
        documents = event["documentList"]
        title = " ".join(html.unescape(str(event.get("title") or "")).split()) or None
        canceled = any(
            _CANCELED_RE.search(text) for text in (title or "", *map(_name, documents))
        )
        video = _video(event)
        live_page = video if video and _LIVE_PAGE_RE.search(video) else None
        if live_page or (when and when > today):  # nothing has been recorded there
            video = None
        agenda = document_of(host, documents, "agenda")
        web_page = next(
            (
                url
                for d in documents
                if d.get("compileOutputType") == _HTML
                and "agenda" in _name(d).lower()
                and (url := document_url(host, d))
            ),
            None,
        )
        raw: dict[str, Any] = {
            "id": event_id,
            "committeeId": event.get("committeeId"),
            "isCanceled": canceled,
        }
        if live_page:
            raw["livePageUrl"] = live_page
        meetings.append(
            PlatformMeeting(
                platform=PLATFORM,
                meeting_uid=f"{host}:{event_id}",
                portal=host,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                title=title,  # the list names a committee only by number, so body_name stays empty
                meeting_date=when,
                meeting_time=str(event.get("time") or "").strip() or None,
                location=" ".join(str(event.get("location") or "").split()) or None,
                agenda_url=agenda,
                minutes_url=document_of(host, documents, "minutes"),
                video_url=video,
                video_url_source=PLATFORM if video else None,
                detail_url=web_page or portal_url(host),
                has_video=bool(video),
                raw=raw,
            )
        )
    return meetings


async def _get_list(http: PoliteClient, url: str) -> list[dict[str, Any]]:
    page = await http.get(url)
    if (
        urlsplit(str(getattr(page, "url", url)))
        .path.lower()
        .startswith(("/login", "/account"))
    ):
        raise Blocked(f"{url}: sent to a login page")
    try:
        payload = json.loads(page.text)
    except ValueError as exc:
        raise PlatformFetchError(f"{url}: not JSON") from exc
    if not isinstance(payload, list):
        raise PlatformFetchError(f"{url}: expected a JSON list")
    return payload


async def read_meetings(
    http: PoliteClient,
    host: str,
    *,
    since: date | None = None,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    today: date | None = None,
) -> list[PlatformMeeting]:
    """The portal's upcoming meetings and each year's past ones. Any refusal stops the portal (the error is raised)."""
    if host in NOT_PORTALS:
        raise NotAPortal(f"{host} is PrimeGov's own site, not a government's portal")
    today = today or date.today()
    api = f"https://{host}/api/v2/PublicPortal"
    events = await _get_list(http, f"{api}/ListUpcomingMeetings")
    for year in range(today.year, (since or today).year - 1, -1):
        events += await _get_list(http, f"{api}/ListArchivedMeetings?year={year}")
    meetings = parse_meetings(
        events,
        host=host,
        since=since,
        jurisdiction_id=jurisdiction_id,
        state_code=state_code,
        today=today,
    )
    logger.info("primegov {}: {} meetings since {}", host, len(meetings), since)
    return meetings
