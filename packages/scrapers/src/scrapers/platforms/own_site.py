"""Read the agenda and minutes files on a government's own agendas page (#4572).

The website survey saved, for 3,781 governments with no meeting platform, the page on their own site that holds agendas
and minutes (``bronze.bronze_jurisdiction_page_link``, kind ``agenda_page``, #4379). This reader fetches each of those
pages, takes the dated agenda and minutes files linked on it and lists them as meetings in
``bronze.bronze_platform_meeting`` with ``platform = 'own_website'``. Agendas are usually posted days ahead, so the
meetings dated today or later are upcoming meetings even where there is no video. The files themselves are read later by
:mod:`scrapers.platforms.doctext`; this pass fetches only the agendas page.

One meeting per body and date, the agenda and the minutes on the same row. ``meeting_uid`` is
``<host>:<jurisdiction_id>:<YYYY-MM-DD>:<body-slug>``; a second paper of the same kind that day, for the same body, adds ``:<n>``. The id
does not depend on the order the page lists its links in.

Which links are files is decided by :func:`scrapers.discovery.page_links.agenda_file`, the same rule the survey used to
save the page, so a menu link, a form, a calendar, a news story, a template or "10 minutes" is left out.

Rules (AGENTS.md, Scraping): the page is fetched by the survey's :class:`~scrapers.discovery.survey_meeting_sources.Fetcher`
(identifies as ``open-navigator``; one request at a time per host and at least 2 seconds apart, longer for a
Crawl-delay; a government's own host skips robots Disallow, other hosts honour it; the one home-line retry over the
VPN; no login and no bot-check bypass). A 403, 429 or bot check stops that host for the rest of the run.

Usage::

    python -m scrapers.platforms.own_site --limit 100                 # dry run, most populous governments first
    python -m scrapers.platforms.own_site --states AL --types county --apply
    python -m scrapers.platforms.own_site --since 2026-01-01 --apply
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urljoin, urlsplit

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.discovery.page_links import _MINUTES_AS_TIME, agenda_file
from scrapers.discovery.survey_meeting_sources import (
    LINK_TABLE,
    SELECTABLE_TYPES,
    Fetcher,
    parse_csv,
    repo_root,
    warehouse_dsn,
)
from scrapers.platforms.dates import all_dates, url_date
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "own_website"
FOUND_VIA = "own_site"
MIN_HOST_INTERVAL_S = 2.0
DEFAULT_CONCURRENCY = 16
# A date this far ahead is a misread, not a posted meeting.
MAX_DAYS_AHEAD = 400

_MINUTES = re.compile(r"\bminutes\b", re.IGNORECASE)
_AGENDA = re.compile(r"\b(?:agendas?|packets?)\b", re.IGNORECASE)
_REVISED = re.compile(r"\b(?:amended|revised|corrected|supplement(?:al)?|addendum|updated|late)\b", re.IGNORECASE)
_BODY_WORDS = frozenset({
    "council", "commission", "commissioners", "board", "committee", "authority", "trustees", "selectmen", "selectboard",
    "supervisors",
})
# Words in a title that say what or when, not whose, meeting it is.
_NOISE = frozenset({
    "agenda", "agendas", "minutes", "packet", "packets", "meeting", "meetings", "draft", "approved", "revised",
    "amended", "regular", "special", "work", "session", "workshop", "annual", "public", "hearing", "final", "summary",
    "notice", "the", "and", "pdf", "doc", "docx", "rtf", "odt", "of", "a", "for", "to", "in", "on", "view", "download",
    "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "january", "february",
    "march", "april", "june", "july", "august", "september", "october", "november", "december", "mtg", "regularly",
    "scheduled", "emergency", "called", "adjourned", "organizational", "reorganization", "combined", "complete",
    "full", "posted", "file", "document", "documents", "no", "st", "nd", "rd", "th",
})


@dataclass(frozen=True)
class Paper:
    """One agenda or minutes file found on a page."""

    url: str
    text: str
    kind: str  # 'agenda' | 'minutes'
    when: date
    page: str  # the agendas page it was listed on
    body: str | None = None


def host_of(url: str) -> str:
    """The page's host as it is written in a meeting id (lower case, no ``www.``)."""
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.")


def body_from_text(text: str | None) -> str | None:
    """Whose meeting a title or file name is, when it names a body: ``City Council Regular Agenda`` gives ``City Council``."""
    if not text:
        return None
    cleaned = re.sub(r"\.(?:pdf|docx?|rtf|odt)\b", " ", unquote(text), flags=re.IGNORECASE)
    cleaned = re.sub(r"[_\-+/.,:;()\[\]|]|%20|&amp;", " ", cleaned.lower())
    words = [w for w in re.findall(r"[a-z']+", cleaned)]
    idx = next((i for i, w in enumerate(words) if w in _BODY_WORDS), None)
    if idx is None:
        return None
    start = idx
    while start > 0 and idx - start < 3 and words[start - 1] not in _NOISE:
        start -= 1
    end = idx + 1
    if words[end:end + 1] == ["of"] and end + 1 < len(words) and words[end + 1] not in _NOISE:  # "Board of Commissioners"
        end += 2
        if end < len(words) and words[end] in _BODY_WORDS:
            end += 1
    phrase = words[start:end]
    return " ".join(phrase).title() if phrase else None


def _slug(text: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "meeting").lower()).strip("-") or "meeting"


def paper_kind(text: str, url: str, page_url: str) -> str | None:
    """``agenda`` or ``minutes`` from the link text, then its address, then the page's address; None when unclear.

    A title that says both ("Agenda and Minutes") is one paper and counts as the agenda. "Minutes" as a length of time
    ("in 10 minutes") is not a word of the record.
    """
    for source, both in ((text, "agenda"), (_file_words(url), None), (_file_words(page_url), None)):
        source = _MINUTES_AS_TIME.sub(" ", source or "")
        agenda, minutes = bool(_AGENDA.search(source)), bool(_MINUTES.search(source))
        if agenda and minutes:
            if both:
                return both
            continue
        if agenda or minutes:
            return "agenda" if agenda else "minutes"
    return None


def _file_words(url: str) -> str:
    return re.sub(r"[-_/.+]|%20|%2f", " ", urlsplit(url).path.lower())


def page_heading(html: str) -> str | None:
    """The body a page is about, from its first heading or its title, when one names a body."""
    soup = BeautifulSoup(html, "html.parser")
    for node in (*soup.find_all("h1")[:2], soup.title):
        found = body_from_text(node.get_text(" ", strip=True)) if node is not None else None
        if found:
            return found
    return None


def papers_from_page(html: str, page_url: str, *, final_url: str | None = None) -> list[Paper]:
    """The dated agenda and minutes files linked on one agendas page. Undated files and other links are left out."""
    base = final_url or page_url
    soup = BeautifulSoup(html, "html.parser")
    heading = page_heading(html)
    found: dict[str, Paper] = {}
    for node in soup.find_all("a"):
        href = node.get("href")
        if not isinstance(href, str) or not href.strip() or href.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        url = urljoin(base, href.strip()).split("#", 1)[0]
        text = " ".join(node.get_text(" ", strip=True).split())
        if not text:
            text = " ".join(str(node.get("title") or node.get("aria-label") or "").split())
        link = agenda_file(url, text, page_url, page_url)
        if link is None:
            continue
        dates = all_dates(text)
        if len(dates) > 1:
            continue  # "Minutes 1/7 to 2/4": a range, not one meeting
        when = next(iter(dates)) if dates else url_date(url)
        kind = paper_kind(text, url, page_url)
        if when is None or kind is None:
            continue
        body = body_from_text(text) or body_from_text(unquote(urlsplit(url).path.rsplit("/", 1)[-1])) or heading
        found.setdefault(url, Paper(url, text[:200], kind, when, page_url.split("#", 1)[0], body))
    return list(found.values())


def meetings_from_papers(
    papers: Sequence[Paper],
    *,
    portal: str,
    jurisdiction_id: str | None = None,
    state_code: str | None = None,
    since: date | None = None,
    today: date | None = None,
) -> list[PlatformMeeting]:
    """One meeting per body and date, with its agenda and minutes; the same on every run whatever order ``papers`` is in."""
    today = today or date.today()
    host = host_of(portal)
    newest = today + timedelta(days=MAX_DAYS_AHEAD)
    unique: dict[str, Paper] = {}
    for p in sorted(papers, key=lambda p: (p.page, p.url)):
        if (since and p.when < since) or p.when > newest:
            continue
        unique.setdefault(p.url, p)
    # An amended or revised agenda is the second paper; the original keeps the plain id.
    kept = sorted(unique.values(), key=lambda p: (p.when, bool(_REVISED.search(p.text + " " + p.url)), p.url))
    # A paper whose title names no body is the page's general meeting that day. It never borrows another paper's body:
    # that would change its id once a second body's paper is posted, and the store keeps the old row (#4587 review).
    meetings: dict[str, PlatformMeeting] = {}
    taken: Counter[tuple[str, str]] = Counter()  # (base uid, kind) -> papers placed so far
    for p in kept:
        body = p.body
        # Two governments can post on one host (a county's site for its towns): the id names the government too.
        base = f"{host}:{jurisdiction_id + ':' if jurisdiction_id else ''}{p.when.isoformat()}:{_slug(body)}"
        taken[(base, p.kind)] += 1
        n = taken[(base, p.kind)]
        uid = base if n == 1 else f"{base}:{n}"
        found = meetings.get(uid)
        if found is None:
            found = meetings[uid] = PlatformMeeting(
                platform=PLATFORM,
                meeting_uid=uid,
                portal=portal,
                jurisdiction_id=jurisdiction_id,
                state_code=state_code,
                body_name=body,
                title=f"{body} meeting" if body else None,
                meeting_date=p.when,
                detail_url=p.page,
                raw={"papers": []},
            )
        setattr(found, f"{p.kind}_url", p.url)
        found.raw["papers"].append({"url": p.url, "text": p.text, "kind": p.kind, "page": p.page})
    return sorted(meetings.values(), key=lambda m: (m.meeting_date or date.min, m.meeting_uid))


# ---------------------------------------------------------------------------------------------------- reading


@dataclass
class Government:
    jurisdiction_id: str
    state_code: str | None
    jurisdiction_type: str | None
    population: int | None
    pages: list[str]


def load_governments(
    types: Sequence[str] = (), states: Sequence[str] = (), limit: int = 0, dsn: str | None = None
) -> list[Government]:
    """Governments with a saved agendas page, the most people first. ``limit`` counts pages."""
    import psycopg2

    sql = (
        f"SELECT l.jurisdiction_id, l.state_code, l.jurisdiction_type, l.url, p.population "
        f"FROM {LINK_TABLE} l LEFT JOIN (SELECT jurisdiction_id, max(population) AS population "
        f"FROM public.jurisdictions GROUP BY jurisdiction_id) p USING (jurisdiction_id) WHERE l.kind = 'agenda_page'"
    )
    params: list[Any] = []
    if types:
        sql += " AND l.jurisdiction_type = ANY(%s)"
        params.append(list(types))
    if states:
        sql += " AND l.state_code = ANY(%s)"
        params.append([s.upper() for s in states])
    sql += " ORDER BY p.population DESC NULLS LAST, l.jurisdiction_id, l.url"
    if limit:
        sql += " LIMIT %s"
        params.append(int(limit))
    conn = psycopg2.connect(dsn or warehouse_dsn())
    try:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
    finally:
        conn.close()
    out: dict[str, Government] = {}
    for jid, state, jtype, url, population in rows:
        gov = out.setdefault(jid, Government(jid, state, jtype, int(population) if population is not None else None, []))
        gov.pages.append(url)
    return list(out.values())


@dataclass
class PageRead:
    url: str
    outcome: str  # ok | blocked | robots_disallowed | unreachable
    reason: str | None = None
    papers: int = 0
    seconds: float = 0.0


async def read_government(
    fetcher: Any,
    gov: Government,
    *,
    since: date | None,
    stopped: dict[str, str],
    today: date | None = None,
    host_locks: dict[str, asyncio.Lock] | None = None,
) -> tuple[list[PortalResult], list[PageRead]]:
    """Fetch a government's agendas pages and list the meetings on them: one result per host, since two pages on a host
    can list the agenda and the minutes of one meeting.

    ``stopped`` holds the hosts a 403, 429 or bot check stopped earlier in the run; no page of theirs is requested.
    ``host_locks`` makes two governments on one host fetch in turn, so the stop is seen before the next request.
    """
    host_locks = host_locks if host_locks is not None else {}
    by_host: dict[str, list[Paper]] = {}
    reads: dict[str, list[PageRead]] = {}
    for url in sorted(set(gov.pages)):
        host = host_of(url)
        reads.setdefault(host, [])
        by_host.setdefault(host, [])
        async with host_locks.setdefault(host, asyncio.Lock()):
            if host in stopped:
                reads[host].append(PageRead(url, "blocked", f"host stopped earlier: {stopped[host]}"))
                continue
            began = time.monotonic()
            page = await fetcher.fetch(url)
            read = PageRead(url, page.outcome, page.reason, seconds=time.monotonic() - began)
            if page.outcome == "blocked":
                stopped[host] = page.reason or "blocked"
                logger.warning("{}: {}; no more requests to this host this run", host, page.reason)
            elif page.outcome == "ok":
                papers = papers_from_page(page.html, url, final_url=page.final_url)
                by_host[host] += papers
                read.papers = len(papers)
        reads[host].append(read)
    results: list[PortalResult] = []
    for host, papers in by_host.items():
        pages = sorted({r.url for r in reads[host]})
        portal = pages[0]
        result = PortalResult(
            platform=PLATFORM, portal=portal, portal_url=portal, jurisdiction_id=gov.jurisdiction_id,
            state_code=gov.state_code, found_via=FOUND_VIA,
        )
        result.meetings = meetings_from_papers(
            papers, portal=portal, jurisdiction_id=gov.jurisdiction_id, state_code=gov.state_code, since=since,
            today=today,
        )
        outcomes = Counter(r.outcome for r in reads[host])
        if outcomes["ok"]:
            result.status = "ok" if result.meetings else "empty"
        else:
            worst = next(r for r in reads[host])
            result.status = {"unreachable": "error"}.get(worst.outcome, worst.outcome)
        result.detail = f"{len(result.meetings)} meetings from {len(papers)} files on {outcomes['ok']} of {len(pages)} pages"[:500]
        if not outcomes["ok"] and reads[host][0].reason:
            result.detail = f"{reads[host][0].reason}"[:500]
        results.append(result)
    return results, [r for rs in reads.values() for r in rs]


def summarize(results: Sequence[PortalResult], reads: Sequence[PageRead], seconds: float, today: date | None = None) -> dict[str, Any]:
    today = today or date.today()
    meetings = [m for r in results for m in r.meetings]
    fetched = [r for r in reads if r.reason is None or not r.reason.startswith("host stopped")]
    failed = Counter(f"{r.outcome}:{(r.reason or '')[:40]}" for r in fetched if r.outcome != "ok")
    return {
        "pages": len(reads),
        "pages_fetched": len(fetched),
        "pages_ok": sum(1 for r in reads if r.outcome == "ok"),
        "pages_failed": dict(failed),
        "governments": len({r.jurisdiction_id for r in results}),
        "governments_with_meetings": len({r.jurisdiction_id for r in results if r.meetings}),
        "meetings": len(meetings),
        "agenda_files": sum(1 for m in meetings if m.agenda_url),
        "minutes_files": sum(1 for m in meetings if m.minutes_url),
        "upcoming_meetings": sum(1 for m in meetings if m.meeting_date and m.meeting_date >= today),
        "upcoming_governments": len({m.jurisdiction_id for m in meetings if m.meeting_date and m.meeting_date >= today}),
        "seconds": round(seconds, 1),
        "seconds_per_page": round(seconds / len(reads), 2) if reads else None,
        "statuses": dict(Counter(r.status for r in results)),
    }


async def run(args: argparse.Namespace, store: Any) -> tuple[dict[str, Any], list[PortalResult]]:
    governments = load_governments(parse_csv(args.types), parse_csv(args.states), args.limit)
    logger.info("{:,} governments, {:,} agendas pages, most populous first", len(governments),
                sum(len(g.pages) for g in governments))
    fetcher = Fetcher(concurrency=args.concurrency, use_browser=args.browser, min_interval_s=MIN_HOST_INTERVAL_S)
    queue: asyncio.Queue[Government] = asyncio.Queue()
    for g in governments:
        queue.put_nowait(g)
    results: list[PortalResult] = []
    reads: list[PageRead] = []
    stopped: dict[str, str] = {}
    host_locks: dict[str, asyncio.Lock] = {}
    today = date.today()  # one date window for the whole run, even across midnight
    done = 0
    started = time.monotonic()

    async def worker() -> None:
        nonlocal done
        while True:
            try:
                gov = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            try:
                got, page_reads = await read_government(
                    fetcher, gov, since=args.since, stopped=stopped, today=today, host_locks=host_locks
                )
                if store is not None and args.apply:
                    for res in got:
                        store.write_portal(res)  # synchronous: no other task runs mid-write
            except Exception as exc:  # noqa: BLE001 - one government's failure must not stop the run
                logger.error("{}: {!r}", gov.jurisdiction_id, exc)
                continue
            results.extend(got)
            reads.extend(page_reads)
            done += 1
            logger.info("[{}/{}] {} {}: {}", done, len(governments), gov.jurisdiction_id,
                        ",".join(r.status for r in got), sum(len(r.meetings) for r in got))

    try:
        await asyncio.gather(*(worker() for _ in range(max(1, args.concurrency))))
    finally:
        await fetcher.close()
    summary = summarize(results, reads, time.monotonic() - started, today=today)
    summary.update({"since": args.since.isoformat(), "applied": bool(args.apply), "hosts_stopped": stopped})
    return summary, results


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--types", help=f"only these, comma-separated ({', '.join(SELECTABLE_TYPES)})")
    p.add_argument("--states", help="only these state codes, comma-separated")
    p.add_argument("--limit", type=int, default=0, help="most agendas pages to read (most populous governments first)")
    p.add_argument("--since", type=date.fromisoformat, default=date.today() - timedelta(days=365),
                   help="keep files dated on or after this day (default: a year ago)")
    p.add_argument("--concurrency", type=int, default=DEFAULT_CONCURRENCY,
                   help="most governments read at once (every host still gets one request at a time, 2 s apart)")
    p.add_argument("--browser", action="store_true", help="render a page whose links are built by JavaScript")
    p.add_argument("--apply", action="store_true", help="write to the local warehouse (bronze_platform_meeting)")
    p.add_argument("--report-dir", type=Path, help="write the run's meetings and summary here as JSON")
    p.add_argument("--dsn", help="warehouse DSN (default: local warehouse, never Neon)")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if set(parse_csv(args.types)) - set(SELECTABLE_TYPES):
        build_parser().error(f"--types must be some of {', '.join(SELECTABLE_TYPES)}")
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    store = None
    if args.apply:
        from scrapers.platforms.store import PlatformStore

        store = PlatformStore(args.dsn)
        store.ensure_tables()
    try:
        summary, results = asyncio.run(run(args, store))
    finally:
        if store is not None:
            store.close()
    out = args.report_dir or repo_root() / "data" / "cache" / "platform_meetings"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    detail = [
        {"portal": r.portal, "jurisdiction_id": r.jurisdiction_id, "status": r.status, "detail": r.detail,
         "meetings": [{"uid": m.meeting_uid, "date": m.meeting_date, "body": m.body_name, "agenda": m.agenda_url,
                       "minutes": m.minutes_url, "page": m.detail_url} for m in r.meetings]}
        for r in results
    ]
    (out / f"own_site_{stamp}.json").write_text(json.dumps({"summary": summary, "portals": detail}, indent=1, default=str))
    logger.success("Summary: {}", json.dumps(summary, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
