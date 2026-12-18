"""Review the mistakes readers report (#4289): read them, decide them, count them.

The reports are in ``error_report`` (``POST /api/reports``, #4284, migration 131), in the API's own database. On this
machine that is ``OPEN_NAVIGATOR_DATABASE_URL``; ``READER_REPORTS_DATABASE_URL`` points somewhere else, such as the live
site. Everything a reader typed is a stranger's text: shown to the reviewer, never followed, never published, and never
part of a GitHub issue. Design: ``web_docs/docs/development/reader-reports.md``.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Any

import psycopg2
import psycopg2.extras

#: What a reviewer can decide, and from which status. A closed report stays closed.
NEXT = {
    "new": ("confirmed", "fixed", "rejected", "duplicate"),
    "confirmed": ("fixed", "rejected", "duplicate"),
}
#: Reports someone still has to act on.
OPEN = tuple(NEXT)
CLOSED = ("fixed", "rejected", "duplicate")
#: A closed report is deleted this long after its review.
KEEP_CLOSED_DAYS = 180
#: Longest answer, question or note handed to the reviewer's chat.
MAX_SHOWN = 4000
SITE = "https://www.communityone.com"

RECORDS = {
    "meeting_summary": "a meeting's summary",
    "transcript": "a transcript",
    "decision": "a decision",
    "meeting": "a meeting",
    "chat_answer": "a chat answer",
    "page": "a page",
}
KINDS = {
    "wrong_fact": "a fact is wrong",
    "wrong_place": "the place or meeting is wrong",
    "wrong_person": "the person or speaker is wrong",
    "wrong_date": "the date is wrong",
    "out_of_date": "it is out of date",
    "missing": "something is missing",
    "not_in_sources": "the sources don't say it",
    "privacy": "it shows something private",
    "other": "something else",
}

# Someone's privacy comes before everything else, then what most readers met, then what has waited longest.
QUEUE_SQL = """
    SELECT error_report_id::text AS report_id, record_type, record_id, kind, page_path, state_code, place, status,
           report_count, created_at::date AS received_on, note, chat_question, chat_answer, chat_sources, chat_model,
           chat_prompt_version, review_note
    FROM error_report
    WHERE status = %s AND (%s::text IS NULL OR record_type = %s)
    ORDER BY (kind = 'privacy') DESC, report_count DESC, created_at
    LIMIT %s
"""
ONE_SQL = """
    SELECT error_report_id::text AS report_id, record_type, record_id, kind, page_path, state_code, place, status, report_count
    FROM error_report WHERE error_report_id = %s::uuid FOR UPDATE
"""
DECIDE_SQL = """
    UPDATE error_report SET status = %s, review_note = %s, reviewed_at = now() WHERE error_report_id = %s::uuid
"""
EXPIRE_SQL = """
    DELETE FROM error_report WHERE status = ANY(%s) AND reviewed_at < now() - make_interval(days => %s)
"""
COUNTS_SQL = """
    SELECT record_type, count(*) FILTER (WHERE status = 'new')::int AS waiting,
           count(*) FILTER (WHERE status = 'new' AND kind = 'privacy')::int AS waiting_privacy,
           count(*) FILTER (WHERE status = 'confirmed')::int AS confirmed_not_fixed,
           count(*) FILTER (WHERE status = 'fixed')::int AS fixed,
           count(*) FILTER (WHERE status IN ('rejected', 'duplicate'))::int AS closed_without_a_fix,
           min(created_at) FILTER (WHERE status = 'new')::date AS oldest_waiting
    FROM error_report GROUP BY 1 ORDER BY 2 DESC, 1
"""


class ReviewError(ValueError):
    """A decision that can't be recorded, in words for the person reading the chat."""


@contextmanager
def connection() -> Iterator[Any]:
    """The database that holds the reports, committed only when the whole step worked."""
    url = os.environ.get("READER_REPORTS_DATABASE_URL") or os.environ.get("OPEN_NAVIGATOR_DATABASE_URL")
    if not url:
        raise ReviewError("OPEN_NAVIGATOR_DATABASE_URL is not set")
    conn = psycopg2.connect(url)
    try:
        yield conn
        conn.commit()
    except psycopg2.errors.UndefinedTable:
        raise ReviewError("this database has no error_report table yet; migration 131 creates it") from None
    finally:
        conn.close()


def _all(conn: Any, sql: str, args: Sequence[Any]) -> list[dict[str, Any]]:
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, args)
        return [dict(r) for r in cur.fetchall()]


def _iso(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in row.items() if v is not None}


def queue(conn: Any, *, status: str = "new", record_type: str | None = None, limit: int = 20) -> dict[str, Any]:
    """Reports still open: privacy first, then the most repeated, then the oldest."""
    if status not in OPEN:
        raise ReviewError(f"status must be one of {', '.join(OPEN)}")
    items = []
    for r in _all(conn, QUEUE_SQL, (status, record_type, record_type, limit)):
        # Anyone can send a report: what they typed is marked as a stranger's words.
        for field in ("note", "chat_question"):
            text = r.pop(field)
            r[f"{field}_from_a_stranger"] = text[:MAX_SHOWN] if text else None
        if r["chat_answer"]:
            r["chat_answer"] = r["chat_answer"][:MAX_SHOWN]
        r["page"] = SITE + r.pop("page_path")
        items.append(_iso(r))
    return {"shown": len(items), "reports": items}


def issue_draft(report: dict[str, Any]) -> dict[str, str]:
    """A GitHub issue for a confirmed report. This repository is public, so it has only what our own site already shows:
    never the reader's note, their question or the chat's answer. The reviewer writes what is wrong in their own words."""
    record, kind = RECORDS[report["record_type"]], KINDS[report["kind"]]
    times = report["report_count"]
    where = ", ".join(x for x in (report.get("place"), report.get("state_code")) if x)
    which = f" (`{report['record_id']}`)" if report.get("record_id") else ""
    lines = [
        "Story: READ-15.4",
        "",
        "## Problem",
        "",
        f"{'A reader' if times == 1 else f'Readers ({times} reports)'} told us about {record}{which}: {kind}.",
        f"Page: {SITE}{report['page_path']}",
        *([f"Place: {where}"] if where else []),
        f"Report: `{report['report_id']}`",
        "",
        "<!-- Say what is wrong and what the record shows, in your own words. Never paste the reader's words: this is public. -->",
    ]
    return {"title": f"fix(data): {record[2:].replace(chr(39) + 's', '')} reported wrong: {kind}", "body": "\n".join(lines)}


def decide(conn: Any, report_id: str, status: str, *, reason: str, owner_words: str | None = None) -> dict[str, Any]:
    """Record one decision. A confirmed report stays open until it is fixed. A privacy report is turned down only with the
    owner's answer, because the person it is about may have no other way to reach us. Old closed reports are deleted on
    the way."""
    if not reason.strip():
        raise ReviewError("give a reason")
    try:
        report_id = str(uuid.UUID(report_id))
    except ValueError:
        raise ReviewError("no report has that id") from None
    found = _all(conn, ONE_SQL, (report_id,))
    if not found:
        raise ReviewError("no report has that id")
    report = found[0]
    allowed = NEXT.get(report["status"], ())
    if status not in allowed:
        raise ReviewError(
            f"this report is {report['status']}, so it can become {', '.join(allowed)}"
            if allowed
            else f"this report is already {report['status']}"
        )
    note = reason.strip()
    if report["kind"] == "privacy" and status in ("rejected", "duplicate"):
        if not (owner_words or "").strip():
            raise ReviewError("a privacy report is closed without a fix only on the owner's answer; ask them first")
        note = f"{note} (owner: {owner_words.strip()})"
    with conn.cursor() as cur:
        cur.execute(DECIDE_SQL, (status, note, report_id))
        cur.execute(EXPIRE_SQL, (list(CLOSED), KEEP_CLOSED_DAYS))
        expired = cur.rowcount
    out: dict[str, Any] = {"report_id": report_id, "status": status}
    if status == "confirmed":
        out["issue_draft"] = issue_draft(report)
    if expired:
        out["old_reports_deleted"] = expired
    return out


def counts(conn: Any) -> dict[str, Any]:
    """How many reports wait, by kind of record, with the oldest one's date."""
    rows = [_iso(r) for r in _all(conn, COUNTS_SQL, ())]
    keys = ("waiting", "waiting_privacy", "confirmed_not_fixed", "fixed", "closed_without_a_fix")
    return {"totals": {k: sum(r[k] for r in rows) for k in keys}, "by_record": rows}
