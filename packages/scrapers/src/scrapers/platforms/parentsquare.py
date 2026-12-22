"""Catalog school board agenda and minutes PDFs on ParentSquare Smart Sites (#4574).

Owner decision (2026-12-18, #4681 / PR #4682, ``AGENTS.md``):
- Narrow exception ONLY for public, no-sign-in school board agenda and minutes
  files hosted on ``files.smartsites.parentsquare.com``, discovered from a link
  on the district's own public page (``bronze.bronze_jurisdiction_page_link``,
  ``kind = 'meeting_documents'``).
- NEVER fetches or catalogs ``www.parentsquare.com``, ``parentsquare.com``,
  messages, posts, feeds, groups, directories, photos, or anything naming a
  student. A district or ParentSquare request to stop ends the read immediately.
- Note on ``robots.txt``: ``files.smartsites.parentsquare.com/robots.txt``
  allows only ``Googlebot-Image``; the owner decided these public board meeting
  files are the district's public record (#4574, #4681). This module reads
  already-discovered links from ``bronze.bronze_jurisdiction_page_link`` (zero
  crawling of ParentSquare pages) and writes ``platform = 'parentsquare'`` rows
  to ``bronze.bronze_platform_meeting`` for :mod:`scrapers.platforms.doctext`.

Usage::

    python -m scrapers.platforms.parentsquare [--limit N] [--since 2025-01-01]           # dry run (default)
    python -m scrapers.platforms.parentsquare [--limit N] [--since 2025-01-01] --apply   # write to bronze
"""

from __future__ import annotations

import argparse
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date
from typing import Any, Optional
from urllib.parse import unquote, urlsplit

from loguru import logger

from scrapers.platforms.dates import all_dates
from scrapers.platforms.model import PlatformMeeting, PortalResult

PLATFORM = "parentsquare"
FOUND_VIA = "survey"
ALLOWED_HOST = "files.smartsites.parentsquare.com"
LINK_TABLE = "bronze.bronze_jurisdiction_page_link"

_PATH_RE = re.compile(r"^/(?P<site_id>\d+)/(?P<filename>[^/]+\.pdf)$", re.IGNORECASE)
_AGENDA_RE = re.compile(r"\bagendas?\b", re.IGNORECASE)
_MINUTES_RE = re.compile(r"\bminutes\b", re.IGNORECASE)
_BLOCKED_NAME_RE = re.compile(
    r"\b(?:students?|directory|directories|roster|handbook|photos?|yearbook|menus?|newsletters?|feeds?|"
    r"messages?|immunization|enrollment|attendance|discipline|iep|ferpa)\b",
    re.IGNORECASE,
)
_COMPACT_MMDDYY_RE = re.compile(r"(?<!\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(\d{2})(?!\d)")
_COMPACT_MMDDYYYY_RE = re.compile(r"(?<!\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(20\d{2})(?!\d)")
_SHORT_DATE_RE = re.compile(r"(?<!\d)(\d{1,2})[-_./](\d{1,2})[-_./](\d{2})(?!\d)")


def parse_file_url(url: str | None) -> tuple[str, str] | None:
    """Return ``(site_id, filename)`` only for HTTPS PDF URLs on ``files.smartsites.parentsquare.com``."""
    if not url:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme.lower() != "https":
        return None
    if (parts.hostname or "").lower() != ALLOWED_HOST:
        return None
    if parts.query or parts.fragment:
        return None
    m = _PATH_RE.match(parts.path)
    if not m:
        return None
    return m.group("site_id"), unquote(m.group("filename"))


def classify_filename(filename: str) -> str | None:
    """Return ``'agenda'`` or ``'minutes'``, or ``None`` for blocked, non-meeting, or ambiguous filenames."""
    stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    words = re.sub(r"[_.\-]+", " ", stem)
    if _BLOCKED_NAME_RE.search(words):
        return None
    has_agenda = bool(_AGENDA_RE.search(words))
    has_minutes = bool(_MINUTES_RE.search(words))
    if has_agenda == has_minutes:
        return None
    return "agenda" if has_agenda else "minutes"


def extract_meeting_date(filename: str) -> Optional[date]:
    """Extract exactly one unambiguous meeting date from a ParentSquare PDF filename."""
    stem = re.sub(r"\.pdf$", "", filename, flags=re.IGNORECASE)
    normalized = re.sub(r"[_]+", " ", stem)
    found: set[date] = set(all_dates(normalized))

    if not found:
        for m in _SHORT_DATE_RE.finditer(stem):
            month, day, yy = int(m.group(1)), int(m.group(2)), 2000 + int(m.group(3))
            if 2010 <= yy <= 2035:
                try:
                    found.add(date(yy, month, day))
                except ValueError:
                    pass
    if not found:
        for m in _COMPACT_MMDDYYYY_RE.finditer(stem):
            month, day, yyyy = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 2010 <= yyyy <= 2035:
                try:
                    found.add(date(yyyy, month, day))
                except ValueError:
                    pass
    if not found:
        for m in _COMPACT_MMDDYY_RE.finditer(stem):
            month, day, yy = int(m.group(1)), int(m.group(2)), 2000 + int(m.group(3))
            if 2010 <= yy <= 2035:
                try:
                    found.add(date(yy, month, day))
                except ValueError:
                    pass

    return next(iter(found)) if len(found) == 1 else None


def portal_name(site_id: str) -> str:
    return f"{ALLOWED_HOST}/{site_id}"


def meetings_from_links(
    rows: Iterable[dict[str, Any]],
    *,
    since: date | None = None,
) -> tuple[list[PlatformMeeting], Counter[str]]:
    """Build grouped :class:`PlatformMeeting` rows from ``bronze_jurisdiction_page_link`` rows.

    Only rows with ``kind == 'meeting_documents'``, exact host
    ``files.smartsites.parentsquare.com``, a clear ``agenda``/``minutes`` PDF
    filename, and a single parseable meeting date are kept.
    """
    counts: Counter[str] = Counter()
    grouped: dict[tuple[str, str, date], PlatformMeeting] = {}

    for row in rows:
        counts["rows_seen"] += 1
        if (row.get("kind") or "").strip().lower() != "meeting_documents":
            counts["skipped_kind"] += 1
            continue
        url = (row.get("url") or "").strip()
        parsed = parse_file_url(url)
        if parsed is None:
            counts["skipped_url"] += 1
            continue
        site_id, filename = parsed
        doc_kind = classify_filename(filename)
        if doc_kind is None:
            counts["skipped_filename_kind"] += 1
            continue
        when = extract_meeting_date(filename)
        if when is None:
            counts["skipped_date"] += 1
            continue
        if since and when < since:
            counts["skipped_before_since"] += 1
            continue

        jid = str(row.get("jurisdiction_id") or "").strip()
        state_code = (row.get("state_code") or None)
        portal = portal_name(site_id)
        key = (jid, site_id, when)
        uid = f"{portal}:{when.isoformat()}"

        existing = grouped.get(key)
        if existing is None:
            existing = grouped[key] = PlatformMeeting(
                platform=PLATFORM,
                meeting_uid=uid,
                portal=portal,
                jurisdiction_id=jid or None,
                state_code=state_code,
                title=f"School Board meeting ({when.isoformat()})",
                meeting_date=when,
                detail_url=url,
                raw={"site_id": site_id, "files": []},
            )
        field_name = f"{doc_kind}_url"
        if not getattr(existing, field_name):
            setattr(existing, field_name, url)
        existing.raw["files"].append({"kind": doc_kind, "filename": filename, "url": url})
        counts["kept_files"] += 1

    meetings = sorted(grouped.values(), key=lambda m: (m.portal, m.meeting_date or date.min, m.meeting_uid))
    counts["meetings"] = len(meetings)
    return meetings, counts


def load_link_rows(cur: Any, *, limit_places: int | None = None) -> list[dict[str, Any]]:
    """Read public ``meeting_documents`` links on ``files.smartsites.parentsquare.com`` from bronze."""
    if limit_places is not None and limit_places > 0:
        cur.execute(
            f"""
            WITH places AS (
                SELECT DISTINCT jurisdiction_id
                FROM {LINK_TABLE}
                WHERE kind = 'meeting_documents'
                  AND url ILIKE 'https://files.smartsites.parentsquare.com/%%'
                ORDER BY jurisdiction_id
                LIMIT %s
            )
            SELECT l.jurisdiction_id, l.state_code, l.kind, l.url
            FROM {LINK_TABLE} l
            JOIN places p ON p.jurisdiction_id = l.jurisdiction_id
            WHERE l.kind = 'meeting_documents'
              AND l.url ILIKE 'https://files.smartsites.parentsquare.com/%%'
            ORDER BY l.jurisdiction_id, l.url
            """,
            (limit_places,),
        )
    else:
        cur.execute(
            f"""
            SELECT jurisdiction_id, state_code, kind, url
            FROM {LINK_TABLE}
            WHERE kind = 'meeting_documents'
              AND url ILIKE 'https://files.smartsites.parentsquare.com/%%'
            ORDER BY jurisdiction_id, url
            """
        )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def group_portal_results(meetings: Sequence[PlatformMeeting]) -> list[PortalResult]:
    """Group meetings by ``(portal, jurisdiction_id, state_code)`` for :class:`PlatformStore`."""
    by_portal: dict[tuple[str, Optional[str], Optional[str]], list[PlatformMeeting]] = {}
    for m in meetings:
        by_portal.setdefault((m.portal, m.jurisdiction_id, m.state_code), []).append(m)
    results: list[PortalResult] = []
    for (portal, jid, sc), items in sorted(by_portal.items()):
        results.append(
            PortalResult(
                platform=PLATFORM,
                portal=portal,
                portal_url=f"https://{portal}",
                jurisdiction_id=jid,
                state_code=sc,
                found_via=FOUND_VIA,
                status="ok",
                detail=f"{len(items)} meetings from bronze_jurisdiction_page_link",
                meetings=items,
            )
        )
    return results


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--limit", type=int, default=None, help="limit to the first N districts")
    p.add_argument("--since", type=date.fromisoformat, default=date(2025, 1, 1), help="earliest meeting date (default: 2025-01-01)")
    p.add_argument("--apply", action="store_true", help="write grouped meetings to bronze.bronze_platform_meeting")
    p.add_argument("--dsn", help="warehouse DSN (default: local warehouse, never Neon)")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    from scrapers.platforms.store import PlatformStore

    store = PlatformStore(args.dsn)
    try:
        cur = store._conn.cursor()  # noqa: SLF001
        rows = load_link_rows(cur, limit_places=args.limit)
        meetings, counts = meetings_from_links(rows, since=args.since)
        portals = group_portal_results(meetings)
        if args.apply:
            store.ensure_tables()
            for res in portals:
                store.write_portal(res)
        logger.info(
            "parentsquare: {} districts, {} meetings, {} files kept ({}) apply={}",
            len(portals),
            counts["meetings"],
            counts["kept_files"],
            dict(counts),
            bool(args.apply),
        )
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
