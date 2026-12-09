"""Postgres store and paste parsing for the Google lookup (#2766). Creates tables only; never drops or deletes."""

from __future__ import annotations

import os
import re
from contextlib import contextmanager
from dataclasses import dataclass

import psycopg2
from loguru import logger

from ingestion.website_lookup.batches import (
    SELECT_MISSING_SQL,
    Place,
    build_prompt,
    google_url,
    make_batches,
)

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_website_lookup_batch (
    batch_no int PRIMARY KEY,
    jurisdiction_ids text[] NOT NULL,
    google_url text NOT NULL,
    status text NOT NULL DEFAULT 'todo',
    created_at timestamptz NOT NULL DEFAULT now(),
    submitted_at timestamptz
);
CREATE TABLE IF NOT EXISTS bronze.bronze_website_lookup_paste (
    paste_id bigserial PRIMARY KEY,
    batch_no int NOT NULL REFERENCES bronze.bronze_website_lookup_batch (batch_no),
    raw_text text NOT NULL,
    pasted_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS bronze.bronze_website_lookup_answer (
    answer_id bigserial PRIMARY KEY,
    batch_no int NOT NULL REFERENCES bronze.bronze_website_lookup_batch (batch_no),
    jurisdiction_id text NOT NULL,
    website_raw text,
    website_url text,
    check_status text NOT NULL DEFAULT 'pending',
    check_detail text,
    http_status int,
    final_url text,
    pasted_at timestamptz NOT NULL DEFAULT now(),
    checked_at timestamptz
);
"""

LINE_RE = re.compile(r"^\s*([a-z0-9_]+)\s*,\s*(\S*)\s*$")
LATEST_CTE = """
WITH latest AS (
    SELECT DISTINCT ON (jurisdiction_id) * FROM bronze.bronze_website_lookup_answer
    ORDER BY jurisdiction_id, answer_id DESC
)
"""


def normalise_website(raw: str) -> str | None:
    w = (raw or "").strip().strip("`'\"<>")
    if not w:
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", w, re.IGNORECASE):
        w = "https://" + w
    return w.rstrip("/")


def parse_paste(text: str) -> list[tuple[str, str]]:
    """(id, raw website) for every ``id,website`` line, ignoring prose and code fences."""
    out = []
    for line in text.splitlines():
        m = LINE_RE.match(line)
        if m and not line.strip().startswith("```"):
            out.append((m.group(1), m.group(2)))
    return out


@dataclass
class ParsedAnswer:
    jurisdiction_id: str
    website_raw: str
    website_url: str | None
    check_status: str  # 'pending' or a final status decided without the network


def parse_submission(text: str, batch_ids: list[str]) -> list[ParsedAnswer]:
    """Parse a paste against a batch; the last line per id wins; unknown ids are rejected."""
    known = set(batch_ids)
    by_id: dict[str, ParsedAnswer] = {}
    for jid, raw in parse_paste(text):
        url = normalise_website(raw)
        if jid not in known:
            status = "rejected:unknown_id"
        elif url is None:
            status = "blank"
        else:
            status = "pending"
        by_id[jid] = ParsedAnswer(jid, raw, url, status)
    return list(by_id.values())


@contextmanager
def connect(dsn: str | None = None):
    conn = psycopg2.connect(dsn or os.environ["OPEN_NAVIGATOR_DATABASE_URL"])
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def ensure_tables(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(DDL)


def build_batches(conn) -> int:
    """Create batches for missing-website governments not already in a batch; returns batches added."""
    ensure_tables(conn)
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE(max(batch_no), 0) FROM bronze.bronze_website_lookup_batch"
        )
        last = cur.fetchone()[0]
        cur.execute(
            "SELECT DISTINCT unnest(jurisdiction_ids) FROM bronze.bronze_website_lookup_batch"
        )
        taken = {r[0] for r in cur.fetchall()}
        cur.execute(SELECT_MISSING_SQL)
        places = [
            Place(r[0], r[1], r[2], r[3]) for r in cur.fetchall() if r[0] not in taken
        ]
        batches = make_batches(places)
        for i, b in enumerate(batches, start=last + 1):
            cur.execute(
                "INSERT INTO bronze.bronze_website_lookup_batch (batch_no, jurisdiction_ids, google_url) "
                "VALUES (%s, %s, %s)",
                (i, [p.jurisdiction_id for p in b], google_url(build_prompt(b))),
            )
    logger.success("Added {} batches ({} places)", len(batches), len(places))
    return len(batches)


def get_batch(conn, batch_no: int):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT batch_no, jurisdiction_ids, google_url, status, submitted_at "
            "FROM bronze.bronze_website_lookup_batch WHERE batch_no = %s",
            (batch_no,),
        )
        return cur.fetchone()


def batch_counts(conn) -> dict[str, int]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT status, count(*) FROM bronze.bronze_website_lookup_batch GROUP BY 1"
        )
        c = dict(cur.fetchall())
    c["total"] = sum(c.values())
    return c


def next_todo(conn, after: int = 0) -> int | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT batch_no FROM bronze.bronze_website_lookup_batch WHERE status = 'todo' AND batch_no > %s "
            "ORDER BY batch_no LIMIT 1",
            (after,),
        )
        r = cur.fetchone()
        if r is None and after:
            return next_todo(conn, 0)
        return r[0] if r else None


def set_status(conn, batch_no: int, status: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_website_lookup_batch SET status = %s, "
            "submitted_at = CASE WHEN %s = 'done' THEN now() ELSE submitted_at END WHERE batch_no = %s",
            (status, status, batch_no),
        )


def submit(conn, batch_no: int, text: str) -> int:
    """Store the raw paste and one answer row per parsed line; mark the batch done. Returns answers stored."""
    batch = get_batch(conn, batch_no)
    if batch is None:
        raise ValueError(f"no batch {batch_no}")
    answers = parse_submission(text, list(batch[1]))
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO bronze.bronze_website_lookup_paste (batch_no, raw_text) VALUES (%s, %s)",
            (batch_no, text),
        )
        for a in answers:
            final = a.check_status != "pending"
            cur.execute(
                "INSERT INTO bronze.bronze_website_lookup_answer "
                "(batch_no, jurisdiction_id, website_raw, website_url, check_status, checked_at) "
                "VALUES (%s, %s, %s, %s, %s, CASE WHEN %s THEN now() END)",
                (
                    batch_no,
                    a.jurisdiction_id,
                    a.website_raw,
                    a.website_url,
                    a.check_status,
                    final,
                ),
            )
    set_status(conn, batch_no, "done")
    return len(answers)


def latest_urls(conn) -> dict[str, str]:
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE + "SELECT jurisdiction_id, website_url FROM latest "
            "WHERE website_url IS NOT NULL AND check_status <> 'rejected:unknown_id'"
        )
        return dict(cur.fetchall())


def pending_answers(conn, batch_no: int, statuses: tuple[str, ...] = ("pending",)):
    """Latest answers of a batch still needing a check: (answer_id, jurisdiction_id, website_url, name)."""
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE
            + "SELECT l.answer_id, l.jurisdiction_id, l.website_url, j.name FROM latest l "
            "LEFT JOIN public.jurisdictions j USING (jurisdiction_id) "
            "WHERE l.batch_no = %s AND l.check_status = ANY(%s) ORDER BY l.answer_id",
            (batch_no, list(statuses)),
        )
        return cur.fetchall()


def save_check(
    conn,
    answer_id: int,
    status: str,
    detail: str,
    http_status: int | None,
    final_url: str | None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_website_lookup_answer SET check_status = %s, check_detail = %s, "
            "http_status = %s, final_url = %s, checked_at = now() WHERE answer_id = %s",
            (status, detail, http_status, final_url, answer_id),
        )


def batch_answers(conn, batch_no: int):
    """Latest answer per jurisdiction in the batch, with names."""
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE
            + "SELECT l.jurisdiction_id, j.name, j.state_code, l.website_url, l.check_status, l.check_detail, "
            "l.http_status FROM latest l LEFT JOIN public.jurisdictions j USING (jurisdiction_id) "
            "WHERE l.batch_no = %s ORDER BY l.answer_id",
            (batch_no,),
        )
        return cur.fetchall()


def status_counts(conn, batch_no: int | None = None) -> dict[str, int]:
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE
            + "SELECT check_status, count(*) FROM latest WHERE (%s::int IS NULL OR batch_no = %s) "
            "GROUP BY 1 ORDER BY 1",
            (batch_no, batch_no),
        )
        return dict(cur.fetchall())


def status_counts_for(answers) -> dict[str, int]:
    """Count check_status over rows from :func:`batch_answers`."""
    out: dict[str, int] = {}
    for a in answers:
        out[a[4]] = out.get(a[4], 0) + 1
    return out


def batch_places(conn, ids: list[str]) -> list[Place]:
    """The batch's places in batch order (names from the warehouse)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT jurisdiction_id, name, jurisdiction_type, state_code FROM public.jurisdictions "
            "WHERE jurisdiction_id = ANY(%s)",
            (ids,),
        )
        by_id = {r[0]: Place(r[0], r[1], r[2], r[3]) for r in cur.fetchall()}
    return [by_id[i] for i in ids if i in by_id]


def next_batch_no(conn) -> int | None:
    return next_todo(conn)


def status_counts_for_answers(answers) -> dict[str, int]:
    """Count ``check_status`` over answer objects that have that attribute."""
    out: dict[str, int] = {}
    for a in answers:
        out[a.check_status] = out.get(a.check_status, 0) + 1
    return out
