"""Organizations and outside leaders a meeting talks about, saved in bronze (#4321).

Steps, each safe to run again:

- ``submit``: picks the lines that may name someone (free) and sends them to Claude Haiku at the half-price batch rate.
- ``collect``: saves each finished batch's answers and logs the cost.
- ``import-answers``: loads answers saved as JSON lines by the first paid run, so they are never bought twice.
- ``load``: saved answers through the code checks, then the free sweep for organizations named in other meetings, into
  ``bronze.bronze_meeting_reference``. A row a later run no longer stands behind is kept with ``is_current = false``.

Bronze keeps full names. Nothing here is served: a served model shortens everyone but officials to "First L.".

Usage::

    python -m llm.mentions.referenced.run submit --max-usd 1 --meeting-file ids.json --dry-run
    python -m llm.mentions.referenced.run collect
    python -m llm.mentions.referenced.run load
"""

from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from llm.mentions.referenced import officials
from llm.mentions.referenced import prompt as ask
from llm.mentions.referenced.check import Reference, check
from llm.mentions.referenced.lines import Line, parts, pick, to_lines
from llm.mentions.referenced.sweep import Known, sweep
from llm.openpublica.rewrite import _connect, split_requests, usage_of
from llm.usage.budget import check_budget
from llm.usage.calls import record_llm_call
from llm.usage.prices import load_prices, model_price

MODEL = "claude-haiku-5-5"
STAGE = "meeting_references"  # so LLM_BUDGET_USD_MEETING_REFERENCES applies
MAX_OUTPUT_TOKENS = 6_000
MEAN_OUTPUT_TOKENS = 920  # measured over 19,738 questions, 2026-12-17
OWN_NAMES = 25
KEY = "openpublica:"
TRANSCRIPTS = "bronze.bronze_openpublica_transcript"
BATCHES = "bronze.bronze_meeting_reference_batch"
ANSWERS = "bronze.bronze_meeting_reference_answer"
REFERENCES = "bronze.bronze_meeting_reference"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {BATCHES} (
    batch_id        text PRIMARY KEY,
    prompt_version  text NOT NULL,
    model           text NOT NULL,
    request_ids     text[] NOT NULL,
    submitted_at    timestamptz NOT NULL DEFAULT now(),
    collected_at    timestamptz
);
CREATE TABLE IF NOT EXISTS {ANSWERS} (
    meeting_id      text NOT NULL REFERENCES {TRANSCRIPTS} (meeting_id),
    part            integer NOT NULL,
    prompt_version  text NOT NULL,
    model           text NOT NULL,
    batch_id        text,
    status          text NOT NULL,
    answer          jsonb,
    input_tokens    integer,
    output_tokens   integer,
    answered_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, part, prompt_version)
);
CREATE TABLE IF NOT EXISTS {REFERENCES} (
    meeting_key         text NOT NULL,
    reference_kind      text NOT NULL CHECK (reference_kind IN ('organization', 'political_leader', 'business_leader')),
    reference_norm      text NOT NULL,
    heard_name          text NOT NULL,
    name                text NOT NULL,
    type_code           text,
    title               text,
    organization_name   text,
    meeting_role        text NOT NULL,
    quote               text NOT NULL,
    start_seconds       integer NOT NULL,
    reference_source    text NOT NULL CHECK (reference_source IN ('model', 'sweep')),
    confidence          text NOT NULL,
    prompt_version      text NOT NULL,
    is_current          boolean NOT NULL DEFAULT true,
    loaded_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_key, reference_kind, reference_norm)
);
"""

ANSWER_SQL = f"""
INSERT INTO {ANSWERS} (meeting_id, part, prompt_version, model, batch_id, status, answer, input_tokens, output_tokens)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (meeting_id, part, prompt_version) DO UPDATE SET
    model = EXCLUDED.model, batch_id = EXCLUDED.batch_id, status = EXCLUDED.status, answer = EXCLUDED.answer,
    input_tokens = EXCLUDED.input_tokens, output_tokens = EXCLUDED.output_tokens, answered_at = now()
WHERE {ANSWERS}.status <> 'ok'
"""

REFERENCE_SQL = f"""
INSERT INTO {REFERENCES} (meeting_key, reference_kind, reference_norm, heard_name, name, type_code, title,
                          organization_name, meeting_role, quote, start_seconds, reference_source, confidence,
                          prompt_version)
VALUES %s
ON CONFLICT (meeting_key, reference_kind, reference_norm) DO UPDATE SET
    heard_name = EXCLUDED.heard_name, name = EXCLUDED.name, type_code = EXCLUDED.type_code, title = EXCLUDED.title,
    organization_name = EXCLUDED.organization_name, meeting_role = EXCLUDED.meeting_role, quote = EXCLUDED.quote,
    start_seconds = EXCLUDED.start_seconds, reference_source = EXCLUDED.reference_source,
    confidence = EXCLUDED.confidence, prompt_version = EXCLUDED.prompt_version, is_current = true, loaded_at = now()
"""


@dataclass(frozen=True)
class Meeting:
    meeting_id: str
    place: str
    state: str
    title: str
    lines: list[Line]


@dataclass
class Lists:
    """The public lists a name is checked against."""

    own: dict[tuple[str, str], list[tuple[str, str]]]  # (place key, state) -> its own officials and their titles
    politicians: dict[str, list[officials.Official]]  # by state
    mayors: dict[str, dict[str, str]]  # state -> place key -> mayor

    def own_people(self, m: Meeting) -> list[tuple[str, str]]:
        return self.own.get((officials.place_key(m.place), m.state), [])[:OWN_NAMES]


def load_lists(database_url: str) -> Lists:
    from psycopg2.extras import RealDictCursor

    own: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    mayors: dict[str, dict[str, str]] = defaultdict(dict)
    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT full_name, title, jurisdiction, state_code FROM gold.contact_official "
                "WHERE jurisdiction IS NOT NULL ORDER BY is_current DESC, id"
            )
            for name, title, place, state in cur.fetchall():
                own[(officials.place_key(place), state)].append((name, title.lower()))
                if title.strip().lower() == "mayor":
                    mayors[state].setdefault(officials.place_key(place), name)
        dsn = conn.get_dsn_parameters() | {"password": conn.info.password}
    finally:
        conn.close()
    import psycopg2

    people = psycopg2.connect(**{k: dsn[k] for k in ("host", "port", "user", "password")}, dbname="openstates")
    try:
        with people.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(officials.QUERY)
            politicians = officials.from_rows(dict(r) for r in cur.fetchall())
    finally:
        people.close()
    return Lists(dict(own), politicians, dict(mayors))


def fetch_meetings(cur: Any, ids: list[str], chunk: int = 40) -> Iterator[Meeting]:
    for a in range(0, len(ids), chunk):
        cur.execute(
            f"""
            SELECT m.meeting_id, m.jurisdiction_name, m.state_code, m.title, t.raw -> 'segments'
            FROM {TRANSCRIPTS} t JOIN gold.meeting_openpublica m USING (meeting_id)
            WHERE t.meeting_id = ANY(%s) AND m.state_code IS NOT NULL
            """,
            [ids[a : a + chunk]],
        )
        for mid, place, state, title, segments in cur.fetchall():
            yield Meeting(mid, place or "", state, title or "", to_lines(segments))


def lines_to_send(m: Meeting, lists: Lists) -> list[Line]:
    return pick(m.lines, skip=[n.split()[-1] for n, _ in lists.own_people(m) if n.split()])


def requests_for(m: Meeting, lists: Lists) -> list[dict[str, Any]]:
    """One request for each part of a meeting's picked lines; the id is ``<meeting>_<part>``."""
    own = lists.own_people(m)
    picked = lines_to_send(m, lists)
    names = [f"{n} ({t})" if t else n for n, t in own]
    return [
        {
            "custom_id": f"{m.meeting_id}_{z}",
            "params": {
                "model": MODEL,
                "max_tokens": MAX_OUTPUT_TOKENS,
                "system": ask.SYSTEM,
                "thinking": {"type": "disabled"},
                "messages": [{"role": "user", "content": ask.question(m.place, m.state, m.title, part, names)}],
            },
        }
        for z, part in enumerate(parts(picked) if picked else [])
    ]


def estimate_usd(request: dict[str, Any], rates: dict[str, float]) -> float:
    """About 4 characters a token in, the measured mean out, and a tenth on top."""
    chars = len(request["params"]["system"]) + len(request["params"]["messages"][0]["content"])
    usd = chars / 4 * rates["input_usd_per_1m"] + MEAN_OUTPUT_TOKENS * rates["output_usd_per_1m"]
    return 1.1 * usd / 1_000_000


def fit(groups: list[list[dict[str, Any]]], max_usd: float, rates: dict[str, float]) -> tuple[list[dict[str, Any]], float]:
    """Whole meetings, in order, while they fit under ``max_usd``; and what they should cost."""
    out: list[dict[str, Any]] = []
    total = 0.0
    for group in groups:
        usd = sum(estimate_usd(r, rates) for r in group)
        if total + usd > max_usd:
            break
        out += group
        total += usd
    return out, total


def split_id(request_id: str) -> tuple[str, int]:
    meeting, _, part = request_id.rpartition("_")
    return meeting, int(part)


def _client() -> Any:
    import anthropic

    return anthropic.Anthropic(max_retries=6)


def submit(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    rates = model_price(MODEL, "batch", load_prices())
    if not rates:
        raise SystemExit(f"no batch price on file for {MODEL}")
    ids = list(dict.fromkeys([*(args.meeting_id or []), *(json.loads(Path(args.meeting_file).read_text()) if args.meeting_file else [])]))
    if not ids:
        raise SystemExit("name the meetings: --meeting-id or --meeting-file")
    lists = load_lists(args.database_url)
    conn = _connect(args.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            # Never pay twice: skip a meeting already answered, or waiting in a batch not yet collected.
            cur.execute(
                f"SELECT meeting_id || '_' || part FROM {ANSWERS} WHERE prompt_version = %(v)s AND status = 'ok' "
                f"UNION SELECT unnest(request_ids) FROM {BATCHES} WHERE prompt_version = %(v)s AND collected_at IS NULL",
                {"v": ask.PROMPT_VERSION},
            )
            done = {r[0] for r in cur.fetchall()}
            groups = [[r for r in requests_for(m, lists) if r["custom_id"] not in done] for m in fetch_meetings(cur, ids)]
        groups = [g for g in groups if g]
        picked, usd = fit(groups, args.max_usd, rates)
        summary: dict[str, Any] = {"meetings_to_ask": len(groups), "questions_that_fit": len(picked), "estimate_usd": round(usd, 2)}
        logger.info("{}", summary)
        if args.dry_run or not picked:
            return summary
        decision = check_budget(model=MODEL, stage=STAGE, estimate_usd=usd)
        if not decision.allowed:
            logger.warning("STOP: budget: {}", decision.reason)
            return {**summary, "stopped": decision.reason}
        client = client or _client()
        summary["batch_ids"] = []
        for part in split_requests(picked):
            batch = client.messages.batches.create(requests=part)
            with conn.cursor() as cur:
                cur.execute(
                    f"INSERT INTO {BATCHES} (batch_id, prompt_version, model, request_ids) VALUES (%s, %s, %s, %s)",
                    [batch.id, ask.PROMPT_VERSION, MODEL, [r["custom_id"] for r in part]],
                )
            conn.commit()
            summary["batch_ids"].append(batch.id)
        logger.success("Sent {:,} questions in {} batch(es)", len(picked), len(summary["batch_ids"]))
        return summary
    finally:
        conn.close()


def download(client: Any, batch_id: str, tries: int = 8, wait: Any = time.sleep) -> list[Any]:
    """Every result of an ended batch. The connection can drop part way: start the download again."""
    for k in range(tries):
        try:
            return list(client.messages.batches.results(batch_id))
        except Exception as err:  # noqa: BLE001
            logger.warning("Download of {} dropped ({}); trying again", batch_id, type(err).__name__)
            wait(20 * (k + 1))
    raise RuntimeError(f"could not download {batch_id}; run collect again")


def answer_row(result: Any) -> dict[str, Any]:
    meeting, part = split_id(result.custom_id)
    row: dict[str, Any] = {"meeting_id": meeting, "part": part, "status": result.result.type, "answer": None,
                           "input_tokens": None, "output_tokens": None}  # fmt: skip
    if result.result.type == "succeeded":
        msg = result.result.message
        row |= {"input_tokens": msg.usage.input_tokens, "output_tokens": msg.usage.output_tokens}
        row["answer"] = ask.parse_answer("".join(b.text for b in msg.content if b.type == "text"))
        row["status"] = "ok" if row["answer"] is not None else (msg.stop_reason or "not_json")
    return row


def save_answer(cur: Any, row: dict[str, Any], version: str, model: str, batch_id: str | None) -> None:
    answer = None if row["answer"] is None else json.dumps(row["answer"])
    cur.execute(ANSWER_SQL, [row["meeting_id"], row["part"], version, model, batch_id, row["status"], answer,
                             row.get("input_tokens"), row.get("output_tokens")])  # fmt: skip


def collect(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    conn = _connect(args.database_url)
    counts: Counter[str] = Counter()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            cur.execute(f"SELECT batch_id, prompt_version, model FROM {BATCHES} WHERE collected_at IS NULL")
            waiting = cur.fetchall()
        for batch_id, version, model in waiting:
            client = client or _client()
            if client.messages.batches.retrieve(batch_id).processing_status != "ended":
                counts["batches still running"] += 1
                continue
            rows = [answer_row(r) for r in download(client, batch_id)]
            with conn.cursor() as cur:
                for r in rows:
                    save_answer(cur, r, version, model, batch_id)
                cur.execute(f"UPDATE {BATCHES} SET collected_at = now() WHERE batch_id = %s", [batch_id])
            conn.commit()
            for r in rows:  # after the commit, so a re-run never logs the same cost twice
                counts[r["status"]] += 1
                if r["input_tokens"] is not None:
                    ok = r["status"] == "ok"
                    record_llm_call(provider="anthropic", model=model, usage=usage_of(r), is_ok=ok,
                                    error_type=None if ok else r["status"], api_mode="batch", stage=STAGE,
                                    video_id=KEY + r["meeting_id"])  # fmt: skip
        logger.success("Collected: {}", dict(counts))
        return dict(counts)
    finally:
        conn.close()


def import_answers(args: argparse.Namespace) -> dict[str, Any]:
    """Answers saved as ``{"id", "ans", "err", "batch", "version"}`` lines. Their cost was logged when they were bought."""
    conn = _connect(args.database_url)
    counts: Counter[str] = Counter()
    try:
        with conn.cursor() as cur, open(args.file) as saved:
            cur.execute(CREATE_SQL)
            cur.execute(f"SELECT meeting_id FROM {TRANSCRIPTS}")
            held = {r[0] for r in cur.fetchall()}
            for text in saved:
                x = json.loads(text)
                meeting, part = split_id(x["id"])
                if meeting not in held:
                    counts["unknown meeting"] += 1
                    continue
                status = "ok" if x["ans"] is not None else (x.get("err") or "failed")
                row = {"meeting_id": meeting, "part": part, "status": status, "answer": x["ans"]}
                save_answer(cur, row, x.get("version") or ask.PROMPT_VERSION, MODEL, x.get("batch"))
                counts[status] += 1
        conn.commit()
        logger.success("Imported: {}", dict(counts))
        return dict(counts)
    finally:
        conn.close()


def reference_row(meeting_id: str, r: Reference, version: str) -> tuple[Any, ...]:
    swept = r.sure == "known"
    return (KEY + meeting_id, r.kind, r.norm, r.heard, r.name, r.type_code, r.title, r.organization, r.role, r.quote,
            r.start, "sweep" if swept else "model", "high" if swept else r.sure, version)  # fmt: skip


def load(args: argparse.Namespace) -> dict[str, Any]:
    """Every answered meeting is checked first: the sweep needs to know what the others named."""
    from psycopg2.extras import execute_values

    lists = load_lists(args.database_url)
    conn, reader = _connect(args.database_url), _connect(args.database_url)
    counts: Counter[str] = Counter()
    refused: Counter[str] = Counter()
    answers: dict[str, list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    kept: dict[str, dict[tuple[str, str], Reference]] = {}
    states: dict[str, str] = {}
    sent: dict[str, list[Line]] = {}
    places: dict[str, str] = {}
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            # The newest question's answer for each meeting.
            cur.execute(
                f"SELECT meeting_id, prompt_version, answer FROM {ANSWERS} WHERE status = 'ok' "
                f"ORDER BY meeting_id, prompt_version DESC, part"
            )
            for mid, version, answer in cur:
                if not answers[mid] or answers[mid][0][0] == version:
                    answers[mid].append((version, answer))
        conn.commit()
        with reader.cursor() as cur:
            for m in fetch_meetings(cur, list(answers)):
                refs: dict[tuple[str, str], Reference] = {}
                for _, answer in answers[m.meeting_id]:
                    good, no = check(answer, m.lines, [n for n, _ in lists.own_people(m)], m.place,
                                     lists.politicians.get(m.state, []), lists.mayors.get(m.state, {}))  # fmt: skip
                    refused.update(no)
                    for r in good:
                        refs.setdefault((r.kind, r.norm), r)
                kept[m.meeting_id], states[m.meeting_id], places[m.meeting_id] = refs, m.state, m.place
                sent[m.meeting_id] = lines_to_send(m, lists)
                if len(kept) % 1000 == 0:
                    logger.info("checked {:,} meetings", len(kept))
            known = Known(
                (r.heard, r.name, r.type_code or "", states[mid], mid)
                for mid, refs in kept.items()
                for r in refs.values()
                if r.kind == "organization"
            )
            for mid, refs in kept.items():
                listed = [norm for kind, norm in refs if kind == "organization"]
                known.shown(sent.pop(mid), states[mid], places[mid], listed, mid)
            known.keep_listed()
            logger.info("{:,} phrases name one organization", len(known.phrases))
            for m in fetch_meetings(cur, list(kept)):
                refs = kept[m.meeting_id]
                have = [norm for kind, norm in refs if kind == "organization"]
                found = sweep(m.lines, known, m.state, m.place, have)
                rows = [*refs.values(), *found]
                counts.update(r.kind for r in rows)
                counts["found by the sweep"] += len(found)
                counts["meetings"] += 1
                version = answers[m.meeting_id][0][0]
                with conn.cursor() as out:
                    out.execute(
                        f"UPDATE {REFERENCES} SET is_current = false, loaded_at = now() WHERE meeting_key = %s AND is_current "
                        "AND NOT (reference_kind || '|' || reference_norm) = ANY(%s)",
                        [KEY + m.meeting_id, [f"{r.kind}|{r.norm}" for r in rows]],
                    )
                    if rows:
                        execute_values(out, REFERENCE_SQL, [reference_row(m.meeting_id, r, version) for r in rows])
                conn.commit()
                if counts["meetings"] % 1000 == 0:
                    logger.info("{}", dict(counts))
        logger.success("Loaded {}; refused {}", dict(counts), dict(refused))
        return {**counts, "refused": dict(refused)}
    finally:
        conn.close()
        reader.close()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("submit", help="ask Claude Haiku who and what the meetings mention")
    s.add_argument("--max-usd", type=float, required=True, help="the most this run may cost")
    s.add_argument("--meeting-id", action="append", help="repeatable")
    s.add_argument("--meeting-file", help="a JSON list of meeting ids, the ones that matter most first")
    s.add_argument("--dry-run", action="store_true", help="count and price the questions; send nothing")
    sub.add_parser("collect", help="save the answers of every finished batch")
    i = sub.add_parser("import-answers", help="load answers saved as JSON lines")
    i.add_argument("--file", required=True)
    sub.add_parser("load", help="check the answers and write the references")
    for p in sub.choices.values():
        p.add_argument("--database-url", default="")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    step = {"submit": submit, "collect": collect, "import-answers": import_answers, "load": load}[args.command]
    print(json.dumps(step(args), indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
