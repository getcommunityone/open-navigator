"""Dated history of each government's meeting sources (#1824).

``bronze.bronze_jurisdiction_meeting_source`` is the survey's *current* answer and is
deleted and rewritten for a government on every run. This table keeps what the current
table forgets: one row per (government, platform, URL) with when it was first recorded,
when it last worked, when it was last checked, and when it stopped (``ended_at``).

Nothing is deleted. A portal that moved gets ``ended_at`` and ``end_reason``; its
replacement is a new row. Old documents already landed stay where they are.

Rules:

* A survey (:func:`plan_survey`) opens a row for each source the government's own site
  links (or a vendor page names the government and its state: the survey's existing gate,
  applied before a source reaches here). It never reopens a closed row: a government's
  site often still links the dead portal.
* A read records its outcome on the row it used (:func:`classify_fetch`,
  :func:`classify_portal_result`). A redirect to the vendor's home page or another host,
  or a 404/410, is ``moved``; a 403/429 or robots refusal is ``blocked``. Neither is retried.
* The next survey closes open rows marked ``moved``, and open rows marked ``blocked`` that
  the government's site no longer links.

Usage::

    python -m scrapers.discovery.meeting_source_history --seed            # dry run
    python -m scrapers.discovery.meeting_source_history --seed --apply
"""

from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable, Optional, Sequence
from urllib.parse import urlsplit

from loguru import logger

TABLE = "bronze.bronze_jurisdiction_meeting_source_history"
STATUSES = ("ok", "moved", "blocked", "empty", "error")
NONE_PLATFORM = "none"
UTC = timezone.utc

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    meeting_source_id  text GENERATED ALWAYS AS (md5(jurisdiction_id || '|' || platform || '|' || url)) STORED,
    jurisdiction_id    text        NOT NULL,
    platform           text        NOT NULL,
    url                text        NOT NULL,
    found_on           text,
    first_seen_at      timestamptz NOT NULL DEFAULT now(),
    last_ok_at         timestamptz,
    last_checked_at    timestamptz,
    last_status        text,
    ended_at           timestamptz,
    end_reason         text,
    CONSTRAINT bronze_jurisdiction_meeting_source_history_pkey PRIMARY KEY (meeting_source_id),
    CONSTRAINT bronze_jurisdiction_meeting_source_history_status_chk
        CHECK (last_status IS NULL OR last_status IN ('ok', 'moved', 'blocked', 'empty', 'error'))
);
"""

COLS = (
    "jurisdiction_id", "platform", "url", "found_on", "first_seen_at", "last_ok_at", "last_checked_at",
    "last_status", "ended_at", "end_reason",
)


def meeting_source_id(jurisdiction_id: str, platform: str, url: str) -> str:
    """Same key the table generates: md5 of jurisdiction_id, platform and url."""
    return hashlib.md5(f"{jurisdiction_id}|{platform}|{url}".encode()).hexdigest()  # noqa: S324 - an id, not security


# ---------------------------------------------------------------- classifying a read


def _host(url: str) -> str:
    host = (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _is_root(url: str) -> bool:
    parts = urlsplit(url)
    return parts.path in ("", "/") and not parts.query


def classify_fetch(requested_url: str, status_code: int, final_url: Optional[str] = None) -> str:
    """``ok``, ``moved``, ``blocked`` or ``error`` for one GET of a portal URL.

    A redirect to another host (the vendor's own website) or to the root of the same
    host, when we asked for a deeper page, means the government's portal is gone.
    """
    if status_code in (403, 429):
        return "blocked"
    if status_code in (404, 410):
        return "moved"
    if status_code >= 400:
        return "error"
    if final_url:
        if _host(final_url) != _host(requested_url):
            return "moved"
        if _is_root(final_url) and not _is_root(requested_url):
            return "moved"
    return "ok"


def classify_portal_result(status: str, detail: Optional[str] = None) -> str:
    """Map a ``PortalResult`` status (and detail) to a history status."""
    if status in ("blocked", "robots_disallowed"):
        return "blocked"
    if status in ("ok", "empty"):
        return status
    text = detail or ""
    if "HTTP 404" in text or "HTTP 410" in text or status == "not_configured":
        return "moved"
    return "error"


# ---------------------------------------------------------------- pure planning


@dataclass(frozen=True)
class FoundSource:
    platform: str
    url: str
    found_on: Optional[str] = None


@dataclass
class SurveyPlan:
    opened: list[dict[str, Any]] = field(default_factory=list)  # new rows
    touched: list[dict[str, Any]] = field(default_factory=list)  # open rows seen again
    closed: list[dict[str, Any]] = field(default_factory=list)  # rows closed now (ended_at set)
    still_linked_closed: list[str] = field(default_factory=list)  # meeting_source_ids left closed

    def rows(self) -> list[dict[str, Any]]:
        return [*self.opened, *self.touched, *self.closed]


def plan_survey(
    jurisdiction_id: str,
    existing: Iterable[dict[str, Any]],
    found: Iterable[FoundSource],
    now: datetime,
) -> SurveyPlan:
    """What one government's survey does to its history. Pure: no database.

    ``found`` holds only sources the survey accepted (own site links, or a vendor page that
    names the government and its state), so every new row has passed that gate.
    """
    plan = SurveyPlan()
    by_id = {meeting_source_id(jurisdiction_id, r["platform"], r["url"]): dict(r) for r in existing}
    seen: set[str] = set()
    for s in found:
        if s.platform == NONE_PLATFORM or not s.url:
            continue
        sid = meeting_source_id(jurisdiction_id, s.platform, s.url)
        if sid in seen:
            continue
        seen.add(sid)
        row = by_id.get(sid)
        if row is None:
            plan.opened.append({
                "jurisdiction_id": jurisdiction_id, "platform": s.platform, "url": s.url, "found_on": s.found_on,
                "first_seen_at": now, "last_ok_at": None, "last_checked_at": None, "last_status": None,
                "ended_at": None, "end_reason": None,
            })
        elif row.get("ended_at") is not None:
            plan.still_linked_closed.append(sid)  # never reopened automatically
        else:
            row["found_on"] = s.found_on or row.get("found_on")
            plan.touched.append(row)
    closed_ids: set[str] = set()
    for sid, row in by_id.items():
        if row.get("ended_at") is not None:
            continue
        status = row.get("last_status")
        if status == "moved" or (status == "blocked" and sid not in seen):
            row["ended_at"] = now
            row["end_reason"] = status
            plan.closed.append(row)
            closed_ids.add(sid)
    if closed_ids:  # a row closed now must not also be written as merely seen again
        plan.touched = [r for r in plan.touched if meeting_source_id(jurisdiction_id, r["platform"], r["url"]) not in closed_ids]
    return plan


def apply_read(row: dict[str, Any], status: str, now: datetime) -> dict[str, Any]:
    """Record a read's outcome on the row it used."""
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}")
    out = dict(row)
    out["last_checked_at"] = now
    out["last_status"] = status
    if status == "ok":
        out["last_ok_at"] = now
    return out


def needs_resurvey(rows: Iterable[dict[str, Any]]) -> bool:
    """An open source that moved or is blocked: look at the government's own site again."""
    return any(r.get("ended_at") is None and r.get("last_status") in ("moved", "blocked") for r in rows)


# ---------------------------------------------------------------- the seed

SEED_SOURCES: tuple[dict[str, Any], ...] = (
    # Tuscaloosa's SuiteOne portal redirects to the vendor's home page, which answers 403 (#442, #394).
    {
        "jurisdiction_id": "tuscaloosa_0177256", "platform": "suiteone", "url": "https://tuscaloosaal.suiteonemedia.com",
        "found_on": "registered", "first_seen_at": None, "last_ok_at": None, "last_checked_at": None,
        "last_status": "moved", "ended_at": datetime(2026, 11, 15, tzinfo=UTC), "end_reason": "moved",
    },
    # Its new CivicClerk portal, found by the owner on 2026-12-04 (#1824).
    {
        "jurisdiction_id": "tuscaloosa_0177256", "platform": "civicclerk",
        "url": "https://tuscaloosaal.portal.civicclerk.com/",
        "found_on": "owner", "first_seen_at": datetime(2026, 12, 4, tzinfo=UTC), "last_ok_at": None,
        "last_checked_at": None, "last_status": None, "ended_at": None, "end_reason": None,
    },
)

_INSERT = f"INSERT INTO {TABLE} ({', '.join(COLS)}) VALUES %s ON CONFLICT (meeting_source_id) DO UPDATE SET "
_UPSERT = _INSERT + (
    "found_on = EXCLUDED.found_on, last_ok_at = EXCLUDED.last_ok_at, last_checked_at = EXCLUDED.last_checked_at, "
    "last_status = EXCLUDED.last_status, ended_at = EXCLUDED.ended_at, end_reason = EXCLUDED.end_reason"
)
# A seed only fills what is still empty: it never overwrites what a read or survey recorded.
_SEED_UPSERT = _INSERT + ", ".join(
    f"{c} = COALESCE({TABLE}.{c}, EXCLUDED.{c})" for c in ("found_on", "last_status", "ended_at", "end_reason")
)


class MeetingSourceHistory:
    """Reads and writes the history table on an open psycopg2 connection."""

    def __init__(self, conn: Any) -> None:
        self._conn = conn

    def ensure_table(self) -> None:
        with self._conn.cursor() as cur:
            cur.execute(DDL)
        self._conn.commit()
        from core_lib.db import lock_safe

        lock_safe.ensure_index(
            self._conn, TABLE, "bronze_jurisdiction_meeting_source_history_jur_idx",
            "(jurisdiction_id) WHERE ended_at IS NULL",
        )

    def rows(self, jurisdiction_id: str, *, current_only: bool = False) -> list[dict[str, Any]]:
        sql = f"SELECT {', '.join(COLS)} FROM {TABLE} WHERE jurisdiction_id = %s"
        if current_only:
            sql += " AND ended_at IS NULL"
        with self._conn.cursor() as cur:
            cur.execute(sql + " ORDER BY platform, url", (jurisdiction_id,))
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]

    def _write(self, sql: str, rows: Sequence[dict[str, Any]]) -> int:
        import psycopg2.extras

        if not rows:
            return 0
        now = datetime.now(UTC)
        values = [tuple((r.get(c) or now) if c == "first_seen_at" else r.get(c) for c in COLS) for r in rows]
        with self._conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, values)
        return len(rows)

    def write_rows(self, rows: Sequence[dict[str, Any]]) -> int:
        return self._write(_UPSERT, rows)

    def seed(self, sources: Sequence[dict[str, Any]] = SEED_SOURCES) -> int:
        return self._write(_SEED_UPSERT, sources)

    def record_survey(self, jurisdiction_id: str, found: Sequence[FoundSource], now: Optional[datetime] = None) -> SurveyPlan:
        plan = plan_survey(jurisdiction_id, self.rows(jurisdiction_id), found, now or datetime.now(UTC))
        self.write_rows(plan.rows())
        logger.info(
            "{}: history opened {}, kept {}, closed {}, still linked but closed {}",
            jurisdiction_id, len(plan.opened), len(plan.touched), len(plan.closed), len(plan.still_linked_closed),
        )
        return plan

    def record_read(self, row: dict[str, Any], status: str, now: Optional[datetime] = None) -> dict[str, Any]:
        updated = apply_read(row, status, now or datetime.now(UTC))
        self.write_rows([updated])
        return updated


def main(argv: Optional[Sequence[str]] = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--seed", action="store_true", help="load the registered sources (Tuscaloosa's move)")
    p.add_argument("--apply", action="store_true", help=f"write {TABLE} (dry run by default)")
    args = p.parse_args(argv)
    if not args.seed:
        p.error("give --seed")
    if not args.apply:
        for s in SEED_SOURCES:
            logger.info("Dry run: would seed {} {} (ended_at={})", s["platform"], s["url"], s["ended_at"])
        return 0
    import psycopg2

    from scrapers.discovery.survey_meeting_sources import warehouse_dsn

    conn = psycopg2.connect(warehouse_dsn())
    conn.autocommit = True
    try:
        hist = MeetingSourceHistory(conn)
        hist.ensure_table()
        logger.success("Seeded {} meeting sources into {}", hist.seed(), TABLE)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
