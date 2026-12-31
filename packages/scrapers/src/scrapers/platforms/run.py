"""Read Granicus and Legistar portals into bronze (#536).

Reads the portals of the data center governments from the #460 survey, then finds
more Legistar portals by URL pattern (see :mod:`scrapers.platforms.discover`), and
lands every meeting in ``bronze.bronze_platform_meeting`` (captions in
``bronze_platform_meeting_caption``, portal statuses in ``bronze_platform_portal``).

Videos without captions are marked ``transcription_status = 'queued_whisper'``; they
are transcribed later by Colab Whisper (#489), never here. ``--export-whisper-queue``
writes that queue as a TSV (``platform, meeting_uid, meeting_date, video_url``).

Usage::

    python -m scrapers.platforms.run --known-sources --since 2026-11-27 --apply     # every known portal (#3180)
    python -m scrapers.platforms.run --known-sources --concurrency 16 --apply      # 16 hosts at once (#3562)
    python -m scrapers.platforms.run --data-center --pattern-target 20            # dry run
    python -m scrapers.platforms.run --data-center --pattern-target 20 --apply
    python -m scrapers.platforms.run --data-center --state-code FL --apply   # only the FL survey portals (#1425)
    python -m scrapers.platforms.run --legistar-client dakota --apply
    python -m scrapers.platforms.run --primegov-tenant sanantonio --since 2026-01-01          # one PrimeGov portal (#5748)
    python -m scrapers.platforms.run --jurisdiction-id tuscaloosa_0177256 --apply   # current sources from the dated history (#1824)
    python -m scrapers.platforms.run --export-whisper-queue data/cache/platform_meetings/whisper_queue.tsv
    python -m scrapers.platforms.run --platform civicplus_agenda_center --missing-board --concurrency 4 --limit 20 --apply   # board names (#5716)
    python -m scrapers.platforms.run --due --max-minutes 90 --apply          # the portals due tonight (#5725)

``--missing-board`` reads again the known CivicPlus Agenda Center portals whose held meetings have no board, one page
(and robots.txt) each, places with the most recent recordings first. A held row keeps its government and its links, and
no name is cleared. It stops after 5 portals in a row refuse, or 10 in all, and a second run goes on where the first
stopped.

``--due`` reads the portals the nightly job should read tonight (``discover.due_targets``: those with a meeting near
this week every night, a recent one every third night, the others once a week), the last 45 days and everything ahead. It never empties a held value or link,
and counts what it added from the warehouse. See :mod:`scrapers.platforms.due` for when it stops.

Up to ``--concurrency`` portals (default 16, or 4 with ``--missing-board``) are read at once, each on a different host, and
every host still gets one request at a time (#3562). Portals that share one vendor host (every
Legistar client is read from ``webapi.legistar.com``, every Vimeo portal from ``vimeo.com``) are
read one after another. A 403, 429 or bot check stops that host for the rest of the run.

Free: public pages and the public Legistar Web API only. Local warehouse only.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import time
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Container, Mapping, Optional, Sequence

from loguru import logger

from scrapers.platforms import (
    boardbook,
    due,
    eboard,
    granicus,
    legistar,
    powerdms,
    primegov,
    public_portals,
    public_video,
    refused,
)
from scrapers.platforms.discover import (
    SHARED_HOST_PLATFORMS,
    PortalTarget,
    due_targets,
    landed_targets,
    load_candidates,
    load_survey_rows,
    missing_board_targets,
    one_host_refused,
    probe_legistar,
    registered_targets,
    survey_targets,
)
from scrapers.platforms.http import PoliteClient, pace_key
from scrapers.discovery.meeting_source_history import classify_portal_result
from scrapers.platforms.model import PortalResult


def report_dir() -> Path:
    from scrapers.discovery.survey_meeting_sources import repo_root

    return repo_root() / "data" / "cache" / "platform_meetings"


async def read_target(
    http: PoliteClient, t: PortalTarget, args: argparse.Namespace, store: Any
) -> PortalResult:
    if t.platform == "granicus":
        return await granicus.read_portal(
            http,
            t.portal,
            view_ids=args.granicus_view_id or [1, 2, 3],
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    if t.platform in public_video.READABLE:
        return await public_video.read_portal(
            http,
            url=t.url or t.portal,
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    if t.platform in powerdms.READABLE:
        return await powerdms.read_portal(
            http,
            url=t.url or t.portal,
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    if t.platform in boardbook.READABLE:
        return await boardbook.read_portal(
            http,
            url=t.url or t.portal,
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    if t.platform in eboard.READABLE:
        return await eboard.read_portal(
            http,
            url=t.url or t.portal,
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    if t.platform in public_portals.READABLE:
        return await public_portals.read_portal(
            http,
            platform=t.platform,
            url=t.url or t.portal,
            since=args.since,
            jurisdiction_id=t.jurisdiction_id,
            state_code=t.state_code,
            found_via=t.found_via,
            data_center=t.data_center,
        )
    known = store.known_modified("legistar", t.portal) if store is not None and not args.full else None
    return await legistar.read_client(
        http,
        t.portal,
        since=args.since,
        jurisdiction_id=t.jurisdiction_id,
        state_code=t.state_code,
        granicus_host=t.granicus_host,
        max_events=args.max_events,
        known_modified=known,
        found_via=t.found_via,
        data_center=t.data_center,
    )


DEFAULT_CONCURRENCY = 16
#: How far back a run reads unless ``--since`` says otherwise (``--due`` reads ``due.SINCE_DAYS``).
DEFAULT_SINCE = date(2025, 1, 1)

#: The platform whose listing names a board, for ``--missing-board`` (#5716).
BOARD_PLATFORM = "civicplus_agenda_center"
#: ``--missing-board`` stops the whole run after this many portals in a row refuse: CivicPlus runs many of these sites,
#: so refusals in a row mean the vendor wants us to back off, not only one government.
STOP_AFTER_REFUSALS = 5
#: ... and after this many in all, so refusals between answers stop it too.
STOP_AFTER_REFUSALS_IN_ALL = 10
#: Fewer hosts at once than other runs: many of these sites are one vendor's.
BOARD_CONCURRENCY = 4
#: ``--missing-board`` only fills. A held row keeps its government, and a link the page no longer shows stays.
BOARD_KEEP = ("jurisdiction_id", "state_code")
BOARD_FILL = ("agenda_url", "minutes_url")


def target_host(t: PortalTarget) -> str:
    """The host a portal's reads go to, by :func:`pace_key` (#3562).

    Legistar clients all read ``webapi.legistar.com``; Vimeo portals read ``vimeo.com``; a CivicClerk
    tenant reads its own API host; CivicWeb, Granicus and the rest read the portal's own host.
    PrimeGov portals are one vendor's service whose robots.txt asks crawlers to stay out, so they are read one after
    another (#5748); a refusal still stops only the portal that gave it.
    """
    if t.platform == "legistar":
        return pace_key(legistar.API_BASE)
    if t.platform in public_video.READABLE:
        return pace_key("vimeo.com")
    if t.platform == "civicclerk":
        tenant = public_portals.civicclerk_tenant(t.url or t.portal)
        if tenant:
            return pace_key(f"{tenant}.api.civicclerk.com")
    if t.platform == "granicus":
        return pace_key(granicus.portal_host(t.portal))
    if t.platform == primegov.PLATFORM:
        return primegov.DOMAIN
    return pace_key(t.url or t.portal)


def group_by_host(targets: Sequence[PortalTarget]) -> list[list[PortalTarget]]:
    """Targets grouped by :func:`target_host`, in first-seen order; each group is read one portal at a time."""
    groups: dict[str, list[PortalTarget]] = {}
    for t in targets:
        groups.setdefault(target_host(t), []).append(t)
    return list(groups.values())


async def read_targets(
    http: PoliteClient,
    targets: Sequence[PortalTarget],
    args: argparse.Namespace,
    store: Any,
    *,
    concurrency: int = DEFAULT_CONCURRENCY,
) -> list[PortalResult]:
    """Read every target, up to ``concurrency`` hosts at once; results come back in target order (#3562).

    Each host's portals are read one after another by one worker, so two portals on one host
    (``webapi.legistar.com``) never run side by side; the client's per-host lock keeps any other
    request to that host (a shared caption or robots host) one at a time as well. A host that
    answered 403, 429 or a bot check is stopped in the client, so its remaining portals come
    back ``blocked`` without a request.

    With ``--missing-board`` a refusal also ends its server's group, no more portals are started once
    :data:`STOP_AFTER_REFUSALS` in a row or :data:`STOP_AFTER_REFUSALS_IN_ALL` in all were refused, and only the portals
    read come back.
    """
    board_run = getattr(args, "missing_board", False)
    by_host: dict[str, list[int]] = {}
    for i, t in enumerate(targets):
        # A board run holds many sites under both names, x.gov and www.x.gov: one server, so one worker reads both.
        host = target_host(t).removeprefix("www.") if board_run else target_host(t)
        by_host.setdefault(host, []).append(i)
    results: dict[int, PortalResult] = {}
    queue: asyncio.Queue[list[int]] = asyncio.Queue()
    for g in by_host.values():
        queue.put_nowait(g)
    total = len(targets)
    refused_in_a_row = refused = 0

    def enough_refused() -> bool:
        return refused_in_a_row >= STOP_AFTER_REFUSALS or refused >= STOP_AFTER_REFUSALS_IN_ALL

    async def worker() -> None:
        nonlocal refused_in_a_row, refused
        while True:
            try:
                group = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            vimeo: list[PortalResult] = []
            for i in group:
                if board_run and enough_refused():
                    return
                t = targets[i]
                res = await read_target(http, t, args, store)
                results[i] = res
                if res.status == "blocked":
                    already = enough_refused()
                    refused_in_a_row += 1
                    refused += 1
                    if board_run and not already and enough_refused():
                        logger.warning("{} portals refused, {} of them in a row; starting no more. Run again later to "
                                       "go on.", refused, refused_in_a_row)
                elif res.status in ("ok", "empty") and refused_in_a_row < STOP_AFTER_REFUSALS:
                    refused_in_a_row = 0
                if store is not None and args.apply:
                    if board_run:
                        store.write_portal(res, keep=BOARD_KEEP, fill=BOARD_FILL)
                    else:
                        store.write_portal(res)  # synchronous: no other task runs mid-write
                if total > 1:
                    logger.info("[{}/{}] {} {}: {} ({} meetings)", len(results), total, t.platform, t.portal,
                                res.status, len(res.meetings))
                if board_run and res.status == "blocked":
                    break  # x.gov and www.x.gov are one server: it isn't asked again under its other name
                if t.platform in public_video.READABLE and res.meetings:
                    vimeo.append(res)
            # #5919: Vimeo's captions come after all its lists. A refusal here stops the host, and must not cost a list.
            for res in vimeo:
                held = store.held_captions(res.platform, res.portal) if store is not None else ()
                if await public_video.add_captions(http, res, held=held) and store is not None and args.apply:
                    store.write_portal(res)

    workers = max(1, min(int(concurrency or 1), len(by_host) or 1))
    await asyncio.gather(*(worker() for _ in range(workers)))
    return [results[i] for i in sorted(results)]


def board_summary(
    results: Sequence[PortalResult], *, listed: int, before: tuple[int, int], after: tuple[int, int],
    held: int, named: int, seconds: float,
) -> dict[str, Any]:
    """What a ``--missing-board`` run did. ``before`` / ``after`` are ``(files, files with a board)`` for every portal
    it meant to read; ``held`` / ``named`` are the same two for the portals whose page answered."""
    status = Counter(r.status for r in results)
    read = [r for r in results if r.status in ("ok", "empty")]
    return {
        "portals_listed": listed,
        "portals_asked": len(results),
        "portals_read": len(read),
        "places_read": len({r.jurisdiction_id for r in read}),
        "portals_with_a_board": sum(1 for r in read if any(m.body_name for m in r.meetings)),
        "refused": status["blocked"] + status["robots_disallowed"],
        "errors": status["error"],
        "files_on_pages_with_a_board": sum(
            bool(m.agenda_url) + bool(m.minutes_url) for r in results for m in r.meetings if m.body_name
        ),
        "files_held": held,
        "files_held_with_a_board": named,
        "files_newly_named": after[1] - before[1],
        "seconds": round(seconds, 1),
        "seconds_per_portal": round(seconds / len(results), 2) if results else None,
        "portals_left": listed - len(results),
    }


def board_line(board: dict[str, Any], *, applied: bool) -> str:
    """The one line a ``--missing-board`` run ends with."""
    pace = "no portals asked" if board["seconds_per_portal"] is None else f"{board['seconds_per_portal']} s a portal"
    files = (
        f"{board['files_held_with_a_board']:,} of {board['files_held']:,} held files at them have a board "
        f"({board['files_newly_named']:,} new)"
        if applied
        else f"dry run, nothing written: {board['files_on_pages_with_a_board']:,} files on the pages have a board"
    )
    return (
        f"Board names: {board['portals_read']:,} of {board['portals_asked']:,} portals read "
        f"({board['places_read']:,} places), {board['refused']:,} refused, {board['errors']:,} errors; {files}; "
        f"{pace}; {board['portals_left']:,} portals not asked this run"
    )


@asynccontextmanager
async def remembering_client(min_interval: float, file: Path, refused_lately: Mapping[str, str]) -> AsyncIterator[PoliteClient]:
    """A client that asks nothing of the hosts in ``refused_lately`` and adds the ones that refuse it to ``file``, also when
    the run is stopped halfway (#5725)."""
    async with PoliteClient(min_interval_s=min_interval) as http:
        http.stopped_hosts.update(refused_lately)
        try:
            yield http
        finally:
            refused.note(file, {h: why for h, why in http.stopped_hosts.items() if h not in refused_lately})


def left_alone(t: PortalTarget, refused_hosts: Container[str]) -> bool:
    """The portal's reads or its own pages go to a host that refused us lately (#5725)."""
    return any(refused.bare(h) in refused_hosts for h in (target_host(t), pace_key(t.url or t.portal)))


def write_due(store: Any, res: PortalResult, t: PortalTarget) -> due.Added:
    """Write one ``--due`` read without taking anything from a held row; returns what the warehouse gained (#5725)."""
    due.keep_board_note(res, t)
    uids = [m.meeting_uid for m in res.meetings]
    before = store.held_counts(res.platform, uids) if uids else (0, 0, 0)
    store.write_portal(res, keep=BOARD_KEEP, fill=BOARD_FILL, never_blank=True)
    after = store.held_counts(res.platform, uids) if uids else (0, 0, 0)
    return after[0] - before[0], after[1] - before[1], after[2] - before[2]


def summarize(results: Sequence[PortalResult]) -> dict[str, Any]:
    today = date.today()
    meetings = [m for r in results for m in r.meetings]
    held = [m.meeting_date for m in meetings if m.meeting_date and m.meeting_date <= today]
    # #3180: what "Coming up" can use: meetings dated today or later, and how many already link their agenda.
    upcoming = [m for m in meetings if m.meeting_date and m.meeting_date >= today]
    return {
        "portals": len(results),
        "governments": len({r.jurisdiction_id for r in results if r.jurisdiction_id}),
        "upcoming_meetings": len(upcoming),
        "upcoming_with_agenda_url": sum(1 for m in upcoming if m.agenda_url),
        "upcoming_governments": len({m.jurisdiction_id for m in upcoming if m.jurisdiction_id}),
        "portals_by_status": dict(Counter(f"{r.platform}:{r.status}" for r in results)),
        "meetings_read": len(meetings),
        "with_agenda_url": sum(1 for m in meetings if m.agenda_url),
        "with_minutes_url": sum(1 for m in meetings if m.minutes_url),
        "with_agenda_text": sum(1 for m in meetings if m.agenda_text),
        "with_minutes_text": sum(1 for m in meetings if m.minutes_text),
        "with_captions": sum(1 for m in meetings if m.transcription_status == "captions"),
        "transcription_status": dict(Counter(m.transcription_status for m in meetings)),
        "newest_held_meeting": max(held).isoformat() if held else None,
        "portal_detail": [
            {
                "platform": r.platform, "portal": r.portal, "jurisdiction_id": r.jurisdiction_id,
                "found_via": r.found_via, "data_center": r.data_center, "status": r.status, "detail": r.detail,
                "meetings": len(r.meetings),
                "newest_held": max((m.meeting_date for m in r.meetings if m.meeting_date and m.meeting_date <= today),
                                   default=None),
            }
            for r in results
        ],
    }


def export_whisper_queue(store: Any, out: Path) -> int:
    from scrapers.platforms.store import MEETING_TABLE

    with store._conn.cursor() as cur:  # noqa: SLF001 - read-only helper on the same connection
        cur.execute(
            f"SELECT platform, meeting_uid, meeting_date, video_url FROM {MEETING_TABLE} "
            "WHERE transcription_status = 'queued_whisper' AND meeting_date <= current_date ORDER BY meeting_date DESC NULLS LAST, platform, meeting_uid"
        )
        rows = cur.fetchall()
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["platform", "meeting_uid", "meeting_date", "video_url"])
        w.writerows(rows)
    logger.success("Wrote {:,} queued videos to {}", len(rows), out)
    return len(rows)


_CIVICCLERK_SLUG_RE = re.compile(r"^[a-z0-9-]+$")


def _portal_dedup_key(t: PortalTarget) -> tuple[str, str]:
    if t.platform == "civicclerk":
        return (t.platform, public_portals.civicclerk_tenant(t.portal) or t.portal)
    return (t.platform, t.portal)


def resolve_primegov_tenant(value: str) -> str:
    """Validate and normalize a ``--primegov-tenant`` argument (bare tenant or PrimeGov URL)."""
    slug = primegov.tenant(value)
    if slug is None:
        raise SystemExit(f"invalid --primegov-tenant: {value!r}")
    return slug


def resolve_civicclerk_tenant(value: str) -> str:
    """Validate and normalize a ``--civicclerk-tenant`` argument (bare slug or CivicClerk URL)."""
    raw = (value or "").strip()
    slug = public_portals.civicclerk_tenant(raw)
    if slug is None:
        low = raw.lower()
        if not low or not _CIVICCLERK_SLUG_RE.fullmatch(low) or low in {"www", "api", "portal"}:
            raise SystemExit(f"invalid --civicclerk-tenant: {value!r}")
        slug = low
    return slug


READABLE_PLATFORMS = (
    frozenset({"granicus", "legistar"})
    | public_video.READABLE
    | public_portals.READABLE
    | powerdms.READABLE
    | boardbook.READABLE
    | eboard.READABLE
)


def _history_sources(store: Any, jurisdiction_id: str) -> tuple[list[dict[str, Any]], Optional[str]]:
    """The government's current sources (``ended_at is null``) and its state code."""
    from scrapers.discovery.meeting_source_history import MeetingSourceHistory

    hist = MeetingSourceHistory(store._conn)  # noqa: SLF001
    hist.ensure_table()
    rows = hist.rows(jurisdiction_id, current_only=True)
    with store._conn.cursor() as cur:  # noqa: SLF001
        cur.execute("SELECT state_code FROM public.jurisdictions WHERE jurisdiction_id = %s", (jurisdiction_id,))
        found = cur.fetchone()
    return rows, (found[0] if found else None)


async def probe_source(http: PoliteClient, url: str) -> tuple[str, str]:
    """One GET of a source we have no reader for: (history status, detail). Never retried."""
    from scrapers.discovery.meeting_source_history import classify_fetch
    from scrapers.platforms.http import PlatformFetchError

    try:
        resp = await http.get(url)
    except PlatformFetchError as exc:
        return classify_portal_result(exc.status, str(exc)), str(exc)[:300]
    return classify_fetch(url, resp.status_code, str(resp.url)), f"HTTP {resp.status_code} {resp.url}"


def history_targets(
    rows: Sequence[dict[str, Any]], state_code: Optional[str]
) -> tuple[list[PortalTarget], dict[tuple[str, str], dict[str, Any]], list[dict[str, Any]]]:
    """Portal targets for a government's current sources, the row each came from, and the
    rows with no reader (probed once instead)."""
    targets: list[PortalTarget] = []
    by_portal: dict[tuple[str, str], dict[str, Any]] = {}
    unread: list[dict[str, Any]] = []
    for r in rows:
        if r["platform"] in public_portals.DROPPED:
            # A dropped host is not probed. One GET would be the same connection failure (#3237).
            continue
        if r["platform"] not in READABLE_PLATFORMS:
            unread.append(r)
            continue
        one = survey_targets([{"jurisdiction_id": r["jurisdiction_id"], "state_code": state_code,
                               "platform": r["platform"], "url": r["url"], "data_center_site_id": None}])
        for t in one:
            t.found_via = "history"
            targets.append(t)
            by_portal[(t.platform, t.portal)] = r
    return targets, by_portal, unread


def record_outcomes(
    store: Any, outcomes: Sequence[tuple[dict[str, Any], str, Optional[str]]], *, apply: bool
) -> list[str]:
    """Record each read on the history row it used; return the governments to re-survey.

    A source that moved or is blocked is not read again here: the government's own site
    is surveyed instead (a 403 or 429 is never retried).
    """
    from scrapers.discovery.meeting_source_history import MeetingSourceHistory

    hist = MeetingSourceHistory(store._conn) if (store is not None and apply) else None  # noqa: SLF001
    resurvey: list[str] = []
    for row, status, detail in outcomes:
        logger.info("{} {}: {} ({})", row["platform"], row["url"], status, detail)
        if hist is not None:
            hist.record_read(row, status)
        if status in ("moved", "blocked") and row["jurisdiction_id"] not in resurvey:
            resurvey.append(row["jurisdiction_id"])
    for jid in resurvey:
        logger.warning(
            "{} has a source that moved or is blocked; re-survey: python -m scrapers.discovery."
            "survey_meeting_sources --jurisdiction-id {} --apply", jid, jid,
        )
    return resurvey


async def run(args: argparse.Namespace, store: Any) -> dict[str, Any]:
    targets: list[PortalTarget] = []
    history_rows: dict[tuple[str, str], dict[str, Any]] = {}
    unread_rows: list[dict[str, Any]] = []
    manual = bool(args.legistar_client or args.granicus_host or getattr(args, "civicclerk_tenant", None)
                  or getattr(args, "primegov_tenant", None) or getattr(args, "powerdms_site", None)
                  or getattr(args, "boardbook_org", None) or getattr(args, "eboard_site", None))
    board_run = getattr(args, "missing_board", False)
    due_run = getattr(args, "due", False)
    if due_run and (board_run or manual or args.data_center or args.jurisdiction_id or args.pattern_target):
        raise SystemExit("--due takes its own list (with --platform, --state-code, --limit or --sample if wanted), "
                         "not another list of portals")
    if not due_run and (getattr(args, "max_minutes", 0) or getattr(args, "sample", 0)
                        or getattr(args, "summary_file", None)):
        raise SystemExit("--max-minutes, --sample and --summary-file only work with --due")
    if args.since is None:
        args.since = date.today() - timedelta(days=due.SINCE_DAYS) if due_run else DEFAULT_SINCE
    if board_run and ([p.lower() for p in args.platform or []] != [BOARD_PLATFORM] or manual or args.data_center
                      or args.jurisdiction_id or args.pattern_target):
        raise SystemExit(f"--missing-board takes --platform {BOARD_PLATFORM} (with --state-code and --limit if wanted), "
                         "not another list of portals")
    if getattr(args, "limit", 0) and not (board_run or due_run):
        raise SystemExit("--limit only works with --missing-board or --due")
    if args.jurisdiction_id and not manual and not args.data_center:
        if store is None:
            raise SystemExit("--jurisdiction-id alone needs the warehouse (it reads the meeting source history)")
        rows, state = _history_sources(store, args.jurisdiction_id)
        if not rows:
            logger.warning("{} has no current meeting sources in the history; run the survey or the seed", args.jurisdiction_id)
        targets, history_rows, unread_rows = history_targets(rows, state)
    cur = store._conn.cursor() if store is not None else None  # noqa: SLF001
    listed, before = 0, (0, 0)
    if board_run:
        if cur is None:
            raise SystemExit("--missing-board needs the warehouse (it reads the portals we hold meetings from)")
        targets = missing_board_targets(cur, BOARD_PLATFORM, state_code=args.state_code)
        listed = len(targets)
        if args.limit:
            targets = targets[: args.limit]
        before = store.board_counts(BOARD_PLATFORM, [t.portal for t in targets])
        logger.info("{:,} portals hold meetings with no board and are not read yet; reading {:,}", listed, len(targets))
    due_listed: list[PortalTarget] = []
    waiting: list[PortalTarget] = []
    platforms_waiting: set[str] = set()
    refused_file = (args.report_dir or report_dir()) / refused.FILE_NAME
    refused_lately: dict[str, str] = {}
    if due_run:
        if cur is None:
            raise SystemExit("--due needs the warehouse (it reads when each portal was last read)")
        listed_due = due_targets(cur, platforms=args.platform, state_code=args.state_code)
        refused_lately = refused.recent(refused_file)
        hosts = {refused.bare(h) for h in refused_lately}
        for t in listed_due:
            (waiting if left_alone(t, hosts) else due_listed).append(t)
        platforms_waiting = {t.platform for t in waiting if t.platform in SHARED_HOST_PLATFORMS
                             and refused.bare(target_host(t)) in hosts} | set(one_host_refused(cur))
        if waiting:
            logger.warning("{:,} portals left out: their hosts refused us in the last {} days", len(waiting),
                           refused.WAIT_DAYS)
        if platforms_waiting:
            logger.warning("Not asked at all, their one host refused us lately: {}", ", ".join(sorted(platforms_waiting)))
        targets = due.spread(due_listed, args.sample)
        if args.limit:
            targets = targets[: args.limit]
        by_group = Counter(t.due_group for t in due_listed)
        logger.info("{:,} portals are due ({}); reading {:,}", len(due_listed),
                    ", ".join(f"{n:,} {group}" for group, n in by_group.items()) or "none", len(targets))
    if args.data_center:
        if cur is None:
            raise SystemExit("--known-sources needs the warehouse (it reads bronze_jurisdiction_meeting_source)")
        survey = load_survey_rows(cur)
        if args.state_code:  # one state's portals only (#1425); manual targets below keep their own state
            survey = [r for r in survey if (r.get("state_code") or "").upper() == args.state_code.upper()]
        if args.platform:
            wanted = {p.lower() for p in args.platform}
            survey = [r for r in survey if (r.get("platform") or "").lower() in wanted]
        targets += survey_targets(survey)
        seen_keys = {_portal_dedup_key(t) for t in targets}
        for reg in registered_targets(state_code=args.state_code, platforms=args.platform):
            key = _portal_dedup_key(reg)
            if key not in seen_keys:
                targets.append(reg)
                seen_keys.add(key)
        # A portal we hold meetings from stays on the list, however it was found (#5160).
        for landed in landed_targets(cur, state_code=args.state_code, platforms=args.platform):
            key = _portal_dedup_key(landed)
            if key not in seen_keys:
                targets.append(landed)
                seen_keys.add(key)
    for client in args.legistar_client or []:
        targets.append(PortalTarget("legistar", client, args.jurisdiction_id, args.state_code, found_via="manual"))
    for host in args.granicus_host or []:
        targets.append(PortalTarget("granicus", granicus.portal_host(host), args.jurisdiction_id, args.state_code,
                                    found_via="manual"))
    for tenant in getattr(args, "civicclerk_tenant", None) or []:
        slug = resolve_civicclerk_tenant(tenant)
        portal_host = f"{slug}.portal.civicclerk.com"
        targets.append(
            PortalTarget(
                "civicclerk",
                portal_host,
                args.jurisdiction_id,
                args.state_code,
                found_via="manual",
                url=f"https://{portal_host}/",
            )
        )

    for value in getattr(args, "primegov_tenant", None) or []:
        host = f"{resolve_primegov_tenant(value)}.{primegov.DOMAIN}"
        targets.append(PortalTarget(primegov.PLATFORM, host, args.jurisdiction_id, args.state_code, found_via="manual",
                                    url=primegov.portal_url(host)))

    for site in getattr(args, "powerdms_site", None) or []:
        key = powerdms.site_key(site)
        if key is None:
            raise SystemExit(f"invalid --powerdms-site: {site!r}")
        targets.append(PortalTarget(powerdms.PLATFORM, powerdms.portal_name(key), args.jurisdiction_id, args.state_code,
                                    found_via="manual", url=f"https://{powerdms.HOST}/{key}/tree"))

    for org in getattr(args, "boardbook_org", None) or []:
        oid = boardbook.org_id(org)
        if oid is None:
            raise SystemExit(f"invalid --boardbook-org: {org!r}")
        targets.append(PortalTarget(boardbook.PLATFORM, boardbook.portal_name(oid), args.jurisdiction_id, args.state_code,
                                    found_via="manual", url=boardbook.listing_url(oid)))

    for site in getattr(args, "eboard_site", None) or []:
        sid = eboard.site_id(site)
        if sid is None:
            raise SystemExit(f"invalid --eboard-site: {site!r}")
        targets.append(PortalTarget(eboard.PLATFORM, eboard.portal_name(sid), args.jurisdiction_id, args.state_code,
                                    found_via="manual", url=eboard.listing_url(sid)))

    results: list[PortalResult] = []
    outcomes: list[tuple[dict[str, Any], str, Optional[str]]] = []
    probed = 0
    concurrency = getattr(args, "concurrency", None)
    if concurrency is None:
        concurrency = BOARD_CONCURRENCY if board_run else DEFAULT_CONCURRENCY
    async with remembering_client(args.min_interval, refused_file, refused_lately) as http:
        started = time.monotonic()
        if due_run:
            import psycopg2

            night = await due.read_due(
                targets,
                read_one=lambda t: read_target(http, t, args, store),
                write_one=(lambda res, t: write_due(store, res, t)) if args.apply else None,
                host_of=target_host,
                stopped_hosts=http.stopped_hosts,
                concurrency=concurrency,
                refusals_in_a_row=STOP_AFTER_REFUSALS,
                refusals_in_all=STOP_AFTER_REFUSALS_IN_ALL,
                max_minutes=args.max_minutes,
                rejected=(psycopg2.DataError, psycopg2.IntegrityError),
            )
            results, read = list(night.results), []
        else:
            read = await read_targets(http, targets, args, store, concurrency=concurrency)
        seconds = time.monotonic() - started
        for t, res in zip(targets, read):
            results.append(res)
            row = history_rows.get((t.platform, t.portal))
            if row is not None:
                outcomes.append((row, classify_portal_result(res.status, res.detail), res.detail))
        for row in unread_rows:  # no reader for this platform: one probe dates the outcome
            status, detail = await probe_source(http, row["url"])
            outcomes.append((row, status, detail))
        if args.pattern_target and cur is not None:
            have = {t.jurisdiction_id for t in targets if t.platform == "legistar"}
            granicus_hosts = {t.jurisdiction_id: t.portal for t in targets if t.platform == "granicus"}
            candidates = load_candidates(cur, have, limit=args.max_probes)
            found, probed = await probe_legistar(
                http, candidates, target=args.pattern_target, max_probes=args.max_probes,
                skip_clients=[t.portal for t in targets if t.platform == "legistar"], granicus_hosts=granicus_hosts,
            )
            for t in found:
                res = await read_target(http, t, args, store)
                results.append(res)
                if store is not None and args.apply:
                    store.write_portal(res)
        requests = http.requests
        stopped = {h: why for h, why in http.stopped_hosts.items() if h not in refused_lately}

    summary = summarize(results)
    if board_run:
        after = store.board_counts(BOARD_PLATFORM, [t.portal for t in targets])
        answered = [r.portal for r in results if r.status in ("ok", "empty")]
        held, named = store.board_counts(BOARD_PLATFORM, answered)
        summary["board"] = board_summary(results, listed=listed, before=before, after=after, held=held, named=named,
                                         seconds=seconds)
    if due_run:
        summary["due"] = due.due_summary(night, listed=due_listed, applied=bool(args.apply), seconds=seconds,
                                         waiting=waiting, platforms_waiting=platforms_waiting)
        if args.summary_file:
            args.summary_file.parent.mkdir(parents=True, exist_ok=True)
            args.summary_file.write_text(json.dumps(summary["due"], indent=2))
    resurvey = record_outcomes(store, outcomes, apply=bool(args.apply))
    summary["resurvey"] = resurvey
    summary["source_outcomes"] = [{"platform": r["platform"], "url": r["url"], "status": st} for r, st, _ in outcomes]
    summary.update({"governments_probed_by_pattern": probed, "http_requests": requests, "since": args.since.isoformat(),
                    "applied": bool(args.apply), "concurrency": concurrency, "hosts_stopped": stopped})
    out = args.report_dir or report_dir()
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (out / f"platform_meetings_{stamp}.json").write_text(json.dumps(summary, indent=2, default=str))
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    # #3180: the survey table holds every known meeting portal (not only data center governments), so the flag that
    # reads it is named for that. --data-center is the old name, kept so existing commands still work.
    p.add_argument("--known-sources", "--data-center", dest="data_center", action="store_true",
                   help="read every known meeting portal: the survey's, the registered ones and those we hold meetings from")
    p.add_argument("--platform", action="append", help="with --known-sources, only this platform (repeatable)")
    p.add_argument("--missing-board", action="store_true",
                   help=f"with --platform {BOARD_PLATFORM}: read again the known portals whose meetings have no board")
    p.add_argument("--due", action="store_true",
                   help="read the portals due tonight, by when each was last read and its meetings (#5725)")
    p.add_argument("--max-minutes", type=float, default=0,
                   help="with --due, start no new portal after this many minutes (0 = no limit)")
    p.add_argument("--limit", type=int, default=0,
                   help="with --missing-board or --due, the most portals to read (0 = all)")
    p.add_argument("--sample", type=int, default=0,
                   help="with --due, read this many portals taken evenly from the whole list, to time a night")
    p.add_argument("--summary-file", type=Path, help="with --due, also write what the run did to this JSON file")
    p.add_argument("--pattern-target", type=int, default=0, help="find this many more Legistar portals by URL pattern")
    p.add_argument("--max-probes", type=int, default=250, help="most governments to probe by URL pattern")
    p.add_argument("--legistar-client", action="append", help="read this Legistar client (repeatable)")
    p.add_argument("--granicus-host", action="append", help="read this Granicus host (repeatable)")
    p.add_argument("--civicclerk-tenant", action="append", help="read this CivicClerk tenant or portal host (repeatable)")
    p.add_argument("--primegov-tenant", action="append", help="read this PrimeGov tenant or portal URL (repeatable)")
    p.add_argument("--powerdms-site", action="append", help="read this PowerDMS public library, by key or URL (repeatable)")
    p.add_argument("--boardbook-org", action="append", help="read this BoardBook organization, by id or URL (repeatable)")
    p.add_argument("--eboard-site", action="append", help="read this eBoard/Simbli site, by S id or URL (repeatable)")
    p.add_argument("--granicus-view-id", type=int, action="append")
    p.add_argument("--jurisdiction-id", help="jurisdiction for --legistar-client / --granicus-host / --civicclerk-tenant / --primegov-tenant; "
                   "alone, read that government's current sources from the dated history (#1824)")
    p.add_argument("--state-code", help="state of --legistar-client/--granicus-host/--civicclerk-tenant/--primegov-tenant; with --known-sources, limits the portals to this state")
    p.add_argument("--since", type=date.fromisoformat,
                   help=f"leave out older meetings (default {DEFAULT_SINCE}; {due.SINCE_DAYS} days ago with --due)")
    p.add_argument("--max-events", type=int, default=400, help="most recent meetings per Legistar client")
    p.add_argument("--min-interval", type=float, default=0.75, help="seconds between requests to one host")
    p.add_argument("--concurrency", type=int,
                   help=f"most hosts read at once (default {DEFAULT_CONCURRENCY}, {BOARD_CONCURRENCY} with --missing-board; "
                        "one request at a time per host; 1 = one portal at a time)")
    p.add_argument("--full", action="store_true", help="re-read meetings already landed and unchanged")
    p.add_argument("--apply", action="store_true", help="write to the local warehouse bronze tables")
    p.add_argument("--report-dir", type=Path)
    p.add_argument("--export-whisper-queue", type=Path, help="write the queued_whisper videos as TSV and exit")
    p.add_argument("--dsn", help="warehouse DSN (default: local warehouse, never Neon)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    from scrapers.platforms.store import PlatformStore

    store = PlatformStore(args.dsn)
    try:
        if args.export_whisper_queue:
            export_whisper_queue(store, args.export_whisper_queue)
            return 0
        if args.apply:
            store.ensure_tables()
        summary = asyncio.run(run(args, store))
    finally:
        store.close()
    detail = summary.pop("portal_detail")
    for row in detail:
        logger.info("{platform:9} {portal:28} {status:18} meetings={meetings:<4} newest={newest_held} via={found_via}", **row)
    logger.success("Summary: {}", json.dumps(summary, default=str))
    if "board" in summary:
        logger.success("{}", board_line(summary["board"], applied=summary["applied"]))
    if "due" in summary:
        logger.success("{}", due.due_line(summary["due"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
