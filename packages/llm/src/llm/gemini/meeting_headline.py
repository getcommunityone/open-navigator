"""Headline tier: a title, a short summary and up to 5 decisions from a trimmed transcript (#1832, refs #1823).

Cheap alternative to the full "light" analysis. One interactive Gemini Flash-Lite call per meeting on about
10k input tokens (the opening plus the episodes with votes, see :func:`trim_transcript`) and at most about 400
output tokens. Results are upserted into ``bronze.bronze_meeting_headline_ai`` keyed by
``(video_id, prompt_version)``, so a meeting is paid for once per prompt version.

CLI: ``python -m llm.gemini.meeting_headline --video-ids-file F --dry-run`` (no API calls, no writes), or
``... --max-usd 5`` for a real run. The paid run is the owner's decision.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from llm.typesafe.episodes import split_episodes
from llm.typesafe.screen_transcripts import CHARS_PER_TOKEN

STAGE = "meeting_headline"
TABLE = "bronze.bronze_meeting_headline_ai"
DEFAULT_MODEL = "gemini-2.5-flash-lite"
DEFAULT_MAX_INPUT_TOKENS = 10_000
MAX_OUTPUT_TOKENS = (
    500  # the call's cap; the price estimate assumes OUTPUT_ESTIMATE_TOKENS
)
OUTPUT_ESTIMATE_TOKENS = 400
MAX_TITLE_WORDS = 12
MAX_DECISIONS = 5
OUTCOMES = ("approved", "denied", "tabled", "continued", "discussed", "unclear")
OPENING_SHARE = (
    0.25  # of the transcript budget: the opening kept before the vote episodes
)
TRIM_CHUNK_CHARS = 4_000  # episode chunks this size, so the opening is "a chunk or two" not a whole hearing
MIN_PARTIAL_CHARS = 400
PROMPT_PATH = Path(__file__).resolve().parents[5] / "prompts" / "meeting_headline.md"

DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id text NOT NULL,
    prompt_version text NOT NULL,
    model text,
    title text,
    summary text,
    decisions jsonb,
    input_tokens integer,
    output_tokens integer,
    trimmed_chars integer,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, prompt_version)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE}
    (video_id, prompt_version, model, title, summary, decisions, input_tokens, output_tokens, trimmed_chars, created_at)
VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, now())
ON CONFLICT (video_id, prompt_version) DO UPDATE SET
    model = EXCLUDED.model, title = EXCLUDED.title, summary = EXCLUDED.summary, decisions = EXCLUDED.decisions,
    input_tokens = EXCLUDED.input_tokens, output_tokens = EXCLUDED.output_tokens,
    trimmed_chars = EXCLUDED.trimmed_chars, created_at = now()
"""


# --- prompt -----------------------------------------------------------------------------------------------------


def load_prompt(path: Path = PROMPT_PATH) -> str:
    return path.read_text(encoding="utf-8")


def prompt_version(text: str) -> str:
    """The ``version:`` line at the top of the prompt plus a short sha256 of its text: ``1-ab12cd34ef``."""
    match = re.search(r"^version:\s*(\S+)", text, re.MULTILINE)
    base = match.group(1) if match else "0"
    return f"{base}-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:10]}"


def estimate_tokens(text: str) -> int:
    return -(-len(text) // CHARS_PER_TOKEN)


# --- trimming ---------------------------------------------------------------------------------------------------


def _full_text(segments: Sequence[dict[str, Any]]) -> str:
    return " ".join(
        " ".join(str(s.get("text") or "").split()) for s in segments
    ).strip()


def _head_tail(text: str, budget_chars: int) -> str:
    """The first and last parts of ``text`` within the budget (60/40), joined by a marker."""
    if len(text) <= budget_chars:
        return text
    head = int(budget_chars * 0.6)
    tail = budget_chars - head
    return f"{text[:head].rstrip()}\n[...]\n{text[-tail:].lstrip()}"


def trim_transcript(
    video_id: str, segments: Sequence[dict[str, Any]], budget_chars: int
) -> str:
    """The part of a transcript the headline call reads, at most about ``budget_chars``.

    A transcript that fits is sent whole. Otherwise: the opening (the first episode's first chunks, up to
    ``OPENING_SHARE`` of the budget), then the episodes with a vote, in order, until the budget is used (the last
    one that does not fit is cut to its tail, where its vote is). Untimed text (one segment) or a meeting with no
    vote episodes falls back to the first and last parts of the text."""
    text = _full_text(segments)
    if len(text) <= budget_chars:
        return text
    if len(segments) <= 1:
        return _head_tail(text, budget_chars)
    episodes = split_episodes(video_id, list(segments), chunk_chars=TRIM_CHUNK_CHARS)
    voted = [e for e in episodes if e.has_vote]
    if not episodes or not voted:
        return _head_tail(text, budget_chars)

    parts: list[str] = []
    used = 0
    opening_cap = int(budget_chars * OPENING_SHARE)
    first = episodes[0]
    for chunk in first.chunks[:2]:
        if used + len(chunk) > opening_cap:
            if used == 0:
                parts.append(chunk[:opening_cap])
                used = len(parts[0])
            break
        parts.append(chunk)
        used += len(chunk) + 1
    for ep in voted:
        if ep is first and parts:
            # the opening is part of this episode; add the rest of it (its vote chunks) without repeating chunks
            body = " ".join(c for c in ep.chunks if c not in parts)
        else:
            body = " ".join(ep.chunks) or ep.text
        if not body:
            continue
        room = budget_chars - used
        if len(body) + 1 <= room:
            parts.append(body)
            used += len(body) + 1
            continue
        if room >= MIN_PARTIAL_CHARS:
            parts.append("[...] " + body[-(room - 6) :])
        break
    return "\n\n".join(parts)


# --- model output -----------------------------------------------------------------------------------------------


def validate_output(obj: Any) -> dict[str, Any] | None:
    """Clean a parsed model reply, or ``None`` if it is not a headline object.

    An unknown outcome becomes ``unclear``, a title is cut to 12 words, at most 5 decisions are kept."""
    if not isinstance(obj, dict):
        return None
    title = " ".join(str(obj.get("title") or "").split())
    summary = " ".join(str(obj.get("summary") or "").split())
    if not title and not summary:
        return None
    title = " ".join(title.split()[:MAX_TITLE_WORDS])
    decisions: list[dict[str, str]] = []
    raw = obj.get("decisions")
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        headline = " ".join(str(item.get("headline") or "").split())
        if not headline:
            continue
        outcome = str(item.get("outcome") or "").strip().lower()
        decisions.append(
            {
                "headline": headline,
                "outcome": outcome if outcome in OUTCOMES else "unclear",
            }
        )
        if len(decisions) >= MAX_DECISIONS:
            break
    return {"title": title, "summary": summary, "decisions": decisions}


def parse_reply(text: str) -> dict[str, Any] | None:
    from llm.gemini.genai_text_client import extract_json_from_model_text

    return validate_output(extract_json_from_model_text(text))


# --- cost -------------------------------------------------------------------------------------------------------


def call_cost(
    model: str, input_tokens: int, output_tokens: int, prices: dict[str, Any]
) -> float | None:
    from llm.usage.prices import call_cost_usd

    return call_cost_usd(
        {
            "model": model,
            "api_mode": "interactive",
            "input_token_count": input_tokens,
            "output_token_count": output_tokens,
        },
        prices,
    )


# --- database ---------------------------------------------------------------------------------------------------


def load_video_ids(path: Path) -> list[str]:
    ids: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line and line not in ids:
            ids.append(line)
    return ids


def load_segments(conn: Any, video_id: str) -> list[dict[str, Any]] | None:
    """The meeting's transcript segments from the warehouse (DB-first), or ``None`` when there is no text."""
    from psycopg2.extras import RealDictCursor

    from llm.gemini.transcript_db import normalize_transcript_row
    from llm.typesafe.topic_lean import TRANSCRIPT_SQL

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(TRANSCRIPT_SQL, [video_id])
        row = cur.fetchone()
    yt = normalize_transcript_row(dict(row)) if row else None
    return yt["segments"] if yt else None


def done_video_ids(conn: Any, version: str) -> set[str]:
    """Videos that already have a row at ``version``. Empty when the table does not exist yet (read-only)."""
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s)", [TABLE])
        if cur.fetchone()[0] is None:
            return set()
        cur.execute(
            f"SELECT video_id FROM {TABLE} WHERE prompt_version = %s", [version]
        )
        return {r[0] for r in cur.fetchall()}


def save_row(conn: Any, row: dict[str, Any]) -> None:
    with conn.cursor() as cur:
        cur.execute(
            UPSERT_SQL,
            [
                row["video_id"],
                row["prompt_version"],
                row["model"],
                row["title"],
                row["summary"],
                json.dumps(row["decisions"]),
                row["input_tokens"],
                row["output_tokens"],
                row["trimmed_chars"],
            ],
        )
    conn.commit()


# --- the run ----------------------------------------------------------------------------------------------------


@dataclass
class RunStats:
    meetings: int = 0
    skipped_done: int = 0
    skipped_no_transcript: int = 0
    done: int = 0
    failed: list[str] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    stopped_by_cap: bool = False


def call_model(
    *, model: str, system: str, user: str, video_id: str
) -> tuple[str, int, int]:
    """One interactive Flash-Lite call in JSON mode. Returns ``(text, input_tokens, output_tokens)``.

    Goes through ``call_gemini_text`` (key pool, ``GEMINI_USE_TIER``, retries); it writes the ``llm_calls``
    usage row, labelled with this stage and video."""
    from llm.gemini.genai_text_client import call_gemini_text, resolve_gemini_api_key
    from llm.usage.calls import llm_call_context

    key = resolve_gemini_api_key()
    with llm_call_context(stage=STAGE, video_id=video_id, api_mode="interactive"):
        result = call_gemini_text(
            api_key=key,
            model=model,
            user_text=user,
            system_instruction=system,
            temperature=0.1,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            thinking_budget=0,
            json_mode=True,
        )
    usage = result.usage
    out = (getattr(usage, "output_token_count", None) or 0) + (
        getattr(usage, "thinking_token_count", None) or 0
    )
    return result.text, int(getattr(usage, "input_token_count", None) or 0), int(out)


def _user_text(passage: str) -> str:
    return f"Transcript passage:\n\n{passage}"


def run(
    conn: Any,
    video_ids: Sequence[str],
    *,
    model: str = DEFAULT_MODEL,
    max_input_tokens: int = DEFAULT_MAX_INPUT_TOKENS,
    max_usd: float | None = None,
    dry_run: bool = False,
    caller: Callable[..., tuple[str, int, int]] = call_model,
    prompt_text: str | None = None,
    prices: dict[str, Any] | None = None,
) -> RunStats:
    """Headline each video. ``dry_run``: load and trim only, no model call and no write."""
    from llm.usage.prices import load_prices

    prompt = prompt_text if prompt_text is not None else load_prompt()
    version = prompt_version(prompt)
    prices = prices if prices is not None else load_prices()
    prompt_tokens = estimate_tokens(prompt)
    budget_chars = max(max_input_tokens - prompt_tokens, 0) * CHARS_PER_TOKEN
    if not dry_run:
        with conn.cursor() as cur:
            cur.execute(DDL)
        conn.commit()
    done = done_video_ids(conn, version)
    stats = RunStats(meetings=len(video_ids))

    for vid in video_ids:
        if vid in done:
            stats.skipped_done += 1
            continue
        segments = load_segments(conn, vid)
        if not segments or not _full_text(segments):
            stats.skipped_no_transcript += 1
            continue
        passage = trim_transcript(vid, segments, budget_chars)
        est_in = prompt_tokens + estimate_tokens(passage)
        if dry_run:
            stats.done += 1
            stats.input_tokens += est_in
            stats.output_tokens += OUTPUT_ESTIMATE_TOKENS
            continue
        if max_usd is not None:
            projected = call_cost(model, est_in, MAX_OUTPUT_TOKENS, prices)
            if projected is None:
                raise RuntimeError(
                    f"no sourced interactive price for {model}; cannot enforce --max-usd"
                )
            if stats.cost_usd + projected > max_usd:
                stats.stopped_by_cap = True
                logger.warning(
                    "stopping before {}: spent ${:.4f} + next call up to ${:.4f} would exceed --max-usd ${:.2f}",
                    vid,
                    stats.cost_usd,
                    projected,
                    max_usd,
                )
                break
        parsed: dict[str, Any] | None = None
        in_tok = out_tok = 0
        for attempt in (1, 2):  # invalid JSON: one retry
            try:
                text, i, o = caller(
                    model=model, system=prompt, user=_user_text(passage), video_id=vid
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning("{}: model call failed: {}", vid, exc)
                break
            in_tok += i
            out_tok += o
            stats.input_tokens += i
            stats.output_tokens += o
            stats.cost_usd += call_cost(model, i, o, prices) or 0.0
            parsed = parse_reply(text)
            if parsed is not None:
                break
            logger.warning("{}: invalid JSON from the model (attempt {})", vid, attempt)
        if parsed is None:
            stats.failed.append(vid)
            continue
        save_row(
            conn,
            {
                "video_id": vid,
                "prompt_version": version,
                "model": model,
                "trimmed_chars": len(passage),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                **parsed,
            },
        )
        stats.done += 1
        logger.success("{}: {}", vid, parsed["title"])
    return stats


def dry_run_report(
    stats: RunStats, model: str, prices: dict[str, Any] | None = None
) -> str:
    from llm.usage.prices import load_prices

    n = stats.done
    cost = call_cost(
        model, stats.input_tokens, stats.output_tokens, prices or load_prices()
    )
    price = f"${cost:.4f}" if cost is not None else "unknown (no sourced price)"
    return "\n".join(
        [
            f"meetings listed:          {stats.meetings}",
            f"to headline:              {n}",
            f"skipped, already done:    {stats.skipped_done}",
            f"skipped, no transcript:   {stats.skipped_no_transcript}",
            (
                f"trimmed input tokens:     {stats.input_tokens:,} total (prompt included), "
                f"{(stats.input_tokens // n) if n else 0:,} average"
            ),
            f"output tokens (estimate): {stats.output_tokens:,} ({OUTPUT_ESTIMATE_TOKENS} per meeting)",
            f"estimated price:          {price} on {model} interactive",
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Headline tier: title, summary and decisions from a trimmed transcript."
    )
    p.add_argument(
        "--video-ids-file",
        type=Path,
        required=True,
        help="one video id per line; # starts a comment",
    )
    p.add_argument(
        "--max-input-tokens-per-meeting", type=int, default=DEFAULT_MAX_INPUT_TOKENS
    )
    p.add_argument(
        "--max-usd",
        type=float,
        default=None,
        help="hard cost cap; required unless --dry-run",
    )
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--database-url", default=None, help="default: $DATABASE_URL")
    p.add_argument(
        "--dry-run", action="store_true", help="no API calls and no database writes"
    )
    p.add_argument(
        "--limit", type=int, default=None, help="only the first N listed videos"
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.dry_run and args.max_usd is None:
        logger.error("--max-usd is required unless --dry-run")
        return 2
    url = args.database_url or os.environ.get("DATABASE_URL")
    if not url:
        logger.error("no database: pass --database-url or set DATABASE_URL")
        return 2
    ids = load_video_ids(args.video_ids_file)
    if args.limit:
        ids = ids[: args.limit]

    import psycopg2

    conn = psycopg2.connect(url)
    try:
        if args.dry_run:
            conn.set_session(readonly=True)
        stats = run(
            conn,
            ids,
            model=args.model,
            max_input_tokens=args.max_input_tokens_per_meeting,
            max_usd=args.max_usd,
            dry_run=args.dry_run,
        )
    finally:
        conn.close()
    if args.dry_run:
        print(dry_run_report(stats, args.model))
        return 0
    logger.success(
        "headlined {} of {} (failed {}, skipped {}+{}); spent ${:.4f}",
        stats.done,
        stats.meetings,
        len(stats.failed),
        stats.skipped_done,
        stats.skipped_no_transcript,
        stats.cost_usd,
    )
    if stats.stopped_by_cap:
        logger.warning(
            "stopped by --max-usd; re-run to continue (finished meetings are skipped)"
        )
    return 1 if stats.failed else 0


if __name__ == "__main__":
    sys.exit(main())
