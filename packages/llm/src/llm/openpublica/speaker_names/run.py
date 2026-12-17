"""Name the voices in Open Publica's speaker-numbered transcripts, and save the names in bronze (#2968).

Steps, each safe to run again:

- ``submit``: the free rules read every meeting of each place; one Claude Haiku question per meeting covers the voices
  they leave unnamed. Sent at the half-price batch rate, recorded in ``bronze.bronze_openpublica_speaker_batch``.
- ``collect``: saves each finished batch's answers in ``bronze.bronze_openpublica_speaker_answer`` and logs the cost.
- ``import-answers``: loads answers saved as JSON lines by the first paid run, so they are never bought twice.
- ``load``: rules plus saved answers, through the code checks, into ``bronze.bronze_openpublica_speaker_name``.
  A name a later run no longer stands behind is kept with ``is_current = false``; nothing is removed.

Bronze keeps full names. Nothing here is served: a served model must shorten residents to "First L." (AGENTS.md).

Usage::

    python -m llm.openpublica.speaker_names.run submit --max-usd 1 --dry-run
    python -m llm.openpublica.speaker_names.run collect
    python -m llm.openpublica.speaker_names.run load
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from typing import Any

from loguru import logger

from llm.openpublica.rewrite import _connect, split_requests, usage_of
from llm.openpublica.speaker_names import prompt as ask
from llm.openpublica.speaker_names.choose import Name, choose
from llm.openpublica.speaker_names.rules import (
    RULE_VERSION,
    Lists,
    Meeting,
    Voices,
    build_lists,
    by_place,
    read_place,
)
from llm.openpublica.turns import merge_segments
from llm.usage.budget import check_budget
from llm.usage.calls import record_llm_call
from llm.usage.prices import load_prices, model_price

STAGE = "speaker_names"  # so LLM_BUDGET_USD_SPEAKER_NAMES applies
MEAN_OUTPUT_TOKENS = 2_700  # measured over 14,385 meetings, 2026-12-17
LONG_TURN_CHARS = 600
TRANSCRIPT_TABLE = "bronze.bronze_openpublica_transcript"
BATCH_TABLE = "bronze.bronze_openpublica_speaker_batch"
ANSWER_TABLE = "bronze.bronze_openpublica_speaker_answer"
NAME_TABLE = "bronze.bronze_openpublica_speaker_name"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {BATCH_TABLE} (
    batch_id        text PRIMARY KEY,
    prompt_version  text NOT NULL,
    model           text NOT NULL,
    meeting_ids     text[] NOT NULL,
    submitted_at    timestamptz NOT NULL DEFAULT now(),
    collected_at    timestamptz
);
CREATE TABLE IF NOT EXISTS {ANSWER_TABLE} (
    meeting_id      text NOT NULL REFERENCES {TRANSCRIPT_TABLE} (meeting_id),
    prompt_version  text NOT NULL,
    model           text NOT NULL,
    batch_id        text,
    status          text NOT NULL,
    answer          jsonb,
    input_tokens    integer,
    output_tokens   integer,
    answered_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, prompt_version)
);
CREATE TABLE IF NOT EXISTS {NAME_TABLE} (
    meeting_id      text NOT NULL REFERENCES {TRANSCRIPT_TABLE} (meeting_id),
    speaker_number  integer NOT NULL,
    first_name      text,
    last_name       text,
    speaker_role    text NOT NULL,
    name_basis      text NOT NULL,
    evidence_quote  text,
    name_source     text NOT NULL CHECK (name_source IN ('rule', 'model')),
    confidence      text NOT NULL,
    word_count      integer NOT NULL,
    rule_version    text NOT NULL,
    prompt_version  text,
    is_current      boolean NOT NULL DEFAULT true,
    named_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, speaker_number),
    CHECK (first_name IS NOT NULL OR last_name IS NOT NULL)
);
"""

ANSWER_SQL = f"""
INSERT INTO {ANSWER_TABLE} (meeting_id, prompt_version, model, batch_id, status, answer, input_tokens, output_tokens)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (meeting_id, prompt_version) DO UPDATE SET
    model = EXCLUDED.model, batch_id = EXCLUDED.batch_id, status = EXCLUDED.status, answer = EXCLUDED.answer,
    input_tokens = EXCLUDED.input_tokens, output_tokens = EXCLUDED.output_tokens, answered_at = now()
WHERE {ANSWER_TABLE}.status <> 'ok'
"""

NAME_SQL = f"""
INSERT INTO {NAME_TABLE} (meeting_id, speaker_number, first_name, last_name, speaker_role, name_basis, evidence_quote,
                          name_source, confidence, word_count, rule_version, prompt_version)
VALUES %s
ON CONFLICT (meeting_id, speaker_number) DO UPDATE SET
    first_name = EXCLUDED.first_name, last_name = EXCLUDED.last_name, speaker_role = EXCLUDED.speaker_role,
    name_basis = EXCLUDED.name_basis, evidence_quote = EXCLUDED.evidence_quote, name_source = EXCLUDED.name_source,
    confidence = EXCLUDED.confidence, word_count = EXCLUDED.word_count, rule_version = EXCLUDED.rule_version,
    prompt_version = EXCLUDED.prompt_version, is_current = true, named_at = now()
"""


def compact_turns(segments: Any) -> list[list[Any]]:
    """Open Publica's segments as ``[start, voice, words, text]``; a long turn keeps its head and tail only."""
    rows = []
    for seg in segments or []:
        if not isinstance(seg, dict):
            continue
        if isinstance(seg.get("speaker"), str):  # "SPEAKER_05" in some files, 5 in others
            digits = re.search(r"\d+", seg["speaker"])
            seg = {**seg, "speaker": int(digits.group()) if digits else None}
        rows.append(seg)
    out = []
    for t in merge_segments(rows):
        text = [t.text] if len(t.text) < LONG_TURN_CHARS else [t.text[:420], t.text[-170:]]
        out.append([t.start, t.speaker, len(t.text.split()), *text])
    return out


def load_lists(cur: Any) -> Lists:
    cur.execute(
        "SELECT full_name, title, jurisdiction, state_code FROM gold.contact_official WHERE full_name IS NOT NULL"
    )
    officials = cur.fetchall()
    cur.execute("SELECT meeting_id, speaker_name FROM bronze.bronze_openpublica_comment_speaker")
    summary = cur.fetchall()
    cur.execute(
        f"SELECT meeting_id, v.value ->> 'name' FROM {TRANSCRIPT_TABLE}, "
        "jsonb_each(CASE WHEN jsonb_typeof(speaker_names) = 'object' THEN speaker_names ELSE '{}' END) v "
        "WHERE jsonb_typeof(v.value) = 'object'"
    )
    return build_lists(officials, summary, cur.fetchall())


def labelled_places(cur: Any, meeting_ids: list[str] | None = None, new_only: bool = False) -> dict[str, list[str]]:
    """``{place: [meeting ids]}`` of every labelled meeting, for the places that have work to do.

    A place's other meetings come along: they say who its members are."""
    cur.execute(
        f"""
        SELECT m.government_id, array_agg(t.meeting_id ORDER BY t.meeting_id)
        FROM {TRANSCRIPT_TABLE} t JOIN gold.meeting_openpublica m USING (meeting_id)
        WHERE t.metadata ? 'diarization'
        GROUP BY m.government_id
        HAVING (%(ids)s::text[] IS NULL OR bool_or(t.meeting_id = ANY(%(ids)s::text[])))
           AND (NOT %(new)s OR bool_or(NOT EXISTS (
               SELECT 1 FROM {NAME_TABLE} n WHERE n.meeting_id = t.meeting_id)))
        ORDER BY 1
        """,
        {"ids": meeting_ids, "new": new_only},
    )
    return dict(cur.fetchall())


def fetch_meetings(cur: Any, ids: list[str], chunk: int = 50) -> Iterator[Meeting]:
    for a in range(0, len(ids), chunk):
        cur.execute(
            f"""
            SELECT m.meeting_id, m.government_id, m.jurisdiction_name, m.jurisdiction_type, m.state_code, m.title,
                   m.body_name, t.raw -> 'segments'
            FROM {TRANSCRIPT_TABLE} t JOIN gold.meeting_openpublica m USING (meeting_id)
            WHERE t.meeting_id = ANY(%s)
            """,
            [ids[a : a + chunk]],
        )
        for mid, gov, place, kind, state, title, body, segments in cur.fetchall():
            turns = compact_turns(segments)
            if turns:
                yield Meeting(
                    mid,
                    str(gov),
                    place or "",
                    kind or "",
                    state or "",
                    title or "",
                    body or "",
                    turns,
                )


def read_all(conn: Any, places: dict[str, list[str]], lists: Lists) -> Iterator[Voices]:
    with conn.cursor() as cur:
        for ids in places.values():
            for group in by_place(fetch_meetings(cur, ids)).values():
                yield from read_place(group, lists)


def request_for(v: Voices, model: str = ask.MODEL) -> dict[str, Any]:
    m = v.meeting
    text = ask.build_prompt(
        m.turns,
        v.ask,
        place=m.place,
        state_code=m.state_code,
        body=m.title,
        known=v.known,
        summary_names=v.summary_names,
    )
    return {
        "custom_id": m.meeting_id,
        "params": {
            "model": model,
            "max_tokens": ask.MAX_OUTPUT_TOKENS,
            "system": ask.SYSTEM,
            "output_config": {"effort": "low"},
            "messages": [{"role": "user", "content": text}],
        },
    }


def estimate_usd(request: dict[str, Any], rates: dict[str, float]) -> float:
    """About 4 characters a token in, the measured mean out, and a tenth on top."""
    chars = len(request["params"]["system"]) + len(request["params"]["messages"][0]["content"])
    usd = chars / 4 * rates["input_usd_per_1m"] + MEAN_OUTPUT_TOKENS * rates["output_usd_per_1m"]
    return 1.1 * usd / 1_000_000


def fit(requests: list[dict[str, Any]], max_usd: float, rates: dict[str, float]) -> tuple[list[dict[str, Any]], float]:
    """The requests that fit under ``max_usd``, in order, and what they should cost."""
    out: list[dict[str, Any]] = []
    total = 0.0
    for r in requests:
        usd = estimate_usd(r, rates)
        if total + usd > max_usd:
            break
        out.append(r)
        total += usd
    return out, total


def submit(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    rates = model_price(ask.MODEL, "batch", load_prices())
    if not rates:
        raise SystemExit(f"no batch price on file for {ask.MODEL}")
    conn = _connect(args.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            # Never pay twice: skip a meeting already answered, or waiting in a batch not yet collected.
            cur.execute(
                f"SELECT meeting_id FROM {ANSWER_TABLE} WHERE prompt_version = %(v)s AND status = 'ok' "
                f"UNION SELECT unnest(meeting_ids) FROM {BATCH_TABLE} "
                "WHERE prompt_version = %(v)s AND collected_at IS NULL",
                {"v": ask.PROMPT_VERSION},
            )
            done = {r[0] for r in cur.fetchall()}
            places = labelled_places(cur, args.meeting_id, new_only=not args.meeting_id)
            lists = load_lists(cur)
        want = set(args.meeting_id or [])
        requests = [
            request_for(v)
            for v in read_all(conn, places, lists)
            if v.ask and v.meeting.meeting_id not in done and (not want or v.meeting.meeting_id in want)
        ]
        picked, usd = fit(requests, args.max_usd, rates)
        summary: dict[str, Any] = {
            "to_ask": len(requests),
            "fit_the_cap": len(picked),
            "estimate_usd": round(usd, 2),
        }
        logger.info(
            "{:,} meetings to ask about; {:,} fit the cap, about {:.2f} USD",
            len(requests),
            len(picked),
            usd,
        )
        if args.dry_run or not picked:
            return summary
        decision = check_budget(model=ask.MODEL, stage=STAGE, estimate_usd=usd)
        if not decision.allowed:
            logger.warning("STOP: budget: {}", decision.reason)
            return {**summary, "stopped": decision.reason}
        if client is None:
            import anthropic

            client = anthropic.Anthropic(max_retries=6)
        summary["batch_ids"] = []
        for part in split_requests(picked):
            batch = client.messages.batches.create(requests=part)
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO {BATCH_TABLE} (batch_id, prompt_version, model, meeting_ids) VALUES (%s, %s, %s, %s)",
                    [
                        batch.id,
                        ask.PROMPT_VERSION,
                        ask.MODEL,
                        [r["custom_id"] for r in part],
                    ],
                )
            conn.commit()
            summary["batch_ids"].append(batch.id)
        logger.success("Sent {:,} meetings in {} batch(es)", len(picked), len(summary["batch_ids"]))
        return summary
    finally:
        conn.close()


def download(client: Any, batch_id: str, tries: int = 8, wait: Any = time.sleep) -> list[Any]:
    """Every result of an ended batch. The connection can drop part way (2026-12-17): start the download again."""
    for k in range(tries):
        try:
            return list(client.messages.batches.results(batch_id))
        except Exception as err:  # noqa: BLE001
            logger.warning(
                "Download of {} dropped ({}); trying again",
                batch_id,
                type(err).__name__,
            )
            wait(20 * (k + 1))
    raise RuntimeError(f"could not download {batch_id}; run collect again")


def answer_row(result: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "meeting_id": result.custom_id,
        "status": result.result.type,
        "answer": None,
        "input_tokens": None,
        "output_tokens": None,
    }
    if result.result.type == "succeeded":
        msg = result.result.message
        row |= {
            "input_tokens": msg.usage.input_tokens,
            "output_tokens": msg.usage.output_tokens,
        }
        row["answer"] = ask.parse_answer("".join(b.text for b in msg.content if b.type == "text"))
        row["status"] = "ok" if row["answer"] is not None else (msg.stop_reason or "not_json")
    return row


def _json(value: Any) -> str | None:
    return None if value is None else json.dumps(value)


def collect(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    conn = _connect(args.database_url)
    counts: Counter[str] = Counter()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            cur.execute(f"SELECT batch_id, prompt_version, model FROM {BATCH_TABLE} WHERE collected_at IS NULL")
            waiting = cur.fetchall()
        if waiting and client is None:
            import anthropic

            client = anthropic.Anthropic(max_retries=6)
        for batch_id, version, model in waiting:
            if client.messages.batches.retrieve(batch_id).processing_status != "ended":
                counts["batches still running"] += 1
                continue
            rows = [answer_row(r) for r in download(client, batch_id)]
            with conn.cursor() as cur:
                for r in rows:
                    tokens = [r["input_tokens"], r["output_tokens"]]
                    cur.execute(
                        ANSWER_SQL,
                        [
                            r["meeting_id"],
                            version,
                            model,
                            batch_id,
                            r["status"],
                            _json(r["answer"]),
                            *tokens,
                        ],
                    )
                cur.execute(
                    f"UPDATE {BATCH_TABLE} SET collected_at = now() WHERE batch_id = %s",
                    [batch_id],
                )
            conn.commit()
            for r in rows:  # after the commit, so a re-run never logs the same cost twice
                counts[r["status"]] += 1
                if r["input_tokens"] is not None:
                    ok = r["status"] == "ok"
                    record_llm_call(
                        provider="anthropic",
                        model=model,
                        usage=usage_of(r),
                        is_ok=ok,
                        error_type=None if ok else r["status"],
                        api_mode="batch",
                        stage=STAGE,
                        video_id=f"openpublica:{r['meeting_id']}",
                    )
        logger.success("Collected: {}", dict(counts))
        return dict(counts)
    finally:
        conn.close()


def import_answers(args: argparse.Namespace) -> dict[str, Any]:
    """Answers saved as ``{"id", "ans", "err", "batch"}`` lines. Their cost was logged when they were bought."""
    conn = _connect(args.database_url)
    counts: Counter[str] = Counter()
    try:
        with conn.cursor() as cur, open(args.file) as lines:
            cur.execute(CREATE_SQL)
            cur.execute(f"SELECT meeting_id FROM {TRANSCRIPT_TABLE}")
            held = {r[0] for r in cur.fetchall()}
            for line in lines:
                x = json.loads(line)
                if x["id"] not in held:
                    counts["unknown meeting"] += 1
                    continue
                answer = None if x["ans"] is None else ask.parse_answer(json.dumps(x["ans"]))
                status = "ok" if answer is not None else (x.get("err") or "failed")
                cur.execute(
                    ANSWER_SQL,
                    [
                        x["id"],
                        ask.PROMPT_VERSION,
                        ask.MODEL,
                        x.get("batch"),
                        status,
                        _json(answer),
                        None,
                        None,
                    ],
                )
                counts[status] += 1
        conn.commit()
        logger.success("Imported: {}", dict(counts))
        return dict(counts)
    finally:
        conn.close()


def name_row(meeting_id: str, n: Name, words: int) -> tuple[Any, ...]:
    version = ask.PROMPT_VERSION if n.source == "model" else None
    quote = n.quote[:300] or None
    return (
        meeting_id,
        n.speaker,
        n.first,
        n.last,
        n.role,
        n.basis,
        quote,
        n.source,
        n.sure,
        words,
        RULE_VERSION,
        version,
    )


def load(args: argparse.Namespace) -> dict[str, Any]:
    from psycopg2.extras import execute_values

    conn, reader = _connect(args.database_url), _connect(args.database_url)
    counts: Counter[str] = Counter()
    refused: Counter[str] = Counter()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            cur.execute(
                f"SELECT meeting_id, answer FROM {ANSWER_TABLE} WHERE prompt_version = %s AND status = 'ok'",
                [ask.PROMPT_VERSION],
            )
            answers = dict(cur.fetchall())
            places = labelled_places(cur, args.meeting_id, new_only=args.new_only)
            lists = load_lists(cur)
        conn.commit()
        want = set(args.meeting_id or [])
        for v in read_all(reader, places, lists):
            m = v.meeting
            if want and m.meeting_id not in want:
                continue
            counts["meetings"] += 1
            named: dict[int, Name] = {}
            if m.is_school:
                counts["school meetings, nobody named"] += 1
            else:
                named, no = choose(
                    m.turns,
                    v.words,
                    v.rules,
                    answers.get(m.meeting_id, []),
                    v.minors,
                    lists.pairs(m),
                    lists.firsts,
                )
                refused.update(no)
            counts["named"] += len(named)
            with conn.cursor() as cur:
                # Names this run doesn't stand behind stay in the table, marked as not current.
                cur.execute(
                    f"UPDATE {NAME_TABLE} SET is_current = false, named_at = now() "
                    "WHERE meeting_id = %s AND is_current AND NOT speaker_number = ANY(%s)",
                    [m.meeting_id, list(named)],
                )
                if named:
                    execute_values(
                        cur,
                        NAME_SQL,
                        [name_row(m.meeting_id, n, v.words[s]) for s, n in named.items()],
                    )
            conn.commit()
            if counts["meetings"] % 1000 == 0:
                logger.info("{}", dict(counts))
        logger.success("Loaded {}; refused {}", dict(counts), dict(refused))
        return {**counts, "refused": dict(refused)}
    finally:
        conn.close()
        reader.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("submit", help="ask Claude Haiku about the voices the rules leave unnamed")
    s.add_argument("--max-usd", type=float, required=True, help="the most this run may cost")
    s.add_argument(
        "--dry-run",
        action="store_true",
        help="count and price the questions; send nothing",
    )
    sub.add_parser("collect", help="save the answers of every finished batch")
    i = sub.add_parser("import-answers", help="load answers saved as JSON lines")
    i.add_argument("--file", required=True)
    n = sub.add_parser("load", help="write the names")
    n.add_argument(
        "--new-only",
        action="store_true",
        help="only places with a meeting that has no names yet",
    )
    for p in (s, n):
        p.add_argument("--meeting-id", action="append", help="only these meetings (repeatable)")
    for p in sub.choices.values():
        p.add_argument("--database-url", default="")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    step = {
        "submit": submit,
        "collect": collect,
        "import-answers": import_answers,
        "load": load,
    }[args.command]
    print(json.dumps(step(args), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
