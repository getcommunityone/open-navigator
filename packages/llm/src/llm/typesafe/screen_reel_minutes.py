"""Screen 2-to-4-mention Reels topic minutes with Jev: is this minute actually about the topic? (#5743)

Reels makes a topic clip without AI when a topic's phrases are said 5+ times in one minute (or 4 times in 3+ phrases).
Minutes with 2 to 4 mentions that fall short of that threshold are screened here with one neutral yes/no Noul question.
Each answer lands in ``bronze.bronze_reel_minute_jev``, keyed by ``(video_id, topic_id, start_seconds, question_version)``.

Nothing is asked twice for the same minute and question wording. Selection runs best-first (most mentions, then newest)
and stops before ``--max-usd``. Before enabling any cutoff in ``int_reel_topic_clip``, run a blind check on at least
200 minutes (``--sample 200 --output-blind /tmp/blind_200.jsonl``) against independent judges and set the cutoff only
where both judges reach >= 90% precision.

Usage::

    python -m llm.typesafe.screen_reel_minutes --dry-run --since 2025-01-01 --limit 5000
    python -m llm.typesafe.screen_reel_minutes --sample 200 --max-usd 0.25 --output-blind /tmp/blind_200.jsonl
    python -m llm.typesafe.screen_reel_minutes --since 2025-01-01 --limit 10000 --max-usd 2.00 --workers 8
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from core_lib.paths import repo_root
from loguru import logger

from llm.typesafe.client import JevClient, JevError, noul
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_reel_minute_jev"
QUESTION_KEY = "about_topic"

# Must stay in sync with reel_held_topic_ids() in dbt_project/macros/reel_topic_rules.sql.
HELD_TOPIC_IDS: tuple[int, ...] = (100016, 100017, 100107, 100131, 100143, 100146, 100902)

QUESTIONS: dict[str, dict[str, Any]] = {
    QUESTION_KEY: noul(
        "The spoken minute from a public meeting is genuinely and substantively about the named civic topic "
        "(discussion, staff presentation, public comment, agenda item, motion, or vote concerning that topic). "
        "It is NOT an accidental phrase match, a passing aside, an organization or road name, a roll call, "
        "an agenda listing without discussion, or a different subject that happens to reuse a word."
    ),
}


def question_version(questions: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(questions, sort_keys=True).encode("utf-8")).hexdigest()[:12]


QUESTION_VERSION = question_version(QUESTIONS)

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id          text NOT NULL,
    topic_id          integer NOT NULL,
    start_seconds     numeric NOT NULL,
    question_version  text NOT NULL,
    about_topic_p     double precision,
    model             text,
    screened_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, topic_id, start_seconds, question_version)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (
    video_id, topic_id, start_seconds, question_version, about_topic_p, model, screened_at
) VALUES (
    %(video_id)s, %(topic_id)s, %(start_seconds)s, %(question_version)s, %(about_topic_p)s, %(model)s, %(screened_at)s
)
ON CONFLICT (video_id, topic_id, start_seconds, question_version) DO UPDATE SET
    about_topic_p = EXCLUDED.about_topic_p,
    model = EXCLUDED.model,
    screened_at = EXCLUDED.screened_at
"""

STOP_STATUSES = frozenset({401, 402, 403})
# Jev counts the question as input on every call. One short Noul question measured about 370 tokens
# (screen_news_headlines, December 4, 2026), so 400 keeps the estimate, and the spend cap built on it, on the safe side.
QUESTION_TOKENS = 400
MIN_PASS_PRECISION = 0.90
# A cutoff that keeps fewer checked minutes than this proves nothing: 9 of 10 right can be luck.
MIN_ACCEPTED = 30

Store = Any  # fetch(sql, params) -> list[dict]; save(row); ensure_table(); table_exists()
ClientFactory = Callable[[str | None], Any]


def _dbt_rule(name: str) -> str:
    """The body of a no-argument dbt macro, so this screen reads the clip's own patterns and never a copy of them."""
    macros = repo_root(__file__) / "dbt_project" / "macros"
    for path in sorted(macros.glob("*.sql")):
        body = re.search(rf"\{{% macro {name}\(\) -%\}}\n(.*)\n\{{%- endmacro", path.read_text(encoding="utf-8"))
        if body:
            return body.group(1).replace("%", "%%")  # psycopg2 reads a single % as a parameter
    raise LookupError(f"dbt macro {name} not found in {macros}")


def build_state(
    topic_name: str | None,
    matched_phrases: Sequence[str] | None,
    minute_text: str | None,
) -> str:
    """Build the neutral Jev input state: topic name, matched phrases, and the spoken minute."""
    topic = " ".join(str(topic_name or "").split())
    text = " ".join(str(minute_text or "").split())
    if not topic or not text:
        return ""
    phrases = [p.strip() for p in (matched_phrases or ()) if p and str(p).strip()]
    lines = [f"Topic: {topic}"]
    if phrases:
        lines.append(f"Matched phrases: {', '.join(phrases)}")
    lines.append(f"Spoken minute:\n{text}")
    return "\n".join(lines)


def estimate_tokens(state: str) -> int:
    """Rough ~4 chars/token estimate plus the fixed question overhead."""
    return len(state) // 4 + QUESTION_TOKENS


def cost_usd(tokens: int, rate: Mapping[str, float]) -> float:
    return tokens * rate["input_usd_per_1m"] / 1_000_000


def load_rate() -> dict[str, Any] | None:
    from llm.usage.prices import load_prices, model_price

    return model_price("jev-", "interactive", load_prices())


def select_sql(
    *,
    since: str,
    limit: int,
    sample: int | None = None,
    seed: int = 42,
    table_exists: bool = True,
) -> tuple[str, list[Any]]:
    """Select unscreened 2-to-4-mention candidate minutes from ``int_topic_busiest_minute``.

    - Best-first order by default: most mentions, then newest meeting date, then stable tie-breakers.
    - When ``sample`` is set, draws ``sample`` deterministic pseudo-random candidates (via ``md5`` + seed) for blind checking.
    - Never selects a ``(video_id, topic_id, start_seconds, question_version)`` already stored in ``bronze.bronze_reel_minute_jev``.
    - Leaves out what ``int_reel_topic_clip`` always drops for safety or kind, by the same tables and patterns, so a
      school's recording or a speaker's home address is never sent to Jev. Those rules are on the words said, so the
      words of an older 2-to-3-mention row (``minute_text`` still null) are cut from its captions here, one row at a
      time in order, until ``limit`` rows pass. Whole transcripts never leave the database.
    """
    held = ", ".join(str(i) for i in HELD_TOPIC_IDS)
    names = "concat_ws(' ', j.name, b.jurisdiction_name, b.body_name, mo.body_name, l.event_title, mo.title)"
    title = "coalesce(l.event_title, mo.title, '')"
    # NOT IN, which Postgres hashes: with NOT EXISTS it guessed one minute was left and read a whole list for each of 150,000.
    not_in = "m.video_id NOT IN (SELECT v.video_id FROM {} v WHERE v.video_id IS NOT NULL)"
    where = [
        "m.n_mentions >= 2",
        "NOT (m.n_mentions >= 5 OR (m.n_mentions >= 4 AND coalesce(cardinality(m.matched_phrases), 0) >= 3))",
        f"m.topic_id NOT IN ({held})",
        "m.start_seconds IS NOT NULL",
        "m.end_seconds IS NOT NULL",
        "m.end_seconds - m.start_seconds >= 15",
        "l.event_date >= %s::date",
        "b.body_type IS DISTINCT FROM 'school_board'",
        "coalesce(j.jurisdiction_type, '') !~* 'school'",
        f"{names} !~* {_dbt_rule('decision_clip_school_name_pattern')}",
        not_in.format("intermediate.int_school_board_recording"),
        not_in.format("public.student_event_video"),
        not_in.format("intermediate.int_not_a_meeting_recording"),
        # an Open Publica recap or event, not a meeting
        rf"""(m.video_id NOT LIKE 'openpublica:%%' OR (
            {title} !~* '(\mrecap\M|\mhighlights?\M.*\medition|mayor''?s minutes|mayor''?s take)'
            AND NOT ({title} ~* '{_dbt_rule("event_title_regex")}'
                     AND {title} !~* '{_dbt_rule("event_title_meeting_word_regex")}')))""",
    ]
    titles_and_words = "concat_ws(' ', c.event_title, c.openpublica_title, said.minute_text)"
    words_ok = [
        f"{titles_and_words} !~* {_dbt_rule('decision_clip_youth_pattern')}",
        f"{titles_and_words} !~* {_dbt_rule('reel_unsafe_speech_pattern')}",
        # this one needs the capitals of a name, so it is the only one that minds them
        f"said.minute_text !~ {_dbt_rule('reel_name_and_address_pattern')}",
        *(
            f"said.minute_text !~* {_dbt_rule(name)}"
            for name in (
                "reel_young_age_pattern",
                "first_person_status_regex",
                "reel_home_words_pattern",
                "reel_spoken_address_pattern",
                "reel_own_story_pattern",
            )
        ),
    ]
    params: list[Any] = [since]
    if table_exists:
        where.append(
            f"NOT EXISTS ("
            f"SELECT 1 FROM {TABLE} s "
            f"WHERE s.video_id = m.video_id AND s.topic_id = m.topic_id "
            f"AND s.start_seconds = m.start_seconds AND s.question_version = %s)"
        )
        params.append(QUESTION_VERSION)

    if sample is not None:
        draw = "md5(m.video_id || '|' || m.topic_id::text || '|' || %s::text)"
        params.insert(0, str(seed))  # the draw comes first in the statement
        order = "draw"
        row_limit = sample
    else:
        draw = "NULL::text"
        order = "n_mentions DESC, event_date DESC NULLS LAST, video_id, topic_id"
        row_limit = limit

    # c is put in order before any caption is read, so the LIMIT stops the reading. OFFSET 0 keeps Postgres from working
    # the captions and the words out again for every pattern.
    sql = f"""
        SELECT
            c.video_id,
            c.topic_id,
            c.start_seconds,
            c.end_seconds,
            c.n_mentions,
            c.matched_phrases,
            said.minute_text,
            c.topic_name,
            c.event_date
        FROM (
            SELECT
                m.video_id,
                m.topic_id,
                m.event_document_id,
                m.start_seconds,
                m.end_seconds,
                m.n_mentions,
                m.matched_phrases,
                m.minute_text,
                t.name AS topic_name,
                l.event_date,
                l.event_title,
                mo.title AS openpublica_title,
                {draw} AS draw
            FROM intermediate.int_topic_busiest_minute m
            INNER JOIN public.topic_transcript_link l
                ON l.video_id = m.video_id AND l.topic_id = m.topic_id
            INNER JOIN public.civicsearch_topic t
                ON t.topic_id = m.topic_id
            LEFT JOIN public.meeting_video_jurisdiction g
                ON g.video_id = m.video_id
            LEFT JOIN public.meeting_openpublica mo
                ON m.video_id LIKE 'openpublica:%%'
               AND mo.meeting_id = split_part(m.video_id, ':', 2)
            INNER JOIN public.jurisdictions j
                ON j.jurisdiction_id = CASE WHEN m.video_id LIKE 'openpublica:%%' THEN mo.jurisdiction_id ELSE g.jurisdiction_id END
            INNER JOIN public.meeting_body_type b
                ON b.video_id = m.video_id
            WHERE {" AND ".join(where)}
            ORDER BY {order}
        ) c
        CROSS JOIN LATERAL (
            -- single spaces, as Jev gets it: a caption ending in a space would hide "45  Oak Trail" from the address rules
            SELECT regexp_replace(coalesce(nullif(btrim(c.minute_text), ''), (
                -- the cue join of int_topic_busiest_minute: [start_seconds - 6, end_seconds]
                SELECT string_agg(e.value ->> 'text', ' ' ORDER BY e.n)
                FROM (
                    SELECT coalesce(
                        (SELECT d.segments FROM public.event_documents d WHERE d.event_document_id = c.event_document_id),
                        (SELECT s.segments FROM staging.stg_openpublica__transcript s
                         WHERE c.video_id LIKE 'openpublica:%%' AND s.meeting_id = split_part(c.video_id, ':', 2))
                    ) AS segments
                    OFFSET 0
                ) caption
                CROSS JOIN LATERAL jsonb_array_elements(
                    CASE WHEN jsonb_typeof(caption.segments) = 'array' THEN caption.segments ELSE '[]'::jsonb END
                ) WITH ORDINALITY AS e(value, n)
                WHERE (e.value ->> 'start')::numeric BETWEEN c.start_seconds - 6 AND c.end_seconds
            )), '\\s+', ' ', 'g') AS minute_text
            OFFSET 0
        ) said
        WHERE {" AND ".join(words_ok)}
        ORDER BY {order}
        LIMIT %s
    """
    params.append(row_limit)
    return sql, params


class PgStore:
    """Warehouse store for real runs. Tests pass a fake with the same four methods."""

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


def _database_url(explicit: str) -> str:
    from llm.typesafe.screen_transcripts import _database_url as resolve

    return resolve(explicit)


def resolve_minute_text(row: Mapping[str, Any]) -> str:
    return " ".join(str(row.get("minute_text") or "").split())


def ask(client: Any, row: Mapping[str, Any], state: str) -> dict[str, Any]:
    """One Jev call for one topic minute; returns the bronze row fields plus token count."""
    with llm_call_context(stage="jev_reel_minute_screen"):
        resp = client.system_one(state=state, questions=QUESTIONS)
    answer = resp.answers.get(QUESTION_KEY)
    return {
        "video_id": row["video_id"],
        "topic_id": int(row["topic_id"]),
        "start_seconds": row["start_seconds"],
        "question_version": QUESTION_VERSION,
        "about_topic_p": answer.noul if answer is not None else None,
        "model": resp.model or getattr(client, "model", None),
        "screened_at": datetime.now(UTC),
        "input_tokens": resp.input_tokens,
    }


def write_blind_sample(path: Path, items: Sequence[tuple[Mapping[str, Any], str]]) -> None:
    """Write blind-judging JSONL (never includes ``about_topic_p`` so judges cannot see Jev's score)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row, minute_text in items:
            record = {
                "video_id": row["video_id"],
                "topic_id": int(row["topic_id"]),
                "start_seconds": float(row["start_seconds"]),
                "end_seconds": float(row["end_seconds"]) if row.get("end_seconds") is not None else None,
                "topic_name": row.get("topic_name"),
                "n_mentions": row.get("n_mentions"),
                "matched_phrases": list(row.get("matched_phrases") or []),
                "minute_text": minute_text,
            }
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def evaluate_cutoff(
    judge_a: Mapping[str, bool],
    judge_b: Mapping[str, bool],
    scores: Mapping[str, float],
    *,
    min_precision: float = MIN_PASS_PRECISION,
    min_accepted: int = MIN_ACCEPTED,
) -> dict[str, Any] | None:
    """Pick the lowest probability cutoff in ``[0.50, 0.99]`` where both blind judges reach ``>= min_precision``.

    Returns ``None`` if no cutoff that keeps at least ``min_accepted`` checked minutes meets the precision bar from both
    judges (per #5743: nothing is added).
    Keys are caller-chosen item IDs shared across ``judge_a``, ``judge_b``, and ``scores``.
    """
    shared = [k for k in scores if k in judge_a and k in judge_b]
    if not shared:
        return None
    for pct in range(50, 100):
        cutoff = pct / 100.0
        kept = [k for k in shared if scores[k] >= cutoff]
        if len(kept) < min_accepted:
            continue
        prec_a = sum(1 for k in kept if judge_a[k]) / len(kept)
        prec_b = sum(1 for k in kept if judge_b[k]) / len(kept)
        if prec_a >= min_precision and prec_b >= min_precision:
            return {
                "cutoff": cutoff,
                "accepted": len(kept),
                "total": len(shared),
                "precision_a": round(prec_a, 4),
                "precision_b": round(prec_b, 4),
            }
    return None


def run_screen(
    args: argparse.Namespace,
    *,
    store: Store,
    client_factory: ClientFactory,
    rate: Mapping[str, float] | None,
) -> dict[str, Any]:
    """Select candidate 2-4 mention minutes, estimate spend, and (unless ``--dry-run``) screen with Jev."""
    sql, params = select_sql(
        since=args.since,
        limit=args.limit,
        sample=args.sample,
        seed=getattr(args, "seed", 42),
        table_exists=store.table_exists(),
    )
    raw_rows = store.fetch(sql, params)
    prepared: list[tuple[dict[str, Any], str, str]] = []
    for r in raw_rows:
        minute_text = resolve_minute_text(r)
        state = build_state(r.get("topic_name"), r.get("matched_phrases"), minute_text)
        if state:
            prepared.append((r, minute_text, state))

    est_tokens = sum(estimate_tokens(state) for _, _, state in prepared)
    est_cost = cost_usd(est_tokens, rate) if rate else None
    summary: dict[str, Any] = {
        "selected": len(prepared),
        "screened": 0,
        "failed": 0,
        "input_tokens": 0,
        "spent_usd": 0.0,
        "left": 0,
        "stopped_by_cap": False,
        "estimated_input_tokens": est_tokens,
        "estimated_cost_usd": est_cost,
        "question_version": QUESTION_VERSION,
    }
    cost_text = f"${est_cost:,.4f}" if est_cost is not None else "no price on file"
    logger.info(
        "{:,} topic minutes selected since {} (question {}); ~{:,} input tokens, about {}",
        len(prepared),
        args.since,
        QUESTION_VERSION,
        est_tokens,
        cost_text,
    )

    output_blind = getattr(args, "output_blind", "")
    if output_blind:
        write_blind_sample(Path(output_blind), [(r, mt) for r, mt, _ in prepared])
        logger.info("Wrote {:,} blind-judging items to {}", len(prepared), output_blind)

    if args.dry_run:
        logger.success("Dry run: nothing sent, nothing written.")
        return summary
    if rate is None:
        raise SystemExit("No sourced Jev price in llm/usage/prices.yaml: refusing to run without a cost bound")
    if not prepared:
        logger.success("Nothing to screen.")
        return summary

    store.ensure_table()
    workers = max(1, int(getattr(args, "workers", 1)))
    if workers == 1:
        _run_serial(prepared, args=args, store=store, client_factory=client_factory, rate=rate, summary=summary)
    else:
        _run_concurrent(
            prepared,
            workers=workers,
            args=args,
            store=store,
            client_factory=client_factory,
            rate=rate,
            summary=summary,
        )

    logger.success(
        "Screened {:,}, failed {:,}, {:,} input tokens, about ${:.4f}",
        summary["screened"],
        summary["failed"],
        summary["input_tokens"],
        summary["spent_usd"],
    )
    return summary


def _run_serial(
    prepared: Sequence[tuple[dict[str, Any], str, str]],
    *,
    args: argparse.Namespace,
    store: Store,
    client_factory: ClientFactory,
    rate: Mapping[str, float],
    summary: dict[str, Any],
) -> None:
    spent = 0.0
    with client_factory(args.model or None) as client:
        for i, (row, _, state) in enumerate(prepared):
            projected = cost_usd(estimate_tokens(state), rate)
            if spent + projected > args.max_usd:
                summary["left"] = len(prepared) - i
                summary["stopped_by_cap"] = True
                logger.warning("Stopping before the ${:.2f} cap: {:,} minutes left", args.max_usd, summary["left"])
                break
            try:
                out = ask(client, row, state)
            except JevError as exc:
                summary["failed"] += 1
                logger.warning("{} topic {}: {}", row["video_id"], row["topic_id"], exc)
                if exc.status_code in STOP_STATUSES:
                    summary["left"] = len(prepared) - i - 1
                    logger.error("Stopping cleanly: {}", exc)
                    break
                continue
            tokens = out.pop("input_tokens")
            tokens = tokens if tokens is not None else estimate_tokens(state)
            summary["input_tokens"] += tokens
            spent += cost_usd(tokens, rate)
            store.save(out)
            summary["screened"] += 1
    summary["spent_usd"] = spent


def _run_concurrent(
    prepared: Sequence[tuple[dict[str, Any], str, str]],
    *,
    workers: int,
    args: argparse.Namespace,
    store: Store,
    client_factory: ClientFactory,
    rate: Mapping[str, float],
    summary: dict[str, Any],
) -> None:
    stop_event = threading.Event()
    lock = threading.Lock()
    spent = 0.0
    in_flight = 0.0  # estimated spend of the calls out right now

    def _one(row: dict[str, Any], state: str) -> None:
        nonlocal spent, in_flight
        projected = cost_usd(estimate_tokens(state), rate)
        with lock:
            if stop_event.is_set():
                summary["left"] += 1
                return
            if spent + in_flight + projected > args.max_usd:
                stop_event.set()
                summary["left"] += 1
                summary["stopped_by_cap"] = True
                logger.warning("Stopping before the ${:.2f} cap", args.max_usd)
                return
            in_flight += projected
        cost = 0.0
        try:
            with client_factory(args.model or None) as client:
                out = ask(client, row, state)
            tokens = out.pop("input_tokens")
            tokens = tokens if tokens is not None else estimate_tokens(state)
            cost = cost_usd(tokens, rate)
            with lock:
                summary["input_tokens"] += tokens
            store.save(out)
            with lock:
                summary["screened"] += 1
        except JevError as exc:
            with lock:
                summary["failed"] += 1
                logger.warning("{} topic {}: {}", row["video_id"], row["topic_id"], exc)
                if exc.status_code in STOP_STATUSES:
                    stop_event.set()
                    logger.error("Stopping cleanly: {}", exc)
        except Exception:
            stop_event.set()  # an answer that can't be saved is money lost: pay for no more of them
            raise
        finally:
            with lock:
                in_flight -= projected
                spent += cost

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, row, state) for row, _, state in prepared]
        try:
            for fut in as_completed(futures):
                fut.result()
        except BaseException:
            stop_event.set()  # Ctrl-C too: the pool would otherwise pay for the whole queue before it lets go
            raise
    summary["spent_usd"] = spent


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Screen 2-4 mention Reels topic minutes with Jev (#5743).")
    p.add_argument("--dry-run", action="store_true", help="count and estimate cost; no client, no writes")
    p.add_argument("--limit", type=int, default=5000, help="max candidate minutes to select (best first)")
    p.add_argument("--max-usd", type=float, default=1.00, help="stop before a call that would pass this spend")
    p.add_argument("--since", default="2025-01-01", help="earliest meeting date (YYYY-MM-DD)")
    p.add_argument("--sample", type=int, default=None, help="draw N deterministic random minutes for a blind check")
    p.add_argument("--seed", type=int, default=42, help="seed for --sample")
    p.add_argument("--workers", type=int, default=1, help="concurrent Jev calls (default 1)")
    p.add_argument("--output-blind", default="", help="optional local JSONL path for blind judging (omits scores)")
    p.add_argument("--model", default="", help="optional Jev model override")
    p.add_argument("--dsn", "--database-url", dest="dsn", default="")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    store = PgStore(_database_url(args.dsn))

    def factory(model: str | None = None) -> JevClient:
        return JevClient(model=model)

    try:
        run_screen(args, store=store, client_factory=factory, rate=load_rate())
    except JevError as exc:
        logger.error("{}", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
