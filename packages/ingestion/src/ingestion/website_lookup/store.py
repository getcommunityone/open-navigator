"""Postgres store and paste parsing for the Google lookup (#2766). Creates tables only; never drops or deletes."""

from __future__ import annotations

import json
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
    fix_mojibake,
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
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS page_title text;
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS page_excerpt text;
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS review_verdict text;
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS review_reason text;
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS reviewed_by text;
ALTER TABLE bronze.bronze_website_lookup_answer ADD COLUMN IF NOT EXISTS reviewed_at timestamptz;
"""

VERDICTS = ("official", "not_official", "unsure")
OWNER_VERDICTS = ("official", "not_official")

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


_TABLES_READY: set[str] = set()


def ensure_tables(conn) -> None:
    """Create the tables once per process and database (#2806).

    The DDL's ALTER TABLE takes an exclusive table lock even when nothing changes, so running it on every API
    request queued each request behind any running repack.
    """
    key = conn.dsn if hasattr(conn, "dsn") else ""
    if key in _TABLES_READY:
        return
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()
    _TABLES_READY.add(key)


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
    # Any place in any batch is accepted: to-do batches are repacked as other sources fill places (#2794),
    # so a paste can carry ids from the batch as it was when the owner opened it.
    with conn.cursor() as cur:
        cur.execute("SELECT DISTINCT unnest(jurisdiction_ids) FROM bronze.bronze_website_lookup_batch")
        known = [r[0] for r in cur.fetchall()]
    answers = parse_submission(text, known)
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
    page_title: str | None = None,
    page_excerpt: str | None = None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_website_lookup_answer SET check_status = %s, check_detail = %s, "
            "http_status = %s, final_url = %s, page_title = %s, page_excerpt = %s, checked_at = now() "
            "WHERE answer_id = %s",
            (status, detail, http_status, final_url, page_title, page_excerpt, answer_id),
        )


def batch_answers(conn, batch_no: int):
    """Latest answer per jurisdiction in the batch, with names."""
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE
            + "SELECT l.jurisdiction_id, j.name, j.state_code, l.website_url, l.check_status, l.check_detail, "
            "l.http_status, l.answer_id, l.review_verdict, l.review_reason, l.reviewed_by, l.reviewed_at "
            "FROM latest l LEFT JOIN public.jurisdictions j USING (jurisdiction_id) "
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


# A place is covered when the warehouse already serves a website for it and it has no lookup answer yet
# (a place filled from the lookup itself keeps showing its answer). #2794.
COVERED_SQL = """
    SELECT j.jurisdiction_id FROM public.jurisdictions j
    WHERE j.jurisdiction_id = ANY(%s) AND j.website_url IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM bronze.bronze_website_lookup_answer a WHERE a.jurisdiction_id = j.jurisdiction_id)
"""


def covered_ids(conn, ids: list[str]) -> set[str]:
    """The batch's places that already have a website and no lookup answer."""
    with conn.cursor() as cur:
        cur.execute(COVERED_SQL, (list(ids),))
        return {r[0] for r in cur.fetchall()}


def remaining_places(places: list[Place], covered: set[str]) -> list[Place]:
    """Places still to look up, in batch order."""
    return [p for p in places if p.jurisdiction_id not in covered]


def mark_covered(conn) -> int:
    """To-do batches whose every place is now covered become status 'covered'. Returns how many changed."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE bronze.bronze_website_lookup_batch b SET status = 'covered'
            WHERE b.status = 'todo'
              AND NOT EXISTS (
                SELECT 1 FROM unnest(b.jurisdiction_ids) AS u(id)
                LEFT JOIN public.jurisdictions j ON j.jurisdiction_id = u.id
                WHERE j.website_url IS NULL
                   OR EXISTS (SELECT 1 FROM bronze.bronze_website_lookup_answer a WHERE a.jurisdiction_id = u.id)
              )
            """
        )
        n = cur.rowcount
    conn.commit()
    if n:
        logger.info("{} lookup batches now fully covered by other sources", n)
    return n


NEEDS_LOOKUP_SQL = """
    SELECT u.id FROM unnest(%s::text[]) AS u(id)
    JOIN public.jurisdictions j ON j.jurisdiction_id = u.id
    WHERE j.website_url IS NULL
      AND NOT EXISTS (SELECT 1 FROM bronze.bronze_website_lookup_answer a WHERE a.jurisdiction_id = u.id)
"""


def plan_repack(
    batches: list[tuple[int, list[str]]],
    needs: set[str],
    names: dict[str, Place],
    strays: list[str] | None = None,
) -> list[tuple[int, list[Place]]]:
    """New contents for to-do batches: the places still needing a lookup, in their old order, packed full.

    ``strays`` are places from submitted batches that the answer left out; they go last, so the batches ahead
    are not reshuffled (#2806). Batch numbers are reused in order; numbers left over get no places. Pure.
    """
    todo_ids = [i for _, ids in batches for i in ids]
    last = [i for i in (strays or []) if i not in set(todo_ids)]
    order = [i for i in todo_ids + last if i in needs and i in names]
    packed = make_batches([names[i] for i in order])
    nos = [n for n, _ in batches]
    out = []
    for k, n in enumerate(nos):
        out.append((n, packed[k] if k < len(packed) else []))
    extra = packed[len(nos):]
    last = max(nos) if nos else 0
    out += [(last + 1 + k, b) for k, b in enumerate(extra)]
    return out


def repack(conn) -> int:
    """Repack to-do batches (no paste yet) so each Google link is full again (#2794).

    Places that got a website from another source, or already have an answer, drop out. A batch left
    with nothing becomes status 'covered'. Deterministic, so running it twice changes nothing.
    Returns the number of batches changed.
    """
    with conn.cursor() as cur:
        # One repack at a time (#2806): the page polls the summary, and overlapping repacks block each other.
        cur.execute("SELECT pg_try_advisory_xact_lock(hashtext('website_lookup_repack'))")
        if not cur.fetchone()[0]:
            conn.rollback()
            return 0
        cur.execute(
            "SELECT batch_no, jurisdiction_ids FROM bronze.bronze_website_lookup_batch b "
            "WHERE status = 'todo' AND NOT EXISTS ("
            "  SELECT 1 FROM bronze.bronze_website_lookup_paste p WHERE p.batch_no = b.batch_no) "
            "ORDER BY batch_no"
        )
        batches = [(r[0], list(r[1])) for r in cur.fetchall()]
        # Places in submitted batches that the pasted answer left out get asked again.
        cur.execute(
            "SELECT u.id FROM bronze.bronze_website_lookup_batch b, unnest(b.jurisdiction_ids) "
            "WITH ORDINALITY AS u(id, pos) WHERE b.status = 'done' ORDER BY b.batch_no, u.pos"
        )
        strays = [r[0] for r in cur.fetchall()]
        all_ids = strays + [i for _, ids in batches for i in ids]
        if not all_ids:
            return 0
        cur.execute(NEEDS_LOOKUP_SQL, (all_ids,))
        needs = {r[0] for r in cur.fetchall()}
    names = {p.jurisdiction_id: p for p in batch_places(conn, sorted(needs))}
    old = dict(batches)
    changed = 0
    with conn.cursor() as cur:
        for n, places in plan_repack(batches, needs, names, strays):
            ids = [p.jurisdiction_id for p in places]
            if n in old and old[n] == ids:
                continue
            url = google_url(build_prompt(places)) if places else ""
            if n in old:
                cur.execute(
                    "UPDATE bronze.bronze_website_lookup_batch SET jurisdiction_ids = %s, google_url = %s, "
                    "status = %s WHERE batch_no = %s",
                    (ids, url, "todo" if ids else "covered", n),
                )
            else:
                cur.execute(
                    "INSERT INTO bronze.bronze_website_lookup_batch (batch_no, jurisdiction_ids, google_url) "
                    "VALUES (%s, %s, %s)",
                    (n, ids, url),
                )
            changed += 1
    conn.commit()
    if changed:
        logger.info("Repacked {} lookup batches", changed)
    return changed


def next_batch_no(conn) -> int | None:
    return next_todo(conn)


def status_counts_for_answers(answers) -> dict[str, int]:
    """Count ``check_status`` over answer objects that have that attribute."""
    out: dict[str, int] = {}
    for a in answers:
        out[a.check_status] = out.get(a.check_status, 0) + 1
    return out


# --- Review (#2778): Claude reviews in a session, the owner overrules on the admin page ---------------


def parse_review_lines(text: str) -> tuple[list[tuple[str, str, str]], list[str]]:
    """(jurisdiction_id, verdict, reason) rows from JSONL, plus a message per rejected line."""
    good: list[tuple[str, str, str]] = []
    bad: list[str] = []
    for n, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            bad.append(f"line {n}: not JSON")
            continue
        if not isinstance(obj, dict):
            bad.append(f"line {n}: not an object")
            continue
        jid = obj.get("jurisdiction_id")
        verdict = obj.get("verdict")
        if not isinstance(jid, str) or not jid.strip():
            bad.append(f"line {n}: missing jurisdiction_id")
        elif verdict not in VERDICTS:
            bad.append(f"line {n}: verdict must be one of {', '.join(VERDICTS)}")
        else:
            good.append((jid.strip(), verdict, str(obj.get("reason") or "").strip()))
    return good, bad


def can_overwrite_review(reviewed_by: str | None) -> bool:
    """The owner's verdict wins: nothing else may replace it."""
    return reviewed_by != "owner"


def review_queue(conn, limit: int | None = None) -> list[dict]:
    """Latest answers that passed the checks and have no review yet."""
    with conn.cursor() as cur:
        cur.execute(
            LATEST_CTE
            + "SELECT l.jurisdiction_id, j.name, j.state_code, j.jurisdiction_type, l.website_url, "
            "l.final_url, l.page_title, l.page_excerpt FROM latest l "
            "LEFT JOIN public.jurisdictions j USING (jurisdiction_id) "
            "WHERE l.check_status = 'verified' AND l.review_verdict IS NULL "
            "ORDER BY l.answer_id LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()
    return [
        {
            "jurisdiction_id": r[0],
            "name": fix_mojibake(r[1]) if r[1] else r[1],
            "state_code": r[2],
            "jurisdiction_type": r[3],
            "website_url": r[4],
            "final_url": r[5],
            "page_title": r[6],
            "page_excerpt": r[7],
        }
        for r in rows
    ]


def apply_reviews(conn, rows: list[tuple[str, str, str]]) -> dict[str, int]:
    """Record Claude's verdicts on each place's latest answer; an owner verdict is never overwritten."""
    counts = {"applied": 0, "skipped_owner": 0, "no_answer": 0}
    with conn.cursor() as cur:
        for jid, verdict, reason in rows:
            cur.execute(
                "SELECT answer_id, reviewed_by FROM bronze.bronze_website_lookup_answer "
                "WHERE jurisdiction_id = %s ORDER BY answer_id DESC LIMIT 1",
                (jid,),
            )
            r = cur.fetchone()
            if r is None:
                counts["no_answer"] += 1
            elif not can_overwrite_review(r[1]):
                counts["skipped_owner"] += 1
            else:
                cur.execute(
                    "UPDATE bronze.bronze_website_lookup_answer SET review_verdict = %s, review_reason = %s, "
                    "reviewed_by = 'claude', reviewed_at = now() WHERE answer_id = %s",
                    (verdict, reason, r[0]),
                )
                counts["applied"] += 1
    return counts


def owner_review(conn, answer_id: int, verdict: str) -> bool:
    """The owner's verdict on one answer; False when the answer doesn't exist."""
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE bronze.bronze_website_lookup_answer SET review_verdict = %s, review_reason = 'owner', "
            "reviewed_by = 'owner', reviewed_at = now() WHERE answer_id = %s",
            (verdict, answer_id),
        )
        return cur.rowcount > 0
