"""Places, organizations and leaders a meeting talks about, saved in bronze (#4321, #5463).

One question per meeting, over every transcript in ``gold.event_documents`` (YouTube, LocalView, meeting platforms, Open
Publica). Steps, each safe to run again:

- ``submit``: picks the lines that may name someone or somewhere (free; all-lowercase transcripts go whole) and sends
  them to Claude Haiku at the half-price batch rate.
- ``collect``: turns every private home into a census tract in memory and drops its address, then saves the answers and
  logs the cost.
- ``import-answers``: loads answers saved as JSON lines by the first paid run, so they are never bought twice.
- ``load``: saved answers through the code checks into ``bronze.bronze_meeting_reference`` and
  ``bronze.bronze_meeting_place``. ``--new`` loads only answers not loaded yet and skips the free sweep, which needs
  every meeting at once. A row a later run no longer stands behind is kept with ``is_current = false``.

Bronze keeps full names. A home's address is never written down: not in a table, a cache or a log.

Usage::

    python -m llm.mentions.referenced.run submit --max-usd 1 --meeting-file keys.json --dry-run
    python -m llm.mentions.referenced.run collect
    python -m llm.mentions.referenced.run load --new

A meeting key is ``event_documents.video_id``; a bare Open Publica meeting id is read as ``openpublica:<id>``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from loguru import logger

from llm.mentions.referenced import officials, places
from llm.mentions.referenced import prompt as ask
from llm.mentions.referenced.check import Reference, check
from llm.mentions.referenced.lines import Line, from_text, is_lowercase, parts, pick, to_lines
from llm.mentions.referenced.sweep import Known, sweep
from llm.openpublica.rewrite import _connect, split_requests, usage_of
from llm.usage.budget import check_budget
from llm.usage.calls import record_llm_call
from llm.usage.prices import load_prices, model_price

MODEL = "claude-haiku-5-5"
STAGE = "meeting_references"  # so LLM_BUDGET_USD_MEETING_REFERENCES applies
MAX_OUTPUT_TOKENS = 6_000
MEAN_OUTPUT_TOKENS = 1_300  # 920 measured before places (2026-12-17); measured again by the #5463 pilot
OWN_NAMES = 25
CENSUS_AT_ONCE = 1_000
KEY = "openpublica:"
TRANSCRIPTS = "gold.event_documents"
OPENPUBLICA = "bronze.bronze_openpublica_transcript"
BLOCK_GROUPS = "bronze.bronze_census_block_group"
BATCHES = "bronze.bronze_meeting_reference_batch"
ANSWERS = "bronze.bronze_meeting_reference_answer"
REFERENCES = "bronze.bronze_meeting_reference"
PLACES = "bronze.bronze_meeting_place"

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
    meeting_id      text NOT NULL,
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
CREATE TABLE IF NOT EXISTS {PLACES} (
    meeting_key         text NOT NULL,
    place_norm          text NOT NULL,
    place_name          text,
    heard_name          text,
    place_type          text NOT NULL,
    is_private_home     boolean NOT NULL,
    tract_geoid         text,
    item_label          text,
    event_decision_id   text,
    quote               text,
    start_seconds       integer,
    geocode_query       text,
    street_address      text,
    geocode_city        text,
    state_code          text NOT NULL,
    prompt_version      text NOT NULL,
    is_current          boolean NOT NULL DEFAULT true,
    loaded_at           timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_key, place_norm),
    CHECK (NOT is_private_home OR (place_name IS NULL AND heard_name IS NULL AND geocode_query IS NULL AND street_address IS NULL))
);
DO $$
BEGIN
    -- #5463: a home's line says the resident's name and address, so a home keeps no quote and no start second.
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'bronze_meeting_place_home_unquoted') THEN
        UPDATE {PLACES} SET quote = NULL, start_seconds = NULL WHERE is_private_home;
        ALTER TABLE {PLACES} ADD CONSTRAINT bronze_meeting_place_home_unquoted
            CHECK (NOT is_private_home OR (quote IS NULL AND start_seconds IS NULL));
    END IF;
END $$;
ALTER TABLE {BATCHES} ADD COLUMN IF NOT EXISTS keys jsonb, ADD COLUMN IF NOT EXISTS estimate_usd numeric;
DO $$
DECLARE fk text;
BEGIN
    -- #5463: answers cover every transcript, keyed as event_documents is. Runs once, while the old foreign key exists.
    SELECT conname INTO fk FROM pg_constraint WHERE conrelid = '{ANSWERS}'::regclass AND contype = 'f';
    IF fk IS NOT NULL THEN
        EXECUTE format('ALTER TABLE {ANSWERS} DROP CONSTRAINT %I', fk);
        ALTER TABLE {ANSWERS} ADD COLUMN IF NOT EXISTS loaded_at timestamptz;
        UPDATE {ANSWERS} SET meeting_id = 'openpublica:' || meeting_id, loaded_at = answered_at;
    ELSE
        ALTER TABLE {ANSWERS} ADD COLUMN IF NOT EXISTS loaded_at timestamptz;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conrelid = '{REFERENCES}'::regclass
                   AND pg_get_constraintdef(oid) LIKE '%official%') THEN
        ALTER TABLE {REFERENCES} DROP CONSTRAINT IF EXISTS bronze_meeting_reference_reference_kind_check;
        ALTER TABLE {REFERENCES} ADD CONSTRAINT bronze_meeting_reference_reference_kind_check
            CHECK (reference_kind IN ('organization', 'political_leader', 'business_leader', 'official'));
        ALTER TABLE {REFERENCES} ALTER COLUMN quote DROP NOT NULL, ALTER COLUMN start_seconds DROP NOT NULL;
    END IF;
END $$;
CREATE INDEX IF NOT EXISTS bronze_census_block_group_geom_idx ON {BLOCK_GROUPS} USING gist (geom);
"""

ANSWER_SQL = f"""
INSERT INTO {ANSWERS} (meeting_id, part, prompt_version, model, batch_id, status, answer, input_tokens, output_tokens)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (meeting_id, part, prompt_version) DO UPDATE SET
    model = EXCLUDED.model, batch_id = EXCLUDED.batch_id, status = EXCLUDED.status, answer = EXCLUDED.answer,
    input_tokens = EXCLUDED.input_tokens, output_tokens = EXCLUDED.output_tokens, answered_at = now()
WHERE {ANSWERS}.status <> 'ok'
"""

PLACE_SQL = f"""
INSERT INTO {PLACES} (meeting_key, place_norm, place_name, heard_name, place_type, is_private_home, tract_geoid,
                      item_label, event_decision_id, quote, start_seconds, geocode_query, street_address, geocode_city,
                      state_code, prompt_version)
VALUES %s
ON CONFLICT (meeting_key, place_norm) DO UPDATE SET
    place_name = EXCLUDED.place_name, heard_name = EXCLUDED.heard_name, place_type = EXCLUDED.place_type,
    is_private_home = EXCLUDED.is_private_home, tract_geoid = EXCLUDED.tract_geoid, item_label = EXCLUDED.item_label,
    event_decision_id = EXCLUDED.event_decision_id, quote = EXCLUDED.quote, start_seconds = EXCLUDED.start_seconds,
    geocode_query = EXCLUDED.geocode_query, street_address = EXCLUDED.street_address,
    geocode_city = EXCLUDED.geocode_city, state_code = EXCLUDED.state_code, prompt_version = EXCLUDED.prompt_version,
    is_current = true, loaded_at = now()
"""

TRACT_SQL = f"""
SELECT left(geoid, 11) FROM {BLOCK_GROUPS}
WHERE ST_Contains(geom, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
ORDER BY vintage DESC LIMIT 1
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
    key: str
    place: str
    state: str
    title: str
    lines: list[Line]
    lowercase: bool = False
    decisions: tuple[tuple[str, str], ...] = ()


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


def as_key(meeting: str) -> str:
    return KEY + meeting if re.fullmatch(r"[0-9a-f]{24}", meeting) else meeting


def fetch_meetings(cur: Any, keys: list[str], chunk: int = 40) -> Iterator[Meeting]:
    """The transcripts, from the served transcript table, which already leaves out junk channels and second copies."""
    for a in range(0, len(keys), chunk):
        some = keys[a : a + chunk]
        cur.execute(
            "SELECT m.video_id, d.event_decision_id, d.headline FROM gold.event_meeting m "
            "JOIN gold.event_decision d ON d.c1_event_id = m.c1_event_id "
            "WHERE m.video_id = ANY(%s) AND d.headline <> '' ORDER BY 1, 2",
            [some],
        )
        decisions: dict[str, dict[str, str]] = defaultdict(dict)
        for key_, decision_id, headline in cur.fetchall():
            decisions[key_][decision_id] = headline
        op = [k.removeprefix(KEY) for k in some if k.startswith(KEY)]
        cur.execute(f"SELECT meeting_id, raw -> 'segments' FROM {OPENPUBLICA} WHERE meeting_id = ANY(%s)", [op])
        timed = {KEY + mid: segments for mid, segments in cur.fetchall()}
        cur.execute(
            f"SELECT video_id, jurisdiction_name, state_code, event_title, segments, content FROM {TRANSCRIPTS} "
            "WHERE video_id = ANY(%s) AND document_type = 'transcript' AND state_code IS NOT NULL ORDER BY video_id",
            [some],
        )
        for key_, place, state, title, segments, content in cur.fetchall():
            segments = timed.get(key_) or segments or from_text(content)
            yield Meeting(
                key_, place or "", state, title or "", to_lines(segments), is_lowercase(content or ""),
                tuple(decisions[key_].items()),
            )  # fmt: skip


def lines_to_send(m: Meeting, lists: Lists) -> list[Line]:
    if m.lowercase:  # the capital-letter rules can't read it, so all of it goes
        return m.lines
    return pick(m.lines, skip=[n.split()[-1] for n, _ in lists.own_people(m) if n.split()])


def request_id(meeting_key: str, part: int) -> str:
    """A legal batch id for any meeting key; the batch row keeps which meeting it stands for."""
    return f"{hashlib.sha1(meeting_key.encode()).hexdigest()[:24]}_{part}"


def requests_for(m: Meeting, lists: Lists) -> list[dict[str, Any]]:
    """One request for each part of a meeting's picked lines."""
    own = lists.own_people(m)
    picked = lines_to_send(m, lists)
    names = [f"{n} ({t})" if t else n for n, t in own]
    headlines = [h for _, h in m.decisions]
    return [
        {
            "custom_id": request_id(m.key, z),
            "params": {
                "model": MODEL,
                "max_tokens": MAX_OUTPUT_TOKENS,
                "system": ask.SYSTEM,
                "thinking": {"type": "disabled"},
                "messages": [{
                    "role": "user",
                    "content": ask.question(m.place, m.state, m.title, part, names, headlines, whole=m.lowercase),
                }],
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


def split_id(request: str, keys: dict[str, list[Any]] | None = None) -> tuple[str, int]:
    if keys and request in keys:
        meeting, part = keys[request]
        return meeting, int(part)
    meeting, found, part = request.rpartition("_")
    return (meeting, int(part)) if found else (request, 0)


def left_tonight(max_usd: float, bought: Sequence[float]) -> float:
    return max(0.0, max_usd - sum(bought))


def _client() -> Any:
    import anthropic

    return anthropic.Anthropic(max_retries=6)


def submit(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    rates = model_price(MODEL, "batch", load_prices())
    if not rates:
        raise SystemExit(f"no batch price on file for {MODEL}")
    named = [*(args.meeting_id or []), *(json.loads(Path(args.meeting_file).read_text()) if args.meeting_file else [])]
    ids = list(dict.fromkeys(map(as_key, named)))
    if not ids:
        raise SystemExit("name the meetings: --meeting-id or --meeting-file")
    lists = load_lists(args.database_url)
    conn = _connect(args.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            # Never pay twice: skip a meeting already answered, or waiting in a batch not yet collected.
            cur.execute(f"SELECT meeting_id, part FROM {ANSWERS} WHERE prompt_version = %s AND status = 'ok'", [ask.PROMPT_VERSION])
            done = {request_id(k, p) for k, p in cur.fetchall()}
            cur.execute(
                f"SELECT unnest(request_ids) FROM {BATCHES} WHERE prompt_version = %s AND collected_at IS NULL",
                [ask.PROMPT_VERSION],
            )
            done |= {r[0] for r in cur.fetchall()}
            groups, keys = [], {}
            for m in fetch_meetings(cur, ids):
                asked = requests_for(m, lists)
                keys |= {r["custom_id"]: [m.key, z] for z, r in enumerate(asked)}
                groups.append([r for r in asked if r["custom_id"] not in done])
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
                sent = [r["custom_id"] for r in part]
                cur.execute(
                    f"INSERT INTO {BATCHES} (batch_id, prompt_version, model, request_ids, keys, estimate_usd) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    [batch.id, ask.PROMPT_VERSION, MODEL, sent, json.dumps({c: keys[c] for c in sent}),
                     round(sum(estimate_usd(r, rates) for r in part), 6)],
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


def answer_row(result: Any, keys: dict[str, list[Any]] | None = None) -> dict[str, Any]:
    meeting, part = split_id(result.custom_id, keys)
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


def census_tracts(cur: Any, asked: list[tuple[Meeting, str]], geocoder: Any = None) -> list[str | None]:
    """The tract of each private address. The addresses and points stay in memory: nothing is cached or logged."""
    from ingestion.geocode.census_batch import CensusAddress, CensusBatchGeocoder

    geocoder = geocoder or CensusBatchGeocoder()
    addresses = []
    for i, (m, heard) in enumerate(asked):
        found = places.ADDRESS_RE.search(heard)
        city = "" if re.search(r"(?i)\b(?:county|parish)\b", m.place) else m.place
        addresses.append(CensusAddress(str(i), (found[0] if found else heard)[:100], city[:50], m.state))
    results = []
    for a in range(0, len(addresses), CENSUS_AT_ONCE):
        try:
            results += geocoder.geocode_batch(addresses[a : a + CENSUS_AT_ONCE])
        except (OSError, ValueError) as err:  # keep the batch uncollected and try again; the error may quote the request
            raise RuntimeError(f"Census geocoder unavailable ({type(err).__name__}); run collect again") from None
    tracts: list[str | None] = [None] * len(asked)
    cur.execute("SET LOCAL log_min_duration_statement = -1; SET LOCAL log_statement = 'none'")
    for r in results:
        if r.matched and r.latitude is not None:
            cur.execute(TRACT_SQL, [r.longitude, r.latitude])
            row = cur.fetchone()
            tracts[int(r.record_id)] = row[0] if row else None
    return tracts


def scrub(cur: Any, rows: list[dict[str, Any]], tracts: Any = census_tracts) -> None:
    """Take every private address out of the answers, a whole meeting at a time, before any of it is saved."""
    by_meeting: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r["answer"] is not None:
            by_meeting[r["meeting_id"]].append(r)
    found: list[tuple[Meeting, list[dict[str, Any]], list[dict[str, Any]]]] = []
    asked: list[tuple[Meeting, str]] = []
    for m in fetch_meetings(cur, list(by_meeting)):
        mine = by_meeting.pop(m.key)
        answer = [{**item, "_part": r["part"]} for r in mine for item in r["answer"]]

        def note(addresses: list[str], m: Meeting = m) -> list[str | None]:  # a first pass, only to learn what to look up
            asked.extend((m, a) for a in addresses)
            return [None] * len(addresses)

        places.privatize(answer, m.lines, note)
        found.append((m, mine, answer))
    looked_up = iter(tracts(cur, asked) if asked else [])
    for m, mine, answer in found:  # the same meetings in the same order, so the tracts line up
        safe = places.privatize(answer, m.lines, lambda addresses: [next(looked_up) for _ in addresses])
        for r in mine:
            r["answer"] = [
                {k: v for k, v in item.items() if k != "_part"}
                for item in safe
                if item.get("_part", mine[0]["part"]) == r["part"]
            ]
    for gone in by_meeting.values():  # no transcript to check against, so nothing of the answer is kept
        for r in gone:
            r["answer"], r["status"] = None, "no_transcript"


def collect(args: argparse.Namespace, client: Any = None) -> dict[str, Any]:
    conn = _connect(args.database_url)
    counts: Counter[str] = Counter()
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            cur.execute(f"SELECT batch_id, prompt_version, model, keys FROM {BATCHES} WHERE collected_at IS NULL")
            waiting = cur.fetchall()
        for batch_id, version, model, keys in waiting:
            client = client or _client()
            if client.messages.batches.retrieve(batch_id).processing_status != "ended":
                counts["batches still running"] += 1
                continue
            rows = [answer_row(r, keys) for r in download(client, batch_id)]
            with conn.cursor() as cur:
                scrub(cur, rows)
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
                                    video_id=r["meeting_id"])  # fmt: skip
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
            cur.execute(f"SELECT meeting_id FROM {OPENPUBLICA}")
            held = {r[0] for r in cur.fetchall()}
            for text in saved:
                x = json.loads(text)
                meeting, part = split_id(x["id"])
                if meeting not in held:
                    counts["unknown meeting"] += 1
                    continue
                status = "ok" if x["ans"] is not None else (x.get("err") or "failed")
                kept = None if x["ans"] is None else [i for i in x["ans"] if i.get("k") in ask.KINDS]  # places need collect
                row = {"meeting_id": KEY + meeting, "part": part, "status": status, "answer": kept}
                save_answer(cur, row, x.get("version") or "unknown", MODEL, x.get("batch"))
                counts[status] += 1
        conn.commit()
        logger.success("Imported: {}", dict(counts))
        return dict(counts)
    finally:
        conn.close()


def reference_row(meeting_id: str, r: Reference, version: str) -> tuple[Any, ...]:
    swept = r.sure == "known"
    return (meeting_id, r.kind, r.norm, r.heard, r.name, r.type_code, r.title, r.organization, r.role, r.quote,
            r.start, "sweep" if swept else "model", "high" if swept else r.sure, version)  # fmt: skip


def place_row(m: Meeting, p: places.Place, version: str) -> tuple[Any, ...]:
    street = places.ADDRESS_RE.search(p.geocode_query or "")
    city = "" if re.search(r"(?i)\b(?:county|parish)\b", m.place) else m.place
    query = None if p.geocode_query is None else ", ".join(x for x in (p.geocode_query, m.place, m.state) if x)
    return (m.key, p.norm, p.name, p.heard, p.type_code, p.is_private_home, p.tract_geoid, p.item_label,
            p.event_decision_id, p.quote, p.start, query, street[0] if street else None, city or None, m.state,
            version)  # fmt: skip


def references_of(m: Meeting, answer: list[dict[str, Any]], lists: Lists, refused: Counter) -> dict[tuple, Reference]:
    """This meeting's references; a line that says a home's address gives no quote and no start second."""
    own = [n for n, _ in lists.own_people(m)]
    good, no = check([a for a in answer if a.get("k") in ask.KINDS], m.lines, own, m.place,
                     lists.politicians.get(m.state, []), lists.mayors.get(m.state, {}))  # fmt: skip
    refused.update(no)
    out: dict[tuple, Reference] = {}
    for r in [*good, *places.officials_named(m.lines, own)]:
        out.setdefault((r.kind, r.norm), r)
    return out


def shown(refs: Iterable[Reference], m: Meeting, answer: list[dict[str, Any]]) -> list[Reference]:
    hidden = {n for a in answer if a.get("k") == "hidden" for n in a["lines"]}
    secret = {x.text for x in m.lines if x.number in hidden}
    return [
        replace(r, quote=None, start=None) if r.quote in secret else replace(r, quote=places.mask(r.quote)) for r in refs
    ]


def load(args: argparse.Namespace) -> dict[str, Any]:
    """Answered meetings through the checks. The sweep needs what every meeting named, so ``--new`` skips it."""
    from psycopg2.extras import execute_values

    new = getattr(args, "new", False)
    lists = load_lists(args.database_url)
    conn, reader = _connect(args.database_url), _connect(args.database_url)
    counts: Counter[str] = Counter()
    refused: Counter[str] = Counter()
    answers: dict[str, list[tuple[str, list[dict[str, Any]]]]] = defaultdict(list)
    states: dict[str, str] = {}
    kept: dict[str, dict[tuple, Reference]] = {}
    sent: dict[str, list[Line]] = {}
    seen_in: dict[str, str] = {}
    try:
        with conn.cursor() as cur:
            cur.execute(CREATE_SQL)
            conn.commit()
            # The newest question's answer for each meeting.
            only = f"AND meeting_id IN (SELECT meeting_id FROM {ANSWERS} WHERE loaded_at IS NULL)" if new else ""
            cur.execute(
                f"SELECT meeting_id, prompt_version, answer FROM {ANSWERS} WHERE status = 'ok' {only} "
                "ORDER BY meeting_id, prompt_version DESC, part"
            )
            for mid, version, answer in cur:
                if not answers[mid] or answers[mid][0][0] == version:
                    answers[mid].append((version, answer))
        conn.commit()
        merged = {mid: [item for _, part in found for item in part] for mid, found in answers.items()}
        with reader.cursor() as cur:
            if not new:
                for m in fetch_meetings(cur, list(answers)):
                    kept[m.key] = references_of(m, merged[m.key], lists, Counter())
                    states[m.key], seen_in[m.key], sent[m.key] = m.state, m.place, lines_to_send(m, lists)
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
                known.shown(sent.pop(mid), states[mid], seen_in[mid], listed, mid)
            known.keep_listed()
            logger.info("{:,} phrases name one organization", len(known.phrases))
            for m in fetch_meetings(cur, list(answers)):
                answer, version = merged[m.key], answers[m.key][0][0]
                refs = references_of(m, answer, lists, refused)
                have = [norm for kind, norm in refs if kind == "organization"]
                found = sweep(m.lines, known, m.state, m.place, have)
                rows = shown([*refs.values(), *found], m, answer)
                spots, no = places.check(answer, m.lines, m.place, m.decisions)
                refused.update(no)
                counts.update(r.kind for r in rows)
                counts["found by the sweep"] += len(found)
                counts["places"] += len(spots)
                counts["meetings"] += 1
                with conn.cursor() as out:
                    out.execute(
                        f"UPDATE {REFERENCES} SET is_current = false, loaded_at = now() WHERE meeting_key = %s AND is_current "
                        "AND NOT (reference_kind || '|' || reference_norm) = ANY(%s)"
                        + (" AND reference_source <> 'sweep'" if new else ""),
                        [m.key, [f"{r.kind}|{r.norm}" for r in rows]],
                    )
                    if rows:
                        execute_values(out, REFERENCE_SQL, [reference_row(m.key, r, version) for r in rows])
                    out.execute(
                        f"UPDATE {PLACES} SET is_current = false, loaded_at = now() WHERE meeting_key = %s AND is_current "
                        "AND NOT place_norm = ANY(%s)",
                        [m.key, [p.norm for p in spots]],
                    )
                    if spots:
                        execute_values(out, PLACE_SQL, [place_row(m, p, version) for p in spots])
                    out.execute(f"UPDATE {ANSWERS} SET loaded_at = now() WHERE meeting_id = %s", [m.key])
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
    w = sub.add_parser("load", help="check the answers and write the references and places")
    w.add_argument("--new", action="store_true", help="only answers not loaded yet, without the free sweep")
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
