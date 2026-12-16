"""Screen Open Publica transcripts with Jev (#2246): is it a real meeting, did it decide anything, and is it the
meeting Open Publica says it is?

Each transcript is read in full, the same way ``llm.typesafe.screen_transcripts`` reads our own: cut into chunks of
``--chunk-chars`` at sentence breaks, up to ``--max-chunks`` evenly spaced chunks (always the first and the last).
An average Open Publica transcript (about 78,000 characters) is one chunk.

The questions are the screen's own (``QUESTIONS``: meeting kind, decisions, topic flags), plus one per meeting:

- ``right_meeting`` (Noul): the transcript is a public meeting of the body and place Open Publica names. Jev
  prices the transcript, not the questions, so it costs nothing extra.

Topic for/against readings are not asked here: they wait for #1792 and #2119.

Results land in ``bronze.bronze_openpublica_screen_jev``, one row per (meeting, question version). Nothing is
deleted, and Open Publica's own rows are never changed.

Usage::

    python -m llm.openpublica.jev_screen --limit 50 --dry-run
    python -m llm.openpublica.jev_screen --limit 50
    python -m llm.openpublica.jev_screen --meeting-id 6af7d55d9ae107d1630cce08
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from llm.typesafe.client import DEFAULT_MODEL, JevClient, JevError, JevResponse, noul
from llm.typesafe.screen_transcripts import (
    ASKED,
    CHARS_PER_TOKEN,
    DEFAULT_CHUNK_CHARS,
    DEFAULT_MAX_CHUNKS,
    QUESTIONS,
    aggregate,
    chunk_segments,
    pick_chunks,
)
from llm.usage.budget import check_budget
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_openpublica_screen_jev"
MEETING_TABLE = "bronze.bronze_openpublica_meeting"
TRANSCRIPT_TABLE = "bronze.bronze_openpublica_transcript"
GOVERNMENT_TABLE = "bronze.bronze_openpublica_government"

# Named by the meeting's title, not Open Publica's category: the category is a broad bucket ("City Council &
# Boards") that files a zoning board or planning commission under the council, which made Jev answer "no" for the
# right meeting in the first test (4 of 50, 2026-12-07).
# The title goes in without its date (#2272): Open Publica's date is often the day the video was posted, a day after
# the meeting, and with the date in the question Jev answered "a different meeting" for right meetings (236 of 1,514
# under 0.5). Dates are checked in dbt instead (meeting_openpublica.meeting_date_confidence, #2271).
RIGHT_MEETING_TEMPLATE = (
    'The transcript is the public meeting "{title}" in {place}: that body\'s meeting, whatever its date, as opposed '
    "to a meeting of a different body or place, or a recording with no meeting in it"
)
TITLE_DATES = "removed"  # part of QUESTION_VERSION: the title is passed through title_without_date

# Changes whenever a question's wording changes, so a rewording can be rescreened.
QUESTION_VERSION = hashlib.sha256(
    json.dumps(
        {"screen": QUESTIONS, "right_meeting": RIGHT_MEETING_TEMPLATE, "title_dates": TITLE_DATES}, sort_keys=True
    ).encode()
).hexdigest()[:12]

_MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?"
    r"|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
)
_DATE = (
    rf"(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s+)?{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+\d{{4}})?"
    r"|\d{4}-\d{1,2}-\d{1,2}|\d{1,2}/\d{1,2}/\d{2,4}"
)
_TITLE_DATE_RE = re.compile(rf"(?:\s+(?:on|of|for)\s+|\s*,\s*)?\(?\s*\b(?:{_DATE})\b\s*\)?", re.IGNORECASE)
_DANGLING_RE = re.compile(r"^[\s\-–—:|,]+|[\s\-–—:|,]+$")
_DOUBLE_SEP_RE = re.compile(r"\s*([-–—:|])(?:\s*[-–—:|])+\s*")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    meeting_id                  text NOT NULL REFERENCES {MEETING_TABLE} (meeting_id),
    question_version            text NOT NULL,
    video_id                    text,
    model                       text NOT NULL,
    meeting_kind                text,
    meeting_kind_probabilities  jsonb,
    has_decisions_p             double precision,
    right_meeting_p             double precision,
    readings                    jsonb NOT NULL,
    chunk_count                 integer NOT NULL,
    chunks_screened             integer NOT NULL,
    transcript_chars            integer NOT NULL,
    input_tokens                integer,
    answers                     jsonb NOT NULL,
    screened_at                 timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, question_version)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (
    meeting_id, question_version, video_id, model, meeting_kind, meeting_kind_probabilities, has_decisions_p,
    right_meeting_p, readings, chunk_count, chunks_screened, transcript_chars, input_tokens, answers, screened_at
) VALUES (
    %(meeting_id)s, %(question_version)s, %(video_id)s, %(model)s, %(meeting_kind)s,
    %(meeting_kind_probabilities)s, %(has_decisions_p)s, %(right_meeting_p)s, %(readings)s, %(chunk_count)s,
    %(chunks_screened)s, %(transcript_chars)s, %(input_tokens)s, %(answers)s, %(screened_at)s
)
ON CONFLICT (meeting_id, question_version) DO UPDATE SET
    video_id = EXCLUDED.video_id, model = EXCLUDED.model, meeting_kind = EXCLUDED.meeting_kind,
    meeting_kind_probabilities = EXCLUDED.meeting_kind_probabilities, has_decisions_p = EXCLUDED.has_decisions_p,
    right_meeting_p = EXCLUDED.right_meeting_p, readings = EXCLUDED.readings, chunk_count = EXCLUDED.chunk_count,
    chunks_screened = EXCLUDED.chunks_screened, transcript_chars = EXCLUDED.transcript_chars,
    input_tokens = EXCLUDED.input_tokens, answers = EXCLUDED.answers, screened_at = EXCLUDED.screened_at
"""

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


def sentences(text: str | None) -> list[str]:
    """The transcript text split at sentence ends, so chunks break between sentences."""
    return [s for s in _SENTENCE_RE.split(text or "") if s.strip()]


def place_label(city: str | None, state: str | None, government_name: str | None) -> str:
    """'Tuscaloosa, AL' from the government's city and state, else its name."""
    city = (city or "").strip()
    state = (state or "").strip()
    if city and state:
        return f"{city}, {state}"
    return (government_name or city or "the named place").strip()


def title_without_date(title: str | None) -> str:
    """Open Publica's title with its date taken out ("Woodstock City Council Meeting - February 21, 2023" ->
    "Woodstock City Council Meeting"), so Jev judges the body and place, not a date that may be a day late."""
    text = _TITLE_DATE_RE.sub(" ", title or "")
    text = _DOUBLE_SEP_RE.sub(r" \1 ", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+([:,])", r"\1", text)
    return _DANGLING_RE.sub("", text).strip()


def right_meeting_question(title: str | None, body: str | None, place: str) -> dict[str, Any]:
    """The per-meeting Noul: is this transcript the meeting Open Publica's title names? The category stands in
    only when there is no title."""
    title = title_without_date(title) or f"{(body or '').strip() or 'a governing body'} meeting"
    return noul(RIGHT_MEETING_TEMPLATE.format(title=title, place=place))


def questions_for(title: str | None, body: str | None, place: str) -> dict[str, dict[str, Any]]:
    # ASKED, not QUESTIONS: no question on how the public leaned (#3043). QUESTIONS still sets the version.
    return {**ASKED, "right_meeting": right_meeting_question(title, body, place)}


@dataclass
class OpenPublicaScreen:
    """One Open Publica meeting's screen, ready to write."""

    meeting_id: str
    video_id: str | None
    model: str
    readings: dict[str, Any]
    right_meeting_p: float | None
    chunk_count: int
    chunks_screened: int
    transcript_chars: int
    input_tokens: int | None
    answers: list[dict[str, Any]]

    def row(self, *, screened_at: datetime | None = None) -> dict[str, Any]:
        return {
            "meeting_id": self.meeting_id,
            "question_version": QUESTION_VERSION,
            "video_id": self.video_id,
            "model": self.model,
            "meeting_kind": self.readings.get("meeting_kind"),
            "meeting_kind_probabilities": json.dumps(self.readings.get("meeting_kind_probabilities") or {}),
            "has_decisions_p": self.readings.get("has_decisions_p"),
            "right_meeting_p": self.right_meeting_p,
            "readings": json.dumps(self.readings, sort_keys=True),
            "chunk_count": self.chunk_count,
            "chunks_screened": self.chunks_screened,
            "transcript_chars": self.transcript_chars,
            "input_tokens": self.input_tokens,
            "answers": json.dumps(self.answers),
            "screened_at": screened_at or datetime.now(UTC),
        }


def right_meeting_p(responses: Sequence[JevResponse]) -> float | None:
    """The highest chunk's answer: a meeting usually names itself once, near the start."""
    values = [
        r.answers["right_meeting"].noul
        for r in responses
        if "right_meeting" in r.answers and r.answers["right_meeting"].noul is not None
    ]
    return max(values) if values else None


def screen_meeting(
    client: JevClient,
    *,
    meeting_id: str,
    video_id: str | None,
    text: str,
    title: str | None,
    body: str | None,
    place: str,
    chunk_chars: int = DEFAULT_CHUNK_CHARS,
    max_chunks: int = DEFAULT_MAX_CHUNKS,
) -> OpenPublicaScreen | None:
    """Ask Jev the questions about one transcript. ``None`` when it has no text."""
    chunks = chunk_segments(sentences(text), chunk_chars)
    if not chunks:
        return None
    picked = pick_chunks(chunks, max_chunks)
    questions = questions_for(title, body, place)
    responses: list[JevResponse] = []
    with llm_call_context(stage="openpublica_jev_screen", video_id=video_id or meeting_id):
        for index in picked:
            responses.append(client.system_one(state=chunks[index], questions=questions))
    tokens = [r.input_tokens for r in responses]
    return OpenPublicaScreen(
        meeting_id=meeting_id,
        video_id=video_id,
        model=responses[-1].model or client.model,
        readings=aggregate(responses),
        right_meeting_p=right_meeting_p(responses),
        chunk_count=len(chunks),
        chunks_screened=len(picked),
        transcript_chars=sum(len(c) for c in chunks),
        input_tokens=sum(tokens) if all(t is not None for t in tokens) else None,
        answers=[{"chunk": i, "answers": r.raw.get("answers", {})} for i, r in zip(picked, responses)],
    )


def estimate_tokens(text: str, *, chunk_chars: int, max_chunks: int) -> int:
    chunks = chunk_segments(sentences(text), chunk_chars)
    return sum(len(chunks[i]) for i in pick_chunks(chunks, max_chunks)) // CHARS_PER_TOKEN


STAGE = "openpublica_jev_screen"  # the usage rows' stage, so ``LLM_BUDGET_USD_OPENPUBLICA_JEV_SCREEN`` applies


def meeting_worst_usd(text: str, *, chunk_chars: int, max_chunks: int, rate: dict[str, Any] | None) -> float:
    """About what one meeting's screen costs: the input it sends at Jev's input rate (its answers are a few
    tokens). 0 without a sourced price: the daily and monthly limits still hold."""
    if not rate:
        return 0.0
    tokens = estimate_tokens(text, chunk_chars=chunk_chars, max_chunks=max_chunks)
    return round(tokens * rate["input_usd_per_1m"] / 1_000_000, 6)


def budget_stop(model: str, estimate_usd: float, *, check: Any = check_budget) -> str | None:
    """``None`` when a screen costing about ``estimate_usd`` fits the spending budget, else the reason it doesn't
    (``llm.usage.budget``, #3031). Jev logs each call as it goes, so the check before every meeting sees this run's
    spend. At the default ``LLM_DAILY_BUDGET_USD=0`` nothing is sent."""
    decision = check(model=model, stage=STAGE, estimate_usd=estimate_usd)
    return None if decision.allowed else decision.reason


def select_sql(*, meeting_ids: Sequence[str] | None, rescreen: bool) -> tuple[str, list[Any]]:
    """Downloaded transcripts not yet screened under this question version, in a fixed spread-out order."""
    where = ["t.status = 'ok'", "t.transcript_text IS NOT NULL"]
    params: list[Any] = []
    if meeting_ids:
        where.append("m.meeting_id = ANY(%s)")
        params.append(list(meeting_ids))
    if not rescreen:
        where.append(
            f"NOT EXISTS (SELECT 1 FROM {TABLE} s WHERE s.meeting_id = m.meeting_id AND s.question_version = %s)"
        )
        params.append(QUESTION_VERSION)
    sql = f"""
        SELECT m.meeting_id, m.video_id, m.title, m.category_name, g.city, g.state, g.name AS government_name,
               t.transcript_text
        FROM {MEETING_TABLE} m
        JOIN {TRANSCRIPT_TABLE} t ON t.meeting_id = m.meeting_id
        LEFT JOIN {GOVERNMENT_TABLE} g ON g.government_id = m.government_id
        WHERE {" AND ".join(where)}
        ORDER BY md5(m.meeting_id)
        LIMIT %s
    """
    return sql, params


def screen_rows(
    client: Any,
    rows: Sequence[dict[str, Any]],
    args: argparse.Namespace,
    *,
    write: Any,
    summary: dict[str, Any],
    model: str,
    rate: dict[str, Any] | None,
    check: Any = check_budget,
) -> dict[str, Any]:
    """Screen each row in turn, checking the spending budget before each one; a meeting that doesn't fit stops the
    run cleanly (``summary["stopped"]`` holds the reason)."""
    for i, row in enumerate(rows, 1):
        mid = row["meeting_id"]
        worst = meeting_worst_usd(
            row["transcript_text"], chunk_chars=args.chunk_chars, max_chunks=args.max_chunks, rate=rate
        )
        stop = budget_stop(model, worst, check=check)
        if stop:
            logger.warning("STOP: budget: {} ({}); {:,} transcript(s) not screened", stop, model, len(rows) - i + 1)
            summary["stopped"] = stop
            break
        try:
            result = screen_meeting(
                client,
                meeting_id=mid,
                video_id=row["video_id"],
                text=row["transcript_text"],
                title=row["title"],
                body=row["category_name"],
                place=place_label(row["city"], row["state"], row["government_name"]),
                chunk_chars=args.chunk_chars,
                max_chunks=args.max_chunks,
            )
        except JevError as exc:
            summary["failed"] += 1
            logger.warning("[{}/{}] {}: {}", i, len(rows), mid, exc)
            if exc.status_code in (401, 402, 403):
                raise
            continue
        if result is None:
            summary["empty"] += 1
            continue
        write(result)
        summary["screened"] += 1
        summary["input_tokens"] += result.input_tokens or 0
        logger.info(
            "[{}/{}] {} {} right_meeting={:.2f} decisions={:.2f} ({} of {} chunks)",
            i,
            len(rows),
            mid,
            result.readings.get("meeting_kind"),
            result.right_meeting_p or 0.0,
            result.readings.get("has_decisions_p") or 0.0,
            result.chunks_screened,
            result.chunk_count,
        )
    return summary


def run(args: argparse.Namespace) -> dict[str, Any]:
    import psycopg2
    from psycopg2.extras import RealDictCursor

    from llm.gemini.analyze_backlog import _resolve_database_url
    from llm.usage.prices import load_prices, model_price

    database_url = _resolve_database_url(args.database_url)
    conn = psycopg2.connect(database_url)
    try:
        with conn.cursor() as cur:
            if args.dry_run:
                # A dry run writes nothing; before the table exists, nothing has been screened yet.
                cur.execute("SELECT to_regclass(%s) IS NOT NULL", [TABLE])
                table_exists = cur.fetchone()[0]
            else:
                cur.execute(CREATE_SQL)
                conn.commit()
                table_exists = True
        sql, params = select_sql(meeting_ids=args.meeting_id, rescreen=args.rescreen or not table_exists)
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, [*params, args.limit])
            rows = cur.fetchall()
    finally:
        conn.close()
    logger.info("{:,} Open Publica transcript(s) to screen (questions {})", len(rows), QUESTION_VERSION)

    summary: dict[str, Any] = {"selected": len(rows), "screened": 0, "empty": 0, "failed": 0, "input_tokens": 0}
    if not args.dry_run:
        summary["cost_usd"] = 0.0
    rate = model_price("jev-", "interactive", load_prices())
    if args.dry_run:
        est = sum(
            estimate_tokens(r["transcript_text"], chunk_chars=args.chunk_chars, max_chunks=args.max_chunks)
            for r in rows
        )
        cost = f"${est * rate['input_usd_per_1m'] / 1_000_000:,.4f}" if rate else "no price on file"
        logger.success("Dry run: ~{:,} input tokens, about {} at Jev's listed price. Nothing sent.", est, cost)
        summary["estimated_input_tokens"] = est
        return summary

    model = (args.model or os.environ.get("TYPESAFE_MODEL") or DEFAULT_MODEL).strip()
    if not rows:
        return summary
    first = rows[0]
    stop = budget_stop(
        model,
        meeting_worst_usd(first["transcript_text"], chunk_chars=args.chunk_chars, max_chunks=args.max_chunks, rate=rate),
    )
    if stop:
        # Checked here as well as in screen_rows so that no client is made: a machine at the default budget of 0
        # needs no Jev key.
        logger.warning("STOP: budget: {} ({}); {:,} transcript(s) not screened", stop, model, len(rows))
        summary["stopped"] = stop
        return summary

    with JevClient(model=args.model or None) as client:
        conn = psycopg2.connect(database_url)
        try:

            def write(result: OpenPublicaScreen) -> None:
                with conn.cursor() as cur:
                    cur.execute(UPSERT_SQL, result.row())
                conn.commit()

            screen_rows(client, rows, args, write=write, summary=summary, model=model, rate=rate)
        finally:
            conn.close()
    if rate:
        summary["cost_usd"] = round(summary["input_tokens"] * rate["input_usd_per_1m"] / 1_000_000, 4)
    logger.success(
        "Screened {screened:,}, empty {empty:,}, failed {failed:,}; {input_tokens:,} input tokens".format(**summary)
    )
    return summary


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--limit", type=int, default=50, help="most transcripts to screen this run (default 50)")
    ap.add_argument("--meeting-id", action="append", help="only these Open Publica meeting ids (repeatable)")
    ap.add_argument("--rescreen", action="store_true", help="also screen meetings already read under this version")
    ap.add_argument("--chunk-chars", type=int, default=DEFAULT_CHUNK_CHARS)
    ap.add_argument("--max-chunks", type=int, default=DEFAULT_MAX_CHUNKS)
    ap.add_argument("--model", default="", help="Jev model (default: TYPESAFE_MODEL or the client default)")
    ap.add_argument("--database-url", default="")
    ap.add_argument("--dry-run", action="store_true", help="estimate tokens and cost; send nothing")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.limit <= 0:
        raise SystemExit("--limit must be positive")
    print(json.dumps(run(args), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
