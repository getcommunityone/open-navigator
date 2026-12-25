"""Classify untyped recorded meetings' governing body with TypeSafe Jev.

Targets meetings whose ``body_type`` is still ``NULL`` in ``public.meeting_body_type`` (3.9% / 13,296 of 341,886 on the
2026-12-09 snapshot). Jev (POST /v1/systemone) returns a single calibrated ``choice`` over the 9 body types in
``dbt_project/seeds/meeting_body_type_label.csv`` plus ``unknown``.

Results land in ``bronze.bronze_meeting_body_jev`` (one row per ``video_id``) and feed
``dbt_project/models/staging/stg_jev__meeting_body.sql``. ``meeting_body_type`` only uses a Jev prediction when every
deterministic source (LocalView, ``event_meeting``, Open Publica, title, YouTube catalog) is ``NULL`` and Jev's
confidence meets the configured floor (default ``0.7``).

Dry run is the default: pass ``--apply --max-usd <dollars>`` to send requests and write rows.
``--calibrate`` makes zero Jev calls and reports accuracy across confidence floors against already-typed rows.

Usage::

    python -m llm.typesafe.classify_meeting_body --limit 500
    python -m llm.typesafe.classify_meeting_body --limit 500 --apply --max-usd 0.50
    python -m llm.typesafe.classify_meeting_body --calibrate
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from core_lib.text import strip_inline_timestamps
from loguru import logger

from llm.typesafe.client import JevClient, JevError, choice
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_meeting_body_jev"
SOURCE_TABLE = "public.meeting_body_type"
RECORDED_TABLE = "intermediate.int_recorded_meeting"
TRANSCRIPT_TABLE = "bronze.bronze_event_youtube_transcript"

MAX_EXCERPT_CHARS = 2_500
# Read more than the excerpt: LocalView's "[0:04:18]" caption stamps (#4305) are removed before the excerpt is cut.
RAW_EXCERPT_CHARS = 2 * MAX_EXCERPT_CHARS
QUESTION_TOKENS = 420
STOP_STATUSES = (401, 402, 403)
CALIBRATION_THRESHOLDS: tuple[float, ...] = (0.5, 0.6, 0.7, 0.8)

# Matches dbt_project/seeds/meeting_body_type_label.csv plus 'unknown'.
BODY_TYPE_CRITERIA: dict[str, str] = {
    "council": (
        "City, town, village, or borough council, board of aldermen, selectboard/select board, "
        "township committee, or municipal governing board."
    ),
    "county_commission": (
        "County commission, county board, county council, board of supervisors (county), "
        "commissioners court, or fiscal court."
    ),
    "school_board": (
        "School board, board of education, school committee, or school district board of trustees."
    ),
    "planning_zoning": (
        "Planning commission, zoning board, board of zoning appeals, board of adjustment, "
        "design review board, or historic preservation commission."
    ),
    "committee": (
        "A committee or subcommittee (e.g., finance committee, public safety committee, "
        "audit committee, or ad-hoc advisory committee)."
    ),
    "board_of_health": "Board of health or public health board/commission.",
    "parks_recreation": "Parks and recreation board, commission, or authority.",
    "housing_authority": "Housing authority, redevelopment/housing board, or public housing commission.",
    "other_board": (
        "Another official board, commission, or authority not listed above "
        "(e.g., utility/water authority, transit board, airport board, library board, ethics board)."
    ),
    "unknown": (
        "Not enough information in the title, metadata, or transcript excerpt to identify which "
        "governing body held the meeting."
    ),
}

QUESTIONS: dict[str, dict[str, Any]] = {
    "body_type": choice(
        "Which single type of local government body held this meeting? Pick 'unknown' if unclear.",
        BODY_TYPE_CRITERIA,
    ),
}


def question_version(questions: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()[:12]


QUESTION_VERSION = question_version(QUESTIONS)

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id                 text PRIMARY KEY,
    question_version         text NOT NULL,
    model                    text,
    body_type                text,
    body_type_confidence     double precision,
    body_type_probabilities  jsonb,
    has_transcript           boolean NOT NULL DEFAULT false,
    classified_at            timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (
    video_id, question_version, model, body_type, body_type_confidence,
    body_type_probabilities, has_transcript, classified_at
)
VALUES (
    %(video_id)s, %(question_version)s, %(model)s, %(body_type)s, %(body_type_confidence)s,
    %(body_type_probabilities)s::jsonb, %(has_transcript)s, %(classified_at)s
)
ON CONFLICT (video_id) DO UPDATE SET
    question_version = EXCLUDED.question_version,
    model = EXCLUDED.model,
    body_type = EXCLUDED.body_type,
    body_type_confidence = EXCLUDED.body_type_confidence,
    body_type_probabilities = EXCLUDED.body_type_probabilities,
    has_transcript = EXCLUDED.has_transcript,
    classified_at = EXCLUDED.classified_at
"""

Store = Any
ClientFactory = Callable[[str | None], Any]


def build_state(
    *,
    title: str | None = None,
    jurisdiction_name: str | None = None,
    state_code: str | None = None,
    jurisdiction_type: str | None = None,
    transcript_excerpt: str | None = None,
) -> str:
    """Build the text Jev reads from meeting metadata and an optional opening transcript excerpt."""
    lines: list[str] = []
    if title and str(title).strip():
        lines.append(f"Title: {str(title).strip()}")
    place_parts = [str(p).strip() for p in (jurisdiction_name, state_code) if p and str(p).strip()]
    if place_parts:
        lines.append(f"Place: {', '.join(place_parts)}")
    if jurisdiction_type and str(jurisdiction_type).strip():
        lines.append(f"Government type: {str(jurisdiction_type).strip()}")
    if transcript_excerpt and str(transcript_excerpt).strip():
        excerpt = str(transcript_excerpt).strip()[:MAX_EXCERPT_CHARS]
        lines.append(f"Opening transcript excerpt:\n{excerpt}")
    return "\n".join(lines)


def estimate_tokens(state: str) -> int:
    return len(state) // 4 + QUESTION_TOKENS


def cost_usd(tokens: int, rate: Mapping[str, float]) -> float:
    return tokens * rate["input_usd_per_1m"] / 1_000_000


def load_rate() -> dict[str, Any] | None:
    from llm.usage.prices import load_prices, model_price

    return model_price("jev-", "interactive", load_prices())


def select_sql(
    *,
    limit: int,
    state: str | None = None,
    only_missing: bool = True,
    rescreen: bool = False,
    table_exists: bool = True,
) -> tuple[str, list[Any]]:
    """Select recorded meetings for Jev body classification."""
    where: list[str] = []
    params: list[Any] = []
    if only_missing:
        where.append("mbt.body_type IS NULL")
    else:
        where.append("mbt.body_type IS NOT NULL")
        where.append("coalesce(mbt.body_source, '') <> 'jev'")
    if state and state.strip():
        where.append("mbt.state_code = %s")
        params.append(state.strip().upper())
    if table_exists and not rescreen:
        where.append(
            f"NOT EXISTS (SELECT 1 FROM {TABLE} s "
            "WHERE s.video_id = mbt.video_id AND s.question_version = %s)"
        )
        params.append(QUESTION_VERSION)
    params.append(limit)
    sql = f"""
        SELECT
            mbt.video_id,
            rm.title,
            mbt.jurisdiction_name,
            mbt.state_code,
            rm.jurisdiction_type,
            tr.raw_text AS transcript_excerpt
        FROM {SOURCE_TABLE} mbt
        LEFT JOIN {RECORDED_TABLE} rm
            ON rm.video_id = mbt.video_id
        LEFT JOIN LATERAL (
            SELECT left(t.raw_text, {RAW_EXCERPT_CHARS}) AS raw_text
            FROM {TRANSCRIPT_TABLE} t
            WHERE t.video_id = mbt.video_id
            ORDER BY t.last_updated DESC NULLS LAST
            LIMIT 1
        ) tr ON true
        WHERE {" AND ".join(where)}
        ORDER BY (nullif(trim(tr.raw_text), '') IS NULL), mbt.meeting_date DESC NULLS LAST, mbt.video_id
        LIMIT %s
    """
    return sql, params


def calibrate_sql(*, state: str | None = None) -> tuple[str, list[Any]]:
    """Join Jev answers to meetings that already have a deterministic body_type."""
    where = [
        "j.question_version = %s",
        "mbt.body_type IS NOT NULL",
        "coalesce(mbt.body_source, '') <> 'jev'",
    ]
    params: list[Any] = [QUESTION_VERSION]
    if state and state.strip():
        where.append("mbt.state_code = %s")
        params.append(state.strip().upper())
    sql = f"""
        SELECT
            j.video_id,
            j.body_type AS predicted_body_type,
            j.body_type_confidence AS confidence,
            mbt.body_type AS actual_body_type
        FROM {TABLE} j
        INNER JOIN {SOURCE_TABLE} mbt
            ON mbt.video_id = j.video_id
        WHERE {" AND ".join(where)}
    """
    return sql, params


def summarize_calibration(
    rows: Sequence[Mapping[str, Any]],
    thresholds: Sequence[float] = CALIBRATION_THRESHOLDS,
) -> dict[str, Any]:
    """Compute kept count, skipped count, and exact-match accuracy at each confidence threshold."""
    total = len(rows)
    by_threshold: dict[str, dict[str, Any]] = {}
    for t in thresholds:
        kept = [
            r
            for r in rows
            if r.get("predicted_body_type")
            and r.get("predicted_body_type") != "unknown"
            and (r.get("confidence") is not None and float(r["confidence"]) >= t)
        ]
        correct = sum(1 for r in kept if r.get("predicted_body_type") == r.get("actual_body_type"))
        by_threshold[f"{t:.1f}"] = {
            "kept": len(kept),
            "skipped": total - len(kept),
            "correct": correct,
            "accuracy": round(correct / len(kept), 4) if kept else None,
        }
    return {"total_joined": total, "question_version": QUESTION_VERSION, "thresholds": by_threshold}


def ask(client: Any, video_id: str, state: str, *, has_transcript: bool) -> dict[str, Any]:
    """Send one Jev request for a meeting and return the bronze row plus input_tokens."""
    with llm_call_context(stage="jev_meeting_body_classify"):
        resp = client.system_one(state=state, questions=QUESTIONS)
    ans = resp.answers.get("body_type")
    return {
        "video_id": video_id,
        "question_version": QUESTION_VERSION,
        "model": resp.model or getattr(client, "model", None),
        "body_type": ans.choice if ans is not None else None,
        "body_type_confidence": ans.confidence if ans is not None else None,
        "body_type_probabilities": json.dumps(ans.probabilities, sort_keys=True) if ans is not None else None,
        "has_transcript": has_transcript,
        "classified_at": datetime.now(UTC),
        "input_tokens": resp.input_tokens,
    }


def _is_valid_cap(max_usd: float | None) -> bool:
    return max_usd is not None and math.isfinite(max_usd) and max_usd > 0


def run_classify(
    args: argparse.Namespace,
    *,
    store: Store,
    client_factory: ClientFactory,
    rate: Mapping[str, float] | None,
) -> dict[str, Any]:
    """Select meetings, estimate cost, and only call Jev when ``--apply`` and a positive ``--max-usd`` are passed."""
    if args.apply and not _is_valid_cap(args.max_usd):
        raise ValueError("--apply requires a finite, positive --max-usd spending cap")
    sql, params = select_sql(
        limit=args.limit,
        state=args.state,
        only_missing=not args.for_calibration,
        rescreen=args.rescreen,
        table_exists=store.table_exists(),
    )
    candidates: list[tuple[dict[str, Any], str, bool]] = []
    for row in store.fetch(sql, params):
        excerpt = strip_inline_timestamps(row.get("transcript_excerpt"))
        state = build_state(
            title=row.get("title"),
            jurisdiction_name=row.get("jurisdiction_name"),
            state_code=row.get("state_code"),
            jurisdiction_type=row.get("jurisdiction_type"),
            transcript_excerpt=excerpt,
        )
        if state:
            candidates.append((row, state, bool(excerpt and str(excerpt).strip())))

    est_tokens = sum(estimate_tokens(state) for _, state, _ in candidates)
    est_cost = cost_usd(est_tokens, rate) if rate else None
    summary: dict[str, Any] = {
        "selected": len(candidates),
        "classified": 0,
        "failed": 0,
        "input_tokens": 0,
        "spent_usd": 0.0,
        "stopped_by_cap": False,
        "estimated_input_tokens": est_tokens,
        "estimated_cost_usd": est_cost,
    }
    cost_text = f"${est_cost:,.4f}" if est_cost is not None else "no price on file"
    logger.info(
        "{:,} meetings selected (questions {}); ~{:,} input tokens, about {}",
        len(candidates),
        QUESTION_VERSION,
        est_tokens,
        cost_text,
    )
    if not args.apply or not candidates:
        if not args.apply:
            logger.info("Dry run only: pass --apply --max-usd <dollars> to call Jev.")
        return summary

    store.ensure_table()
    with client_factory(args.model) as client:
        for row, state, has_transcript in candidates:
            if args.max_usd is not None and summary["spent_usd"] >= args.max_usd:
                summary["stopped_by_cap"] = True
                logger.warning("Stopped at --max-usd ${:.4f}", args.max_usd)
                break
            try:
                result = ask(client, row["video_id"], state, has_transcript=has_transcript)
            except JevError as exc:
                summary["failed"] += 1
                logger.warning("Jev error on {}: {}", row["video_id"], exc)
                if exc.status_code in STOP_STATUSES:
                    raise
                continue
            tokens = result.pop("input_tokens", None) or 0
            store.save(result)
            summary["classified"] += 1
            summary["input_tokens"] += tokens
            if rate:
                summary["spent_usd"] += cost_usd(tokens, rate)
    return summary


def run_calibrate(args: argparse.Namespace, *, store: Store) -> dict[str, Any]:
    """Report accuracy across confidence floors with zero Jev calls."""
    if not store.table_exists():
        logger.warning("{} does not exist yet; nothing to calibrate.", TABLE)
        return summarize_calibration([])
    sql, params = calibrate_sql(state=args.state)
    rows = store.fetch(sql, params)
    return summarize_calibration(rows)


class PgStore:
    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _connect(self) -> Any:
        import psycopg2

        return psycopg2.connect(self.dsn)

    def table_exists(self) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass(%s)", [TABLE])
                return cur.fetchone()[0] is not None
        finally:
            conn.close()

    def ensure_table(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(CREATE_SQL)
            conn.commit()
        finally:
            conn.close()

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        from psycopg2.extras import RealDictCursor

        conn = self._connect()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sql, params)
                return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def save(self, row: dict[str, Any]) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(UPSERT_SQL, row)
            conn.commit()
        finally:
            conn.close()


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Classify untyped meeting bodies with TypeSafe Jev.")
    p.add_argument("--limit", type=int, default=500, help="Maximum meetings to select.")
    p.add_argument("--state", type=str, default=None, help="Optional 2-letter state code filter.")
    p.add_argument("--apply", action="store_true", help="Call Jev and write rows (default is dry run).")
    p.add_argument("--rescreen", action="store_true", help="Reclassify meetings already stored at this question version.")
    p.add_argument(
        "--for-calibration",
        action="store_true",
        help="Select already-typed meetings (body_source <> 'jev') to build a calibration sample.",
    )
    p.add_argument("--calibrate", action="store_true", help="Report threshold accuracy without calling Jev.")
    p.add_argument(
        "--max-usd",
        type=float,
        default=None,
        help="Required finite, positive spending cap with --apply; stops once estimated spend reaches this amount.",
    )
    p.add_argument("--model", type=str, default=None, help="Optional Jev model override.")
    p.add_argument("--database-url", type=str, default="", help="Optional Postgres DSN override.")
    args = p.parse_args(argv)
    if args.apply and not _is_valid_cap(args.max_usd):
        p.error("--apply requires --max-usd to be a finite, positive dollar cap")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    from llm.typesafe.screen_transcripts import _database_url

    args = _parse_args(argv)
    store = PgStore(_database_url(args.database_url))
    if args.calibrate:
        summary = run_calibrate(args, store=store)
    else:
        rate = load_rate()
        summary = run_classify(
            args,
            store=store,
            client_factory=lambda model: JevClient(model=model) if model else JevClient(),
            rate=rate,
        )
    logger.info("Summary: {}", json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
