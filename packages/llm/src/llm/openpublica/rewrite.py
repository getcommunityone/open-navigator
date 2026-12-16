"""Rewrite Open Publica's meeting summaries in our own words with Claude Haiku, through the Message Batches API (#2246).

The owner wants our summaries to read differently from Open Publica's (2026-12-07). Each request sends one meeting's
title, date, body and place, and Open Publica's summary, never the transcript, with the versioned prompt
``prompts/openpublica_summary_rewrite.md``. The Batch API bills half the live rate and returns results within a day.

Two steps, so a run survives a restart:

- ``submit`` builds the requests for summaries not yet rewritten under this prompt version and creates one batch
  (up to 100,000 requests), recorded in ``bronze.bronze_openpublica_rewrite_batch``.
- ``collect`` reads every batch that hasn't been collected. Once a batch has ended, it writes each result to
  ``bronze.bronze_openpublica_summary_rewrite`` and logs its usage through ``llm.usage`` (``api_mode=batch``).

A request that stops at ``max_tokens`` or is refused is stored with that status and no text, never a partial
summary. Nothing is published: the site keeps showing Open Publica's own summary until a later issue serves ours.

Usage::

    python -m llm.openpublica.rewrite submit --limit 50 --dry-run
    python -m llm.openpublica.rewrite submit --limit 50
    python -m llm.openpublica.rewrite collect
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Iterable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.usage.budget import check_budget
from llm.usage.calls import LLMCallUsage, record_llm_call
from llm.usage.prices import load_prices, model_price

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024  # the prompt caps the summary at 220 words; a longer answer is a failure, not a summary
MAX_BATCH_REQUESTS = 100_000  # the Batch API's per-batch limit
# The Batch API also caps a batch at 256 MB. The prompt rides in every request, so the full run (64,575 requests,
# 2026-12-07) is several times that: submit splits it, keeping each batch well under the cap (#2286).
MAX_BATCH_BYTES = 200_000_000

PROMPT_PATH = Path(__file__).resolve().parents[5] / "prompts" / "openpublica_summary_rewrite.md"

MEETING_TABLE = "bronze.bronze_openpublica_meeting"
GOVERNMENT_TABLE = "bronze.bronze_openpublica_government"
REWRITE_TABLE = "bronze.bronze_openpublica_summary_rewrite"
BATCH_TABLE = "bronze.bronze_openpublica_rewrite_batch"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {BATCH_TABLE} (
    batch_id           text PRIMARY KEY,
    prompt_version     text NOT NULL,
    model              text NOT NULL,
    request_count      integer NOT NULL,
    submitted_at       timestamptz NOT NULL DEFAULT now(),
    processing_status  text,
    collected_at       timestamptz,
    meeting_ids        text[]
);
ALTER TABLE {BATCH_TABLE} ADD COLUMN IF NOT EXISTS meeting_ids text[];
CREATE TABLE IF NOT EXISTS {REWRITE_TABLE} (
    meeting_id      text NOT NULL REFERENCES {MEETING_TABLE} (meeting_id),
    prompt_version  text NOT NULL,
    model           text NOT NULL,
    batch_id        text REFERENCES {BATCH_TABLE} (batch_id),
    status          text NOT NULL,
    summary_text    text,
    input_tokens    integer,
    output_tokens   integer,
    error           text,
    house_numbers_removed integer,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, prompt_version)
);
ALTER TABLE {REWRITE_TABLE} ADD COLUMN IF NOT EXISTS house_numbers_removed integer;
"""

UPSERT_SQL = f"""
INSERT INTO {REWRITE_TABLE} (
    meeting_id, prompt_version, model, batch_id, status, summary_text, input_tokens, output_tokens, error,
    house_numbers_removed, created_at
) VALUES (
    %(meeting_id)s, %(prompt_version)s, %(model)s, %(batch_id)s, %(status)s, %(summary_text)s, %(input_tokens)s,
    %(output_tokens)s, %(error)s, %(house_numbers_removed)s, %(created_at)s
)
ON CONFLICT (meeting_id, prompt_version) DO UPDATE SET
    model = EXCLUDED.model, batch_id = EXCLUDED.batch_id, status = EXCLUDED.status,
    summary_text = EXCLUDED.summary_text, input_tokens = EXCLUDED.input_tokens,
    output_tokens = EXCLUDED.output_tokens, error = EXCLUDED.error,
    house_numbers_removed = EXCLUDED.house_numbers_removed, created_at = EXCLUDED.created_at
"""


_STREET_TYPES = (
    "Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Lane|Ln|Place|Pl|Court|Ct|Way|Boulevard|Blvd|Parkway|Pkwy|Highway|Hwy|"
    "Circle|Cir|Terrace|Ter|Trail|Trl|Pike|Square|Sq|Loop"
)
# A house number before a street name: "1800 Whipple Drive", "2602 Bayshore Blvd", "916/926 East 19th Street".
# Two digits or more, so a count before a street-named thing stays ("3 Court Street cases").
_HOUSE_NUMBER_RE = re.compile(
    rf"\b\d{{2,6}}[A-Za-z]?(?:\s*[-/–&]\s*\d{{1,6}}[A-Za-z]?)*\s+"
    rf"(?=(?:(?:North|South|East|West|N|S|E|W)\.?\s+)?(?:[A-Z0-9][\w'.-]*\s+){{1,4}}(?:{_STREET_TYPES})\b)"
)


def strip_house_numbers(text: str) -> tuple[str, int]:
    """Remove house numbers before street names, keeping the street ("1800 Whipple Drive" -> "Whipple Drive").
    The prompt forbids them, but the first test kept them in 3 of 6 zoning and code-enforcement summaries, where the
    property is often someone's home, so code enforces it. Returns the text and how many were removed."""
    return _HOUSE_NUMBER_RE.subn("", text)


def load_prompt(path: Path = PROMPT_PATH) -> str:
    return path.read_text(encoding="utf-8").strip()


def prompt_version(prompt: str, model: str = MODEL) -> str:
    """Changes whenever the prompt or the model does, so a new wording is rewritten again."""
    return hashlib.sha256(f"{model}\n{prompt}".encode()).hexdigest()[:12]


def place_label(city: str | None, state: str | None, government_name: str | None) -> str:
    city, state = (city or "").strip(), (state or "").strip()
    return f"{city}, {state}" if city and state else (government_name or city or "").strip()


def user_message(row: dict[str, Any]) -> str:
    """The meeting's details and Open Publica's summary, as the request's one user turn."""
    when = row.get("meeting_date")
    when_text = when.isoformat() if isinstance(when, date) else (str(when) if when else "unknown")
    lines = [
        f"Meeting title: {row.get('title') or 'unknown'}",
        f"Date: {when_text}",
        f"Body: {row.get('category_name') or 'unknown'}",
        f"Place: {place_label(row.get('city'), row.get('state'), row.get('government_name')) or 'unknown'}",
        "",
        "Source summary (Open Publica):",
        "<source>",
        (row.get("summary") or "").strip(),
        "</source>",
    ]
    return "\n".join(lines)


def request_params(row: dict[str, Any], prompt: str, model: str = MODEL) -> dict[str, Any]:
    """One batch request's ``params``. Thinking is off: a rewrite needs none, and Haiku bills it as output."""
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "thinking": {"type": "disabled"},
        "output_config": {"effort": "low"},
        "system": prompt,
        "messages": [{"role": "user", "content": user_message(row)}],
    }


def build_requests(rows: Iterable[dict[str, Any]], prompt: str, model: str = MODEL) -> list[dict[str, Any]]:
    """Batch requests keyed by meeting id (Open Publica ids are 24 hex characters, valid ``custom_id`` values)."""
    return [{"custom_id": r["meeting_id"], "params": request_params(r, prompt, model)} for r in rows]


def result_row(result: Any, *, batch_id: str, version: str, model: str = MODEL) -> dict[str, Any]:
    """One batch result as a rewrite row. Only a finished, unrefused answer keeps its text."""
    row: dict[str, Any] = {
        "meeting_id": result.custom_id,
        "prompt_version": version,
        "model": model,
        "batch_id": batch_id,
        "status": result.result.type,
        "summary_text": None,
        "input_tokens": None,
        "output_tokens": None,
        "error": None,
        "house_numbers_removed": None,
        "created_at": datetime.now(UTC),
    }
    if result.result.type == "succeeded":
        msg = result.result.message
        row["model"] = getattr(msg, "model", None) or model
        usage = getattr(msg, "usage", None)
        row["input_tokens"] = getattr(usage, "input_tokens", None)
        row["output_tokens"] = getattr(usage, "output_tokens", None)
        text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text").strip()
        if msg.stop_reason == "refusal":
            row["status"] = "refused"
        elif msg.stop_reason == "max_tokens":
            row["status"] = "max_tokens"
        elif not text:
            row["status"] = "empty"
        else:
            text, removed = strip_house_numbers(text)
            if removed:
                logger.info("{}: removed {} house number(s)", result.custom_id, removed)
            row["status"] = "ok"
            row["summary_text"] = text
            row["house_numbers_removed"] = removed
    elif result.result.type == "errored":
        err = getattr(result.result, "error", None)
        inner = getattr(err, "error", err)
        row["error"] = f"{getattr(inner, 'type', '')}: {getattr(inner, 'message', '')}".strip(": ")
    return row


def usage_of(row: dict[str, Any]) -> LLMCallUsage:
    i, o = row.get("input_tokens"), row.get("output_tokens")
    return LLMCallUsage(
        input_token_count=i,
        output_token_count=o,
        total_token_count=(i or 0) + (o or 0) if i is not None or o is not None else None,
    )


def select_sql(version: str, *, table_exists: bool) -> str:
    """Summaries not yet rewritten (or only failed) under this prompt version, in a fixed spread-out order."""
    # Skips meetings already rewritten, and meetings sitting in a batch not yet collected, so a re-run after a crash
    # (or a second submit before collect) never pays for the same meeting twice.
    pending = (
        f"AND NOT EXISTS (SELECT 1 FROM {REWRITE_TABLE} r WHERE r.meeting_id = m.meeting_id "
        f"AND r.prompt_version = %(version)s AND r.status = 'ok') "
        f"AND NOT EXISTS (SELECT 1 FROM {BATCH_TABLE} b WHERE b.collected_at IS NULL "
        f"AND b.prompt_version = %(version)s AND m.meeting_id = ANY(b.meeting_ids))"
        if table_exists
        else ""
    )
    return f"""
        SELECT m.meeting_id, m.title, m.meeting_date, m.category_name, m.summary,
               g.city, g.state, g.name AS government_name
        FROM {MEETING_TABLE} m
        LEFT JOIN {GOVERNMENT_TABLE} g ON g.government_id = m.government_id
        WHERE m.summary IS NOT NULL AND length(m.summary) > 0
          AND (%(meeting_ids)s::text[] IS NULL OR m.meeting_id = ANY(%(meeting_ids)s::text[]))
          {pending}
        ORDER BY md5(m.meeting_id)
        LIMIT %(limit)s
    """


def split_requests(
    requests: list[dict[str, Any]], max_bytes: int = MAX_BATCH_BYTES, max_requests: int = MAX_BATCH_REQUESTS
) -> list[list[dict[str, Any]]]:
    """Requests in order, cut into batches of at most ``max_requests`` and about ``max_bytes`` of JSON each."""
    batches: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    size = 0
    for req in requests:
        n = len(json.dumps(req).encode())
        if current and (size + n > max_bytes or len(current) >= max_requests):
            batches.append(current)
            current, size = [], 0
        current.append(req)
        size += n
    if current:
        batches.append(current)
    return batches


STAGE = "openpublica_rewrite"  # the usage rows' stage, so ``LLM_BUDGET_USD_OPENPUBLICA_REWRITE`` applies (#3031)


def chunk_worst_usd(chunk: Sequence[dict[str, Any]], model: str = MODEL, prices: dict[str, Any] | None = None) -> float:
    """The most one batch can cost: its input (about 4 characters a token) plus ``MAX_TOKENS`` of output per
    request, at the model's batch rates. 0 when the model has no sourced batch price: the daily and monthly
    limits still hold, but this batch's own size can't be added to them."""
    prices = prices if prices is not None else load_prices()
    rates = model_price(model, "batch", prices)
    if not rates:
        return 0.0
    chars = sum(len(r["params"]["system"]) + len(r["params"]["messages"][0]["content"]) for r in chunk)
    output = MAX_TOKENS * len(chunk)
    return round((chars // 4 * rates["input_usd_per_1m"] + output * rates["output_usd_per_1m"]) / 1_000_000, 6)


def budget_stop(model: str, estimate_usd: float, *, check: Any = check_budget) -> str | None:
    """``None`` when a batch costing up to ``estimate_usd`` fits the spending budget, else the reason it doesn't
    (``llm.usage.budget``, #3031). At the default ``LLM_DAILY_BUDGET_USD=0`` nothing is sent."""
    decision = check(model=model, stage=STAGE, estimate_usd=estimate_usd)
    return None if decision.allowed else decision.reason


def _anthropic_client() -> Any:
    import anthropic

    return anthropic.Anthropic()


def send_batches(
    chunks: Sequence[Sequence[dict[str, Any]]],
    *,
    model: str,
    record: Any,
    client_factory: Any = _anthropic_client,
    check: Any = check_budget,
    prices: dict[str, Any] | None = None,
    pending_requests: int = 0,
) -> dict[str, Any]:
    """Create one batch per chunk while each fits the spending budget, calling ``record(batch, chunk)`` for each.

    ``{"batch_ids": [...]}``, plus ``"stopped"`` (the reason) when the budget stopped the run. No client is made
    when the first batch doesn't fit, so a machine at the default budget of 0 needs no key.

    ``pending_requests`` is how many requests sit in batches submitted earlier and not yet collected: their usage is
    not logged yet, so each counts at this run's average worst case per request."""
    prices = prices if prices is not None else load_prices()
    out: dict[str, Any] = {"batch_ids": []}
    client = None
    # A batch's usage is logged only when it is collected, so uncollected batches (earlier runs' and this run's)
    # are added by hand.
    worsts = [chunk_worst_usd(chunk, model, prices) for chunk in chunks]
    n_requests = sum(len(c) for c in chunks)
    committed = max(0, pending_requests) * (sum(worsts) / n_requests if n_requests else 0.0)
    for i, (chunk, worst) in enumerate(zip(chunks, worsts), 1):
        stop = budget_stop(model, committed + worst, check=check)
        if stop:
            logger.warning(
                "STOP: budget: {} ({}); {} of {} batch(es) not sent", stop, model, len(chunks) - i + 1, len(chunks)
            )
            out["stopped"] = stop
            break
        if client is None:
            client = client_factory()
        batch = client.messages.batches.create(requests=list(chunk))
        logger.info("Created batch {} ({}/{}, {:,} requests); recording it", batch.id, i, len(chunks), len(chunk))
        record(batch, chunk)
        out["batch_ids"].append(batch.id)
        committed += worst
    return out


def _connect(database_url: str):
    import psycopg2

    from llm.gemini.analyze_backlog import _resolve_database_url

    return psycopg2.connect(_resolve_database_url(database_url))


def submit(args: argparse.Namespace) -> dict[str, Any]:
    from psycopg2.extras import RealDictCursor

    prompt = load_prompt()
    version = prompt_version(prompt, args.model)
    limit = args.limit
    conn = _connect(args.database_url)
    try:
        # Tables (and the meeting_ids column) first: the selection reads pending batches, and a batch that is paid
        # for but has nowhere to be recorded can't be collected. CREATE/ADD COLUMN IF NOT EXISTS only.
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
        conn.commit()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                select_sql(version, table_exists=True),
                {"version": version, "meeting_ids": args.meeting_id or None, "limit": limit},
            )
            rows = cur.fetchall()
        requests = build_requests(rows, prompt, args.model)
        chunks = split_requests(requests)
        summary: dict[str, Any] = {"prompt_version": version, "requests": len(requests), "batches": len(chunks)}
        logger.info("{:,} summaries to rewrite (prompt {}, {})", len(requests), version, args.model)
        if not requests:
            return summary
        if args.dry_run:
            chars = sum(len(prompt) + len(r["params"]["messages"][0]["content"]) for r in requests)
            summary["estimated_input_tokens"] = chars // 4
            logger.success(
                "Dry run: ~{:,} input tokens over {:,} requests in {} batch(es). Nothing sent.",
                chars // 4,
                len(requests),
                len(chunks),
            )
            return summary

        def record(batch: Any, chunk: Sequence[dict[str, Any]]) -> None:
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO {BATCH_TABLE} "
                    "(batch_id, prompt_version, model, request_count, processing_status, meeting_ids) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    [
                        batch.id,
                        version,
                        args.model,
                        len(chunk),
                        batch.processing_status,
                        [r["custom_id"] for r in chunk],
                    ],
                )
            conn.commit()

        with conn.cursor() as cur:
            cur.execute(f"SELECT coalesce(sum(request_count), 0) FROM {BATCH_TABLE} WHERE collected_at IS NULL")
            pending = int(cur.fetchone()[0])
        if pending:
            logger.info("{:,} request(s) in uncollected batches count against the budget", pending)
        summary.update(send_batches(chunks, model=args.model, record=record, pending_requests=pending))
        if summary["batch_ids"]:
            logger.success("Submitted {} of {} batch(es)", len(summary["batch_ids"]), len(chunks))
        return summary
    finally:
        conn.close()


def collect(args: argparse.Namespace) -> dict[str, Any]:
    import anthropic

    client = anthropic.Anthropic()
    conn = _connect(args.database_url)
    summary: dict[str, Any] = {"batches": 0, "still_processing": 0, "rows": {}}
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            cur.execute(f"SELECT batch_id, prompt_version, model FROM {BATCH_TABLE} WHERE collected_at IS NULL")
            pending = cur.fetchall()
        for batch_id, version, model in pending:
            batch = client.messages.batches.retrieve(batch_id)
            with conn.cursor() as cur:
                cur.execute(
                    f"UPDATE {BATCH_TABLE} SET processing_status = %s WHERE batch_id = %s",
                    [batch.processing_status, batch_id],
                )
            conn.commit()
            if batch.processing_status != "ended":
                summary["still_processing"] += 1
                logger.info("Batch {} is {} ({})", batch_id, batch.processing_status, batch.request_counts)
                continue
            counts: dict[str, int] = {}
            rows: list[dict[str, Any]] = []
            for result in client.messages.batches.results(batch_id):
                row = result_row(result, batch_id=batch_id, version=version, model=model)
                counts[row["status"]] = counts.get(row["status"], 0) + 1
                rows.append(row)
                with conn.cursor() as cur:
                    cur.execute(UPSERT_SQL, row)
            with conn.cursor() as cur:
                cur.execute(f"UPDATE {BATCH_TABLE} SET collected_at = now() WHERE batch_id = %s", [batch_id])
            conn.commit()
            # Usage only after the commit: a crash before it leaves the batch uncollected, and a re-run must not
            # log the same tokens twice.
            for row in rows:
                if row["input_tokens"] is not None:
                    record_llm_call(
                        provider="anthropic",
                        model=row["model"],
                        usage=usage_of(row),
                        is_ok=row["status"] == "ok",
                        error_type=None if row["status"] == "ok" else row["status"],
                        api_mode="batch",
                        stage="openpublica_rewrite",
                        video_id=row["meeting_id"],
                    )
            summary["batches"] += 1
            for k, v in counts.items():
                summary["rows"][k] = summary["rows"].get(k, 0) + v
            logger.success("Collected batch {}: {}", batch_id, counts)
        return summary
    finally:
        conn.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("submit", help="create one batch of rewrite requests")
    s.add_argument("--limit", type=int, default=50, help="most summaries in this batch (default 50)")
    s.add_argument("--meeting-id", action="append", help="only these Open Publica meeting ids (repeatable)")
    s.add_argument("--model", default=MODEL)
    s.add_argument("--dry-run", action="store_true", help="count requests and tokens; send nothing")
    s.add_argument("--database-url", default="")
    c = sub.add_parser("collect", help="store the results of every ended batch not yet collected")
    c.add_argument("--database-url", default="")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "submit":
        if args.limit <= 0:
            raise SystemExit("--limit must be positive")
        out = submit(args)
    else:
        out = collect(args)
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
