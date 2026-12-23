"""Meeting digest: one Claude Haiku 5.5 read of each text transcript we already hold (#3556).

The owner's launch goal (2026-12-14): search, summaries and light analysis for 200,000-300,000 meetings, and a card for
every city with the latest meetings and the best FOR and AGAINST statement per topic, with the common reasons grouped
per side. The full Gemini audio read stays for the ~1,500 map meetings; this job reads the transcripts in
``public.event_documents`` (``document_type = 'transcript'``) once each, through the Message Batches API (half price).

One request per meeting returns, as structured JSON (``output_config.format``): a summary of at most 80 words, the
decisions, whether it is a public meeting and the body heard, the curated topics it substantively discusses (all of
them, the broad gate: pay once), and for each active topic question it discusses up to 2 FOR and 2 AGAINST statements,
each with a verbatim quote, the speaker as heard, the speaker's role and a reason from the one reason list,
``question_reason.csv`` (the side reasons' list, #3566), and (prompt file version 2, #3595) the speaker's ``cause`` and
``moral_evaluation``: steps 2 and 3 of a frame (``web_docs/docs/development/frame-analysis.md``), one short plain
sentence each in the speaker's direction, empty when the speaker gave none.

Code checks every answer before it is stored (``clean_digest``): each quote must be a verbatim substring of the
transcript after whitespace normalisation (else it is dropped), residents are stored as "First L." or "a resident",
a statement whose speaker is a child or student, or whose quote holds a house number, email or phone number, is
dropped, a reason that isn't on that question's list becomes ``other``, and ``start_seconds`` comes from the caption
timestamps when we have them. A statement dropped for its quote takes its cause and moral evaluation with it; either is
stored as null when empty, and dropped when it holds a bracket (``frame_text`` of the side reasons, the same rule).

Commands (none of them runs unless a person runs it; ``estimate`` is free)::

    python -m llm.claude.meeting_digest ensure-tables
    python -m llm.claude.meeting_digest estimate --limit 500
    python -m llm.claude.meeting_digest submit --limit 500 --cap-usd 5 --dry-run
    python -m llm.claude.meeting_digest submit --limit 500 --cap-usd 5
    python -m llm.claude.meeting_digest collect [--poll-seconds 300]

Cost guard: ``submit`` projects each request's cost (transcript characters / ``--chars-per-token``, the system prompt
at the cache-write rate as if no cache read ever hit, and ``--output-tokens`` of output at the batch rates in
``llm/usage/prices.yaml``) and adds requests to a batch only while what this prompt version has already cost
(collected rows) plus what its uncollected batches are projected to cost plus this batch stays at or under
``--cap-usd``. It stops at the cap with exit code 2. Real cost lands in ``bronze.bronze_meeting_digest.cost_usd``
from each answer's usage.

Docs: ``web_docs/docs/development/meeting-digest.md``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.claude.side_reasons import frame_text

MODEL = "claude-haiku-5-5"
EFFORT = "low"
#: Output cap per request. Thinking is off, so this is the JSON alone; a cut-off answer is stored as ``max_tokens``.
MAX_TOKENS = 4096
#: The Batch API allows 100,000 requests and 256 MB per batch; batches here stay at 10,000 requests and 200 MB.
MAX_BATCH_REQUESTS = 10_000
MAX_BATCH_BYTES = 200_000_000

#: Haiku 5.5 bills a whole call at five times the rate above 100K prompt tokens.
PROMPT_TIER_TOKENS = 100_000
#: Most transcript tokens sent; the rest of a longer transcript is cut (the system prompt and header fit in the rest).
TRANSCRIPT_TOKEN_BUDGET = 90_000
#: Characters per token on our transcripts: count_tokens on eight 2026 transcripts gave 3.12-3.38 (2026-12-14). The
#: projection uses the low end, so it errs high.
CHARS_PER_TOKEN = 3.1
#: Below this many characters a transcript is under the budget even at 2.6 characters per token, so it is never
#: counted or cut.
SAFE_CHARS = int(TRANSCRIPT_TOKEN_BUDGET * 2.6)
#: Tokens the meeting header and the user-turn framing add.
HEADER_TOKENS = 80
#: Output tokens the projection assumes per meeting until collected answers of this prompt version give a mean. 1,000
#: for version 1; version 2 (#3595) adds a cause and a moral evaluation of at most 20 words to each statement, about 60
#: tokens each, and a meeting with statements usually has two to four of them, hence 1,200 (an assumption until measured).
DEFAULT_OUTPUT_TOKENS = 1_200

SUMMARY_MAX_WORDS = 80
MAX_DECISIONS = 12
MAX_PER_SIDE = 2
QUOTE_MAX_CHARS = 280
QUOTE_MIN_WORDS = 4

OUTCOMES = ("passed", "failed", "tabled", "unknown")
SIDES = ("for", "against")
ROLES = ("official", "staff", "resident", "unknown")
#: Result types the Batch API does not bill: such a meeting may be submitted again.
UNBILLED_STATUSES = ("errored", "expired", "canceled")

ROOT = Path(__file__).resolve().parents[5]
PROMPT_PATH = ROOT / "prompts" / "meeting_digest.md"
SEEDS_DIR = ROOT / "dbt_project" / "seeds"

SOURCE_VIEW = "public.event_documents"
DIGEST_TABLE = "bronze.bronze_meeting_digest"
BATCH_TABLE = "bronze.bronze_meeting_digest_batch"

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {BATCH_TABLE} (
    batch_id            text PRIMARY KEY,
    prompt_version      text NOT NULL,
    model               text NOT NULL,
    request_count       integer NOT NULL,
    estimated_usd       numeric(12, 6) NOT NULL,
    event_document_ids  bigint[] NOT NULL,
    truncated_ids       bigint[] NOT NULL DEFAULT '{{}}',
    submitted_at        timestamptz NOT NULL DEFAULT now(),
    processing_status   text,
    collected_at        timestamptz
);
CREATE TABLE IF NOT EXISTS {DIGEST_TABLE} (
    event_document_id   bigint NOT NULL,
    prompt_version      text NOT NULL,
    video_id            text,
    model               text NOT NULL,
    batch_id            text REFERENCES {BATCH_TABLE} (batch_id),
    status              text NOT NULL,
    json                jsonb,
    checks              jsonb,
    input_tokens        integer,
    output_tokens       integer,
    cache_read_tokens   integer,
    cache_write_tokens  integer,
    cost_usd            numeric(10, 6),
    truncated           boolean NOT NULL DEFAULT false,
    error               text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (event_document_id, prompt_version)
);
"""

DIGEST_COLS = (
    "event_document_id",
    "prompt_version",
    "video_id",
    "model",
    "batch_id",
    "status",
    "json",
    "checks",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "cost_usd",
    "truncated",
    "error",
)
UPSERT_SQL = (
    f"INSERT INTO {DIGEST_TABLE} ({', '.join(DIGEST_COLS)}) "
    f"VALUES ({', '.join(f'%({c})s' for c in DIGEST_COLS)}) "
    "ON CONFLICT (event_document_id, prompt_version) DO UPDATE SET "
    + ", ".join(
        f"{c} = excluded.{c}"
        for c in DIGEST_COLS
        if c not in ("event_document_id", "prompt_version")
    )
    + ", created_at = now()"
)


# --- Seeds ------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Seeds:
    """What the prompt and the checks read from the dbt seeds, at run time."""

    topics: list[tuple[str, str]]  # (query_id, name) of every curated topic
    active_topic_ids: list[
        int
    ]  # curated topic_id of the active topics (topic_activation.csv)
    questions: list[dict[str, str]]  # pass2_question.csv rows
    reasons: dict[tuple[str, str], list[tuple[str, str]]] = field(
        default_factory=dict
    )  # (slug, side) -> reasons

    @property
    def topic_slugs(self) -> list[str]:
        return [q for q, _ in self.topics]

    @property
    def question_topic(self) -> dict[str, str]:
        return {q["proposition_slug"]: q["topic_query_id"] for q in self.questions}

    @property
    def reason_slugs(self) -> list[str]:
        slugs = {r for items in self.reasons.values() for r, _ in items}
        return sorted(slugs - {"other"}) + ["other"]


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load_seeds(seeds_dir: Path = SEEDS_DIR) -> Seeds:
    """The curated topics, the active topics, the questions and the reason list. Every (question, side) gets an
    ``other`` reason even when the seed leaves it out, so a statement always has a reason to fall back on."""
    topics = [
        (r["query_id"].strip(), r["name"].strip())
        for r in _rows(seeds_dir / "curated_topics.csv")
    ]
    active = {
        r["query_id"].strip()
        for r in _rows(seeds_dir / "topic_activation.csv")
        if r.get("active", "").strip().lower() == "true"
    }
    active_ids = [
        int(r["topic_id"])
        for r in _rows(seeds_dir / "curated_topics.csv")
        if r["query_id"].strip() in active
    ]
    questions = [
        {k: (v or "").strip() for k, v in r.items()}
        for r in _rows(seeds_dir / "pass2_question.csv")
    ]
    # One reason list for the site (#3566): the side reasons' question_reason seed, active rows in display order.
    reasons: dict[tuple[str, str], list[tuple[str, str]]] = {}
    rows = [
        r
        for r in _rows(seeds_dir / "question_reason.csv")
        if not (r.get("retired_on") or "").strip()
    ]
    rows.sort(key=lambda r: int(r["display_order"] or 0))
    for r in rows:
        key = (r["proposition_slug"].strip(), r["side"].strip())
        reasons.setdefault(key, []).append(
            (r["reason_slug"].strip(), r["label"].strip())
        )
    for q in questions:
        for side in SIDES:
            items = reasons.setdefault((q["proposition_slug"], side), [])
            if not any(slug == "other" for slug, _ in items):
                items.append(("other", "Another reason"))
    return Seeds(
        topics=topics, active_topic_ids=active_ids, questions=questions, reasons=reasons
    )


# --- Prompt -----------------------------------------------------------------------------------------------------


def load_template(path: Path = PROMPT_PATH) -> tuple[str, str]:
    """``(version, body)`` of the prompt file: its first line is ``version: N``."""
    text = path.read_text(encoding="utf-8")
    first, _, body = text.partition("\n")
    m = re.match(r"version:\s*(\S+)", first.strip())
    if not m:
        raise ValueError(f"{path} must start with a 'version: N' line")
    return m.group(1), body.strip()


def build_system(seeds: Seeds, template: str) -> str:
    """The fixed instructions with the topic, question and reason lists filled in: the same bytes for every meeting,
    so the API can cache them."""
    topics = "\n".join(f"- {slug}: {name}" for slug, name in seeds.topics)
    blocks = []
    for q in seeds.questions:
        slug = q["proposition_slug"]
        lines = [f"- {slug} (topic {q['topic_query_id']}): for = {q['label']}"]
        for side in SIDES:
            items = "; ".join(
                f"{r}: {label}" for r, label in seeds.reasons[(slug, side)]
            )
            lines.append(f"  {side}: {items}")
        blocks.append("\n".join(lines))
    return template.replace("{{TOPICS}}", topics).replace(
        "{{QUESTIONS}}", "\n".join(blocks)
    )


def response_schema(seeds: Seeds) -> dict[str, Any]:
    """The JSON schema of the answer (structured output). Lengths and counts can't be in it (the API ignores them),
    so ``clean_digest`` enforces them."""

    def obj(props: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": list(props),
            "properties": props,
        }

    return obj(
        {
            "summary": {"type": "string"},
            "is_public_meeting": {"type": "boolean"},
            "body": {"type": "string"},
            "decisions": {
                "type": "array",
                "items": obj(
                    {
                        "title": {"type": "string"},
                        "outcome": {"type": "string", "enum": list(OUTCOMES)},
                        "vote": {"type": "string"},
                    }
                ),
            },
            "topics": {
                "type": "array",
                "items": {"type": "string", "enum": seeds.topic_slugs},
            },
            "statements": {
                "type": "array",
                "items": obj(
                    {
                        "proposition_slug": {
                            "type": "string",
                            "enum": [q["proposition_slug"] for q in seeds.questions],
                        },
                        "side": {"type": "string", "enum": list(SIDES)},
                        "quote": {"type": "string"},
                        "speaker": {"type": "string"},
                        "speaker_role": {"type": "string", "enum": list(ROLES)},
                        "reason_slug": {"type": "string", "enum": seeds.reason_slugs},
                        "cause": {"type": "string"},
                        "moral_evaluation": {"type": "string"},
                    }
                ),
            },
        }
    )


def prompt_version(
    file_version: str, system: str, schema: dict[str, Any], model: str = MODEL
) -> str:
    """``digest-v<N>-<hash>``: changes with the prompt file, the seeds it lists, the schema or the model, so a new
    wording is never mixed with answers to the old one."""
    digest = hashlib.sha256(
        f"{model}\n{system}\n{json.dumps(schema, sort_keys=True)}".encode()
    ).hexdigest()[:8]
    return f"digest-v{file_version}-{digest}"


def system_blocks(system: str) -> list[dict[str, Any]]:
    """The system prompt as one block marked ``cache_control``: the cached prefix every request shares."""
    return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]


def build_user(row: dict[str, Any], transcript: str, truncated: bool) -> str:
    when = row.get("event_date")
    when_text = (
        when.isoformat()
        if isinstance(when, date)
        else (str(when) if when else "unknown")
    )
    place = ", ".join(
        p
        for p in (row.get("jurisdiction_name") or row.get("city"), row.get("state"))
        if p
    )
    note = (
        " (only the first part: the rest of this long transcript was cut)"
        if truncated
        else ""
    )
    return (
        f"Meeting title: {row.get('event_title') or 'unknown'}\n"
        f"Date: {when_text}\n"
        f"Place: {place or 'unknown'}\n\n"
        f"Transcript{note}:\n<transcript>\n{transcript}\n</transcript>"
    )


def fit_transcript(
    content: str,
    count_tokens: Callable[[str], int] | None = None,
    budget: int = TRANSCRIPT_TOKEN_BUDGET,
) -> tuple[str, bool]:
    """The transcript as sent and whether it was cut.

    A transcript longer than ``budget`` tokens is cut to its first ``budget`` tokens, at a word break: cheaper than
    splitting it into several requests (each would re-send the system prompt and need its answers merged), and honest,
    because the user turn says it was cut and the row is marked ``truncated``. Only about 0.2 percent of transcripts
    (787 of 356,679 over 65,000 words on 2026-12-14) are that long. ``count_tokens`` (free) confirms the length; with
    none, the cut is made at :data:`SAFE_CHARS`, which can't pass the budget."""
    content = content or ""
    if len(content) <= SAFE_CHARS:
        return content, False
    if count_tokens is None:
        return _cut(content, SAFE_CHARS), True
    cut = (
        content
        if len(content) <= int(budget * 3.6)
        else _cut(content, int(budget * 3.6))
    )
    for _ in range(6):
        tokens = count_tokens(cut)
        if tokens <= budget:
            return cut, len(cut) < len(content)
        cut = _cut(cut, int(len(cut) * budget / tokens * 0.98))
    return _cut(content, SAFE_CHARS), True


def _cut(text: str, chars: int) -> str:
    if len(text) <= chars:
        return text
    head = text[:chars]
    space = head.rfind(" ")
    return head[:space] if space > chars * 0.9 else head


def custom_id(event_document_id: int) -> str:
    """A Batch API ``custom_id`` (``^[a-zA-Z0-9_-]{1,64}$``) for a document id."""
    return (
        f"d{event_document_id}" if event_document_id >= 0 else f"n{-event_document_id}"
    )


def event_document_id_of(cid: str) -> int:
    if cid[:1] == "d":
        return int(cid[1:])
    if cid[:1] == "n":
        return -int(cid[1:])
    raise ValueError(f"not a meeting digest custom_id: {cid!r}")


def request_params(
    row: dict[str, Any],
    transcript: str,
    truncated: bool,
    *,
    system: str,
    schema: dict[str, Any],
    model: str = MODEL,
) -> dict[str, Any]:
    """One request's ``params``: thinking off (Haiku 5.5 accepts it at effort ``low``; a digest needs none, and Haiku
    bills thinking as output), structured JSON output, and the system prompt cached."""
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "thinking": {"type": "disabled"},
        "output_config": {
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": schema},
        },
        "system": system_blocks(system),
        "messages": [
            {"role": "user", "content": build_user(row, transcript, truncated)}
        ],
    }


# --- Checks -----------------------------------------------------------------------------------------------------

_QUOTE_CHARS = str.maketrans(
    {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "}
)


def norm_ws(text: str) -> str:
    """Whitespace collapsed, curly quotes and long dashes made plain, case folded: the form a quote is matched in."""
    return " ".join((text or "").translate(_QUOTE_CHARS).split()).casefold()


def strip_quote(quote: str) -> str:
    """The quote without wrapping quotation marks or ellipses the model may add."""
    q = (quote or "").strip()
    q = re.sub(r'^[\s"\'“”‘’.…]+|[\s"\'“”‘’…]+$', "", q)
    q = re.sub(r"(?:\.\.\.|…)$", "", q).strip()
    return q


def quote_in_transcript(quote: str, transcript_norm: str) -> bool:
    """True when the quote is a verbatim substring of the transcript after :func:`norm_ws` on both."""
    q = norm_ws(quote)
    return bool(q) and q in transcript_norm


def parse_answer(text: str) -> dict[str, Any]:
    data = json.loads((text or "").strip())
    if not isinstance(data, dict):
        raise ValueError("the answer is not a JSON object")  # noqa: TRY004 - callers catch ValueError
    return data


def schema_errors(data: Any, schema: dict[str, Any]) -> list[str]:
    """Every way ``data`` breaks ``schema`` (empty when it matches)."""
    from jsonschema import Draft202012Validator

    return [e.message for e in Draft202012Validator(schema).iter_errors(data)][:20]


_TITLES = re.compile(r"^(?:mr|mrs|ms|miss|mx|dr|rev|pastor|father)\.?$", re.IGNORECASE)
_SUFFIXES = re.compile(r"^(?:jr|sr|ii|iii|iv|v)\.?$", re.IGNORECASE)
_NAME_TOKEN = re.compile(r"^[A-Z][A-Za-z'’-]*\.?$")
_MINOR = re.compile(
    r"\b(?:student|students|child|children|kid|kids|minor|youth|teen|teenager|boy|girl|"
    r"(?:\d{1,2}|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)[- ]?(?:th|st|nd|rd)?"
    r"[- ]grader|years? old|high school|middle school|elementary)\b",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_PHONE = re.compile(r"\b\d{3}[-.\s)]+\d{3}[-.\s]+\d{4}\b")
A_RESIDENT = "a resident"


def is_minor_speaker(speaker: str) -> bool:
    return bool(_MINOR.search(speaker or ""))


def resident_label(speaker: str) -> str:
    """A non-official speaker as "First L." (first name and last initial), else "a resident".

    Only a run of capitalised name words counts as a name. A title and a surname ("Mr. Smith") or a lone name gives
    "a resident": neither is "First L.", and a lone surname still names the person."""
    raw = " ".join((speaker or "").replace(",", " ").split())
    tokens = raw.split()
    if not tokens:
        return A_RESIDENT
    titled = bool(_TITLES.match(tokens[0]))
    tokens = [t for t in tokens if not _TITLES.match(t) and not _SUFFIXES.match(t)]
    if titled or len(tokens) < 2 or not all(_NAME_TOKEN.match(t) for t in tokens):
        return A_RESIDENT
    first, last = tokens[0].rstrip("."), tokens[-1]
    if len(first) < 2:
        return A_RESIDENT
    return f"{first} {last[0].upper()}."


def clean_speaker(speaker: str, role: str) -> str | None:
    """The speaker as stored, or ``None`` to drop the statement (a child or student is never quoted).

    Officials and staff keep their role and name as heard. Everyone else (resident or unknown role) is "First L." or
    "a resident" (AGENTS.md, privacy: a private resident is shown as "First L.")."""
    speaker = " ".join((speaker or "").split())
    if is_minor_speaker(speaker):
        return None
    if role in ("official", "staff"):
        return speaker or role
    return resident_label(speaker)


def quote_privacy_problem(quote: str) -> str | None:
    """Why a quote can't be kept: it holds a house number before a street name, an email or a phone number."""
    from llm.openpublica.rewrite import _HOUSE_NUMBER_RE

    if _HOUSE_NUMBER_RE.search(quote):
        return "house number"
    if _EMAIL.search(quote):
        return "email"
    if _PHONE.search(quote):
        return "phone"
    return None


def caption_index(segments: Any) -> Any:
    """A caption index (``llm.claude.topic_screen.CaptionIndex``) over timed segments, or ``None`` without them."""
    from llm.claude.topic_screen import CaptionIndex, caption_lines

    if not isinstance(segments, list) or not segments:
        return None
    cues = [
        (float(s["start"]), str(s.get("text") or ""))
        for s in segments
        if isinstance(s, dict) and s.get("start") is not None
    ]
    lines = caption_lines(cues)
    return CaptionIndex(lines) if lines else None


def clean_digest(
    data: dict[str, Any], transcript: str, seeds: Seeds, segments: Any = None
) -> tuple[dict[str, Any], dict[str, int]]:
    """The answer as stored, and counts of what the checks changed. ``data`` already matches the schema."""
    checks = {
        "summary_cut": 0,
        "decisions_over_limit": 0,
        "unknown_topics": 0,
        "unknown_questions": 0,
        "quote_not_verbatim": 0,
        "quote_too_long": 0,
        "quote_too_short": 0,
        "quote_privacy": 0,
        "speaker_minor": 0,
        "speaker_shortened": 0,
        "reason_set_to_other": 0,
        "statement_over_limit": 0,
        "frame_text_dropped": 0,
    }
    words = str(data.get("summary") or "").split()
    if len(words) > SUMMARY_MAX_WORDS:
        checks["summary_cut"] = 1
        words = words[:SUMMARY_MAX_WORDS]
    summary = " ".join(words)

    decisions = []
    for d in (data.get("decisions") or [])[:MAX_DECISIONS]:
        outcome = d.get("outcome") if d.get("outcome") in OUTCOMES else "unknown"
        title = " ".join(str(d.get("title") or "").split())
        if title:
            decisions.append(
                {
                    "title": title,
                    "outcome": outcome,
                    "vote": " ".join(str(d.get("vote") or "").split()),
                }
            )
    checks["decisions_over_limit"] = max(
        len(data.get("decisions") or []) - MAX_DECISIONS, 0
    )

    valid_topics = set(seeds.topic_slugs)
    topics: list[str] = []
    for t in data.get("topics") or []:
        if t not in valid_topics:
            checks["unknown_topics"] += 1
        elif t not in topics:
            topics.append(t)

    question_topic = seeds.question_topic
    norm = norm_ws(transcript)
    index = caption_index(segments)
    statements: list[dict[str, Any]] = []
    per_side: dict[tuple[str, str], int] = {}
    for s in data.get("statements") or []:
        slug, side = s.get("proposition_slug"), s.get("side")
        if slug not in question_topic or side not in SIDES:
            checks["unknown_questions"] += 1
            continue
        quote = strip_quote(str(s.get("quote") or ""))
        if len(quote) > QUOTE_MAX_CHARS:
            checks["quote_too_long"] += 1
            continue
        if len(quote.split()) < QUOTE_MIN_WORDS:
            checks["quote_too_short"] += 1
            continue
        if not quote_in_transcript(quote, norm):
            checks["quote_not_verbatim"] += 1
            continue
        if quote_privacy_problem(quote):
            checks["quote_privacy"] += 1
            continue
        role = s.get("speaker_role") if s.get("speaker_role") in ROLES else "unknown"
        heard = " ".join(str(s.get("speaker") or "").split())
        speaker = clean_speaker(heard, role)
        if speaker is None:
            checks["speaker_minor"] += 1
            continue
        if speaker != heard:
            checks["speaker_shortened"] += 1
        key = (slug, side)
        if per_side.get(key, 0) >= MAX_PER_SIDE:
            checks["statement_over_limit"] += 1
            continue
        reason = s.get("reason_slug")
        if reason not in {r for r, _ in seeds.reasons.get(key, [])}:
            checks["reason_set_to_other"] += 1
            reason = "other"
        per_side[key] = per_side.get(key, 0) + 1
        cause, moral = frame_text(s.get("cause")), frame_text(s.get("moral_evaluation"))
        checks["frame_text_dropped"] += sum(
            1
            for raw, kept in (
                (s.get("cause"), cause),
                (s.get("moral_evaluation"), moral),
            )
            if str(raw or "").strip() and kept is None
        )
        statements.append(
            {
                "proposition_slug": slug,
                "topic_query_id": question_topic[slug],
                "side": side,
                "quote": quote,
                "speaker": speaker,
                "speaker_role": role,
                "reason_slug": reason,
                "start_seconds": index.find(quote) if index is not None else None,
                "cause": cause,
                "moral_evaluation": moral,
            }
        )
        if question_topic[slug] not in topics:
            topics.append(
                question_topic[slug]
            )  # a side taken on a question means its topic was discussed

    cleaned = {
        "summary": summary,
        "is_public_meeting": bool(data.get("is_public_meeting")),
        "body": " ".join(str(data.get("body") or "").split()),
        "decisions": decisions,
        "topics": topics,
        "statements": statements,
    }
    return cleaned, {k: v for k, v in checks.items() if v}


# --- Cost -------------------------------------------------------------------------------------------------------


def batch_rates(model: str = MODEL) -> dict[str, float]:
    """Batch-mode USD per 1M tokens from ``llm/usage/prices.yaml`` (input, output, cache read, cache write)."""
    from llm.claude import meeting_pass2 as p2

    rate_in, rate_out = p2.rates(model, "batch")
    read, write = p2.cache_rates(model, "batch")
    return {
        "input": rate_in,
        "output": rate_out,
        "cache_read": read,
        "cache_write": write,
    }


def projected_usd(
    transcript_chars: int,
    *,
    system_tokens: int,
    rates: dict[str, float],
    output_tokens: int = DEFAULT_OUTPUT_TOKENS,
    chars_per_token: float = CHARS_PER_TOKEN,
    system_rate: float | None = None,
) -> float:
    """One request's projected cost: the transcript (cut at the budget) and header at the input rate, the system
    prompt at the cache-write rate as if every request wrote the cache (reads cost a tenth of that, so this errs
    high; ``system_rate`` overrides it), and ``output_tokens`` at the output rate."""
    tokens = (
        min(transcript_chars / chars_per_token, TRANSCRIPT_TOKEN_BUDGET) + HEADER_TOKENS
    )
    if system_rate is None:
        system_rate = max(rates["cache_write"], rates["input"])
    return (
        tokens * rates["input"]
        + system_tokens * system_rate
        + output_tokens * rates["output"]
    ) / 1e6


class CapExceeded(RuntimeError):
    """The next batch would take this prompt version past ``--cap-usd``; nothing was sent."""


def check_cap(*, projected: float, committed: float, cap_usd: float) -> None:
    """Raise :class:`CapExceeded` when ``committed`` (spent plus reserved) plus ``projected`` passes the cap."""
    if committed + projected > cap_usd + 1e-9:
        raise CapExceeded(
            f"projected ${projected:,.2f} on top of ${committed:,.2f} already spent or reserved would pass the "
            f"${cap_usd:,.2f} cap"
        )


@dataclass
class Planned:
    row: dict[str, Any]
    usd: float
    approx_bytes: int


def plan_batches(
    items: Sequence[Planned],
    *,
    committed: float,
    cap_usd: float,
    max_requests: int = MAX_BATCH_REQUESTS,
    max_bytes: int = MAX_BATCH_BYTES,
) -> tuple[list[list[Planned]], bool]:
    """Items in order, cut into batches of at most ``max_requests`` and about ``max_bytes``, stopping before the
    first item that would pass the cap. Returns the batches and whether the cap stopped it."""
    batches: list[list[Planned]] = []
    current: list[Planned] = []
    size = 0
    total = committed
    stopped = False
    for item in items:
        if total + item.usd > cap_usd + 1e-9:
            stopped = True
            break
        if current and (
            len(current) >= max_requests or size + item.approx_bytes > max_bytes
        ):
            batches.append(current)
            current, size = [], 0
        current.append(item)
        size += item.approx_bytes
        total += item.usd
    if current:
        batches.append(current)
    return batches, stopped


def cost_of(model: str, usage: Any) -> tuple[float | None, Any]:
    """A finished batch answer's cost (batch rates, cache reads and writes at their own rates) and its usage row."""
    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import _usage_row

    row = _usage_row(usage)
    return p2.cost_usd(model, row, "batch"), row


# --- Selection --------------------------------------------------------------------------------------------------


def build_select_sql(
    *,
    version: str,
    active_topic_ids: Sequence[int],
    limit: int,
    since: date | None = None,
    state: str | None = None,
    include_summarized: bool = False,
) -> tuple[str, dict[str, Any]]:
    """The meetings to read next, as one query (metadata only; the text is fetched per batch).

    Skips a meeting this prompt version already paid for (any status the Batch API bills) or that sits in a batch not
    yet collected, so a re-run never pays twice. Skips meetings that already have a summary (OpenPublica's, or a
    meeting headline) unless ``include_summarized``. Order: newest year first (2026, then 2025 ...), within a year the
    meetings that touch an active topic first, then newest first."""
    params: dict[str, Any] = {
        "version": version,
        "active": list(active_topic_ids),
        "unbilled": list(UNBILLED_STATUSES),
        "limit": int(limit),
    }
    where = ["d.document_type = 'transcript'", "coalesce(d.content_length, 0) > 0"]
    if since is not None:
        where.append("d.event_date >= %(since)s")
        params["since"] = since
    if state:
        where.append("d.state_code = %(state)s")
        params["state"] = state.strip().upper()
    # Every exclusion is an equality anti-join on a set built once (an OR inside NOT EXISTS made Postgres loop over
    # every pair of rows).
    where.append(
        "NOT EXISTS (SELECT 1 FROM done x WHERE x.event_document_id = d.event_document_id)"
    )
    summarized = ""
    if not include_summarized:
        where.append(
            "NOT EXISTS (SELECT 1 FROM summarized s WHERE s.video_id = d.video_id)"
        )
        summarized = """,
        summarized AS (
            SELECT 'openpublica:' || o.meeting_id AS video_id FROM public.meeting_openpublica o
            WHERE o.summary IS NOT NULL
            UNION
            SELECT o.video_id FROM public.meeting_openpublica o WHERE o.summary IS NOT NULL AND o.video_id IS NOT NULL
            UNION
            SELECT h.video_id FROM public.meeting_headline h WHERE h.summary IS NOT NULL
        )"""
    sql = f"""
        WITH done AS (
            SELECT r.event_document_id FROM {DIGEST_TABLE} r
            WHERE r.prompt_version = %(version)s AND r.status <> ALL(%(unbilled)s)
            UNION
            SELECT unnest(b.event_document_ids) FROM {BATCH_TABLE} b
            WHERE b.collected_at IS NULL AND b.prompt_version = %(version)s
        ),
        active_link AS (
            SELECT DISTINCT l.video_id FROM public.topic_transcript_link l WHERE l.topic_id = ANY(%(active)s)
        ){summarized}
        SELECT d.event_document_id, d.video_id, d.event_title, d.event_date, d.jurisdiction_name, d.city,
               d.state_code, d.state, d.content_length, (a.video_id IS NOT NULL) AS touches_active_topic
        FROM {SOURCE_VIEW} d
        LEFT JOIN active_link a ON a.video_id = d.video_id
        WHERE {" AND ".join(where)}
        ORDER BY extract(year FROM d.event_date) DESC NULLS LAST, (a.video_id IS NOT NULL) DESC,
                 d.event_date DESC NULLS LAST, d.event_document_id
        LIMIT %(limit)s
    """
    return sql, params


# --- Warehouse --------------------------------------------------------------------------------------------------


def database_url(explicit: str = "") -> str:
    """``--database-url``, else ``OPEN_NAVIGATOR_DATABASE_URL`` (the local warehouse). Never Neon or Lakebase."""
    from llm.gemini.analyze_backlog import _resolve_database_url

    return _resolve_database_url(explicit)


def connect(explicit: str = "") -> Any:
    import psycopg2

    return psycopg2.connect(database_url(explicit))


def ensure_tables(conn: Any) -> None:
    """Create the two bronze tables (CREATE ... IF NOT EXISTS only: never drops or rewrites)."""
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()
    from core_lib.db import lock_safe

    lock_safe.ensure_index(
        conn, BATCH_TABLE, "bronze_meeting_digest_batch_open_idx",
        "(prompt_version) WHERE collected_at IS NULL",
    )


def select_rows(conn: Any, **kwargs: Any) -> list[dict[str, Any]]:
    from psycopg2.extras import RealDictCursor

    sql, params = build_select_sql(**kwargs)
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def fetch_texts(conn: Any, ids: Sequence[int]) -> dict[int, dict[str, Any]]:
    """``event_document_id -> {video_id, content, segments, ...}`` for these documents."""
    from psycopg2.extras import RealDictCursor

    out: dict[int, dict[str, Any]] = {}
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        for i in range(0, len(ids), 500):
            cur.execute(
                f"SELECT event_document_id, video_id, content, segments, event_title, event_date, jurisdiction_name, "
                f"city, state_code, state FROM {SOURCE_VIEW} "
                "WHERE document_type = 'transcript' AND event_document_id = ANY(%s)",
                (list(ids[i : i + 500]),),
            )
            for r in cur.fetchall():
                out[int(r["event_document_id"])] = dict(r)
    return out


def committed_usd(conn: Any, version: str) -> tuple[float, float]:
    """``(spent, reserved)`` for this prompt version: what collected answers cost, and the projected cost of batches
    not yet collected."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT coalesce(sum(cost_usd), 0) FROM {DIGEST_TABLE} WHERE prompt_version = %s",
            (version,),
        )
        spent = float(cur.fetchone()[0])
        cur.execute(
            f"SELECT coalesce(sum(estimated_usd), 0) FROM {BATCH_TABLE} "
            "WHERE prompt_version = %s AND collected_at IS NULL",
            (version,),
        )
        reserved = float(cur.fetchone()[0])
    return spent, reserved


def mean_output_tokens(conn: Any, version: str) -> float | None:
    """Mean output tokens of this version's collected answers (``None`` before the first 50)."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT count(*), avg(output_tokens) FROM {DIGEST_TABLE} "
            "WHERE prompt_version = %s AND output_tokens IS NOT NULL",
            (version,),
        )
        n, mean = cur.fetchone()
    return float(mean) if n and n >= 50 and mean is not None else None


def measured_system_rate(
    conn: Any, version: str, rates: dict[str, float]
) -> float | None:
    """USD per 1M system-prompt tokens as this version's collected answers actually paid it, less a margin.

    Batch requests hit the prompt cache only best-effort, so until 50 answers are in the projection prices every system
    prompt as a cache write. After that it uses the measured share of cache reads, minus 10 points so it still errs
    high. ``None`` before the first 50 answers."""
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT count(*), coalesce(sum(cache_read_tokens), 0), coalesce(sum(cache_write_tokens), 0) "
            f"FROM {DIGEST_TABLE} WHERE prompt_version = %s AND input_tokens IS NOT NULL",
            (version,),
        )
        n, read, write = cur.fetchone()
    if not n or n < 50 or not (read or write):
        return None
    share = max(float(read) / float(read + write) - 0.10, 0.0)
    return share * rates["cache_read"] + (1 - share) * max(
        rates["cache_write"], rates["input"]
    )


def month_to_date_claude_usd(today: date | None = None) -> float | None:
    """Claude spend this month from the usage log (``llm.usage``), every stage; ``None`` when it can't be read."""
    try:
        from llm.usage.calls import usage_log_dir
        from llm.usage.load_bronze import read_rows
        from llm.usage.prices import load_prices
        from llm.usage.report import summarize_calls

        first = (today or datetime.now(UTC).date()).replace(day=1).isoformat()
        rows = summarize_calls(
            read_rows(usage_log_dir(), "llm_calls"), load_prices(), since=first
        )
        return round(
            sum(
                r["cost_usd"] or 0
                for r in rows
                if str(r.get("model") or "").startswith("claude")
            ),
            4,
        )
    except Exception as exc:  # noqa: BLE001 - a report line must never stop a collect
        logger.warning("Month-to-date spend not read: {}", exc)
        return None


# --- Prompt context ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Context:
    seeds: Seeds
    system: str
    schema: dict[str, Any]
    version: str
    model: str


def load_context(model: str = MODEL, version: str | None = None) -> Context:
    seeds = load_seeds()
    file_version, template = load_template()
    system = build_system(seeds, template)
    schema = response_schema(seeds)
    return Context(
        seeds=seeds,
        system=system,
        schema=schema,
        version=version or prompt_version(file_version, system, schema, model),
        model=model,
    )


def _count_client() -> Any:
    import anthropic

    return anthropic.Anthropic(max_retries=3)  # count_tokens is free


def transcript_counter(client: Any, model: str) -> Callable[[str], int]:
    def count(text: str) -> int:
        return int(
            client.messages.count_tokens(
                model=model, messages=[{"role": "user", "content": text}]
            ).input_tokens
        )

    return count


def system_token_count(client: Any, ctx: Context) -> int:
    """Tokens of the system prompt and the schema: a request with a one-word user turn, minus that turn."""
    counted = client.messages.count_tokens(
        model=ctx.model,
        system=system_blocks(ctx.system),
        thinking={"type": "disabled"},
        output_config={
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": ctx.schema},
        },
        messages=[{"role": "user", "content": "x"}],
    )
    return int(counted.input_tokens)


def _approx_system_tokens(ctx: Context) -> int:
    """A high guess at :func:`system_token_count`: the structured-output schema adds about 60 percent to the
    instructions (8,964 counted for 16,441 characters, 2026-12-14)."""
    return int(len(ctx.system) / CHARS_PER_TOKEN * 1.8)


# --- Commands ---------------------------------------------------------------------------------------------------


def _selection_kwargs(args: argparse.Namespace, ctx: Context) -> dict[str, Any]:
    return {
        "version": ctx.version,
        "active_topic_ids": ctx.seeds.active_topic_ids,
        "limit": args.limit,
        "since": args.since,
        "state": args.state,
        "include_summarized": args.include_summarized,
    }


def estimate(
    args: argparse.Namespace, *, conn: Any = None, count_client: Any = None
) -> dict[str, Any]:
    """Project the cost of the next ``--limit`` meetings. Counts tokens on a sample with ``messages.count_tokens``
    (free); sends no paid request."""
    ctx = load_context(args.model, args.prompt_version)
    own = conn is None
    conn = conn or connect(args.database_url)
    try:
        ensure_tables(conn)
        rows = select_rows(conn, **_selection_kwargs(args, ctx))
        out: dict[str, Any] = {
            "prompt_version": ctx.version,
            "model": ctx.model,
            "meetings": len(rows),
        }
        if not rows:
            return out
        client = count_client or _count_client()
        system_tokens = system_token_count(client, ctx) - 1
        step = max(len(rows) // max(args.sample, 1), 1)
        sample = rows[::step][: args.sample]
        texts = fetch_texts(conn, [r["event_document_id"] for r in sample])
        count = transcript_counter(client, ctx.model)
        chars = tokens = 0
        for r in sample:
            content = (texts.get(int(r["event_document_id"])) or {}).get(
                "content"
            ) or ""
            transcript, _ = fit_transcript(content, count)
            chars += len(transcript)
            tokens += count(transcript)
        ratio = chars / tokens if tokens else CHARS_PER_TOKEN
        mean_out = mean_output_tokens(conn, ctx.version)
        output_tokens = round(mean_out) if mean_out else args.output_tokens
        rates = batch_rates(ctx.model)

        def total(out_tokens: int, system_rate: str) -> float:
            return sum(
                projected_usd(
                    int(row["content_length"] or 0),
                    system_tokens=system_tokens,
                    rates=rates,
                    output_tokens=out_tokens,
                    chars_per_token=ratio,
                    system_rate=None
                    if system_rate == "cache_write"
                    else rates[system_rate],
                )
                for row in rows
            )

        input_tokens = sum(
            min(int(r["content_length"] or 0) / ratio, TRANSCRIPT_TOKEN_BUDGET)
            + HEADER_TOKENS
            + system_tokens
            for r in rows
        )
        spent, reserved = committed_usd(conn, ctx.version)
        out.update(
            {
                "sampled": len(sample),
                "chars_per_token_measured": round(ratio, 3),
                "system_prompt_tokens": system_tokens,
                "input_tokens_projected": int(input_tokens),
                "output_tokens_per_meeting": output_tokens,
                "output_tokens_source": "collected answers"
                if mean_out
                else "assumed (--output-tokens)",
                "usd_likely_system_cached": round(
                    total(output_tokens, "cache_read"), 2
                ),
                "usd_projected_cap_basis": round(
                    total(output_tokens, "cache_write"), 2
                ),
                "usd_worst_case_output_at_max_tokens": round(
                    total(MAX_TOKENS, "cache_write"), 2
                ),
                "already_spent_usd": round(spent, 4),
                "reserved_usd_uncollected_batches": round(reserved, 4),
                "touching_active_topics": sum(
                    1 for r in rows if r["touches_active_topic"]
                ),
                "newest": str(rows[0]["event_date"]),
                "oldest": str(rows[-1]["event_date"]),
            }
        )
        logger.success(
            "{:,} meetings: likely ${:,.2f}, cap basis ${:,.2f}, worst case ${:,.2f} (batch rates, {} chars/token "
            "measured on {}). Nothing sent.",
            len(rows),
            out["usd_likely_system_cached"],
            out["usd_projected_cap_basis"],
            out["usd_worst_case_output_at_max_tokens"],
            out["chars_per_token_measured"],
            len(sample),
        )
        return out
    finally:
        if own:
            conn.close()


def submit(
    args: argparse.Namespace,
    *,
    conn: Any = None,
    client: Any = None,
    count_client: Any = None,
) -> dict[str, Any]:
    """Create Message Batches for the selected meetings, under the cap. ``--dry-run`` plans and sends nothing."""
    ctx = load_context(args.model, args.prompt_version)
    own = conn is None
    conn = conn or connect(args.database_url)
    try:
        ensure_tables(conn)
        rows = select_rows(conn, **_selection_kwargs(args, ctx))
        spent, reserved = committed_usd(conn, ctx.version)
        mean_out = mean_output_tokens(conn, ctx.version)
        output_tokens = max(round(mean_out) if mean_out else 0, args.output_tokens)
        rates = batch_rates(ctx.model)
        system_rate = measured_system_rate(conn, ctx.version, rates)
        count_client = count_client or _count_client()
        try:
            system_tokens = system_token_count(count_client, ctx) - 1
        except Exception as exc:  # noqa: BLE001 - counting is free but may fail; the guess errs high
            system_tokens = _approx_system_tokens(ctx)
            logger.warning(
                "System prompt not counted ({}); assuming {:,} tokens",
                exc,
                system_tokens,
            )
        base_bytes = len(ctx.system) + len(json.dumps(ctx.schema)) + 1_000
        planned = [
            Planned(
                row=r,
                usd=projected_usd(
                    int(r["content_length"] or 0),
                    system_tokens=system_tokens,
                    rates=rates,
                    output_tokens=output_tokens,
                    chars_per_token=args.chars_per_token,
                    system_rate=system_rate,
                ),
                approx_bytes=int(
                    min(
                        int(r["content_length"] or 0),
                        int(TRANSCRIPT_TOKEN_BUDGET * 3.6),
                    )
                    * 1.15
                )
                + base_bytes,
            )
            for r in rows
        ]
        batches, stopped = plan_batches(
            planned, committed=spent + reserved, cap_usd=args.cap_usd
        )
        planned_n = sum(len(b) for b in batches)
        projected = sum(p.usd for b in batches for p in b)
        out: dict[str, Any] = {
            "prompt_version": ctx.version,
            "model": ctx.model,
            "selected": len(rows),
            "to_submit": planned_n,
            "batches": len(batches),
            "projected_usd": round(projected, 4),
            "already_spent_usd": round(spent, 4),
            "reserved_usd": round(reserved, 4),
            "cap_usd": args.cap_usd,
            "output_tokens_assumed": output_tokens,
            "system_prompt_rate_per_1m": system_rate,
            "stopped_at_cap": stopped,
        }
        logger.info(
            "{:,} meetings selected; {:,} fit the ${:,.2f} cap in {} batch(es), projected ${:,.2f} "
            "(${:,.2f} spent, ${:,.2f} reserved under {})",
            len(rows),
            planned_n,
            args.cap_usd,
            len(batches),
            projected,
            spent,
            reserved,
            ctx.version,
        )
        if stopped:
            logger.warning(
                "The cap stops this run after {:,} of {:,} meetings",
                planned_n,
                len(rows),
            )
        if args.dry_run or not batches:
            logger.success(
                "Dry run: nothing sent." if args.dry_run else "Nothing to submit."
            )
            return out

        from llm.openpublica.rewrite import split_requests

        if client is None:
            import anthropic

            client = anthropic.Anthropic()
        count = transcript_counter(count_client, ctx.model)
        out["batch_ids"] = []
        for plan in batches:
            texts = fetch_texts(conn, [p.row["event_document_id"] for p in plan])
            requests: list[dict[str, Any]] = []
            usd: dict[str, float] = {}
            truncated: set[int] = set()
            for p in plan:
                doc_id = int(p.row["event_document_id"])
                text = texts.get(doc_id)
                if not text or not text.get("content"):
                    continue
                transcript, cut = fit_transcript(text["content"], count)
                if cut:
                    truncated.add(doc_id)
                cid = custom_id(doc_id)
                requests.append(
                    {
                        "custom_id": cid,
                        "params": request_params(
                            {**p.row, **text},
                            transcript,
                            cut,
                            system=ctx.system,
                            schema=ctx.schema,
                            model=ctx.model,
                        ),
                    }
                )
                usd[cid] = p.usd
            for chunk in split_requests(
                requests, max_bytes=MAX_BATCH_BYTES, max_requests=MAX_BATCH_REQUESTS
            ):
                ids = [event_document_id_of(r["custom_id"]) for r in chunk]
                estimated = sum(usd[r["custom_id"]] for r in chunk)
                spent, reserved = committed_usd(conn, ctx.version)
                check_cap(
                    projected=estimated,
                    committed=spent + reserved,
                    cap_usd=args.cap_usd,
                )
                batch = client.messages.batches.create(requests=chunk)
                with conn.cursor() as cur:
                    cur.execute(
                        f"INSERT INTO {BATCH_TABLE} (batch_id, prompt_version, model, request_count, estimated_usd, "
                        "event_document_ids, truncated_ids, processing_status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        [
                            batch.id,
                            ctx.version,
                            ctx.model,
                            len(chunk),
                            round(estimated, 6),
                            ids,
                            sorted(truncated & set(ids)),
                            batch.processing_status,
                        ],
                    )
                conn.commit()
                out["batch_ids"].append(batch.id)
                logger.info(
                    "Created batch {} ({:,} requests, projected ${:,.2f})",
                    batch.id,
                    len(chunk),
                    estimated,
                )
        logger.success("Submitted {} batch(es)", len(out["batch_ids"]))
        return out
    finally:
        if own:
            conn.close()


def result_row(
    result: Any,
    *,
    batch_id: str,
    version: str,
    model: str,
    text_row: dict[str, Any] | None,
    seeds: Seeds,
    schema: dict[str, Any],
    truncated: bool,
) -> tuple[dict[str, Any], Any]:
    """One batch result as a bronze row, and its usage (``None`` when the API billed nothing)."""
    doc_id = event_document_id_of(result.custom_id)
    row: dict[str, Any] = {
        "event_document_id": doc_id,
        "prompt_version": version,
        "video_id": (text_row or {}).get("video_id"),
        "model": model,
        "batch_id": batch_id,
        "status": result.result.type,
        "json": None,
        "checks": None,
        "input_tokens": None,
        "output_tokens": None,
        "cache_read_tokens": None,
        "cache_write_tokens": None,
        "cost_usd": None,
        "truncated": truncated,
        "error": None,
    }
    usage_row = None
    if result.result.type == "succeeded":
        msg = result.result.message
        row["model"] = getattr(msg, "model", None) or model
        usage = getattr(msg, "usage", None)
        cost, usage_row = cost_of(row["model"], usage)
        row["cost_usd"] = cost
        row["input_tokens"] = usage_row.input_token_count
        row["output_tokens"] = usage_row.output_token_count
        row["cache_read_tokens"] = usage_row.cached_input_token_count
        row["cache_write_tokens"] = usage_row.cache_write_token_count
        text = "".join(
            getattr(b, "text", "")
            for b in msg.content or []
            if getattr(b, "type", "") == "text"
        )
        if msg.stop_reason == "refusal":
            row["status"] = "refused"
        elif msg.stop_reason == "max_tokens":
            row["status"] = "max_tokens"
        elif text_row is None or not text_row.get("content"):
            row["status"] = "no_transcript"
        else:
            try:
                data = parse_answer(text)
            except ValueError as err:
                row["status"], row["error"] = "invalid", f"not JSON: {err}"
            else:
                errors = schema_errors(data, schema)
                if errors:
                    row["status"], row["error"] = "invalid", "; ".join(errors)[:2000]
                else:
                    cleaned, checks = clean_digest(
                        data, text_row["content"], seeds, text_row.get("segments")
                    )
                    row["status"] = "ok"
                    row["json"] = json.dumps(cleaned, ensure_ascii=False)
                    row["checks"] = json.dumps(checks)
    else:
        err = getattr(result.result, "error", None)
        inner = getattr(err, "error", err)
        if inner is not None:
            row["error"] = (
                f"{getattr(inner, 'type', '')}: {getattr(inner, 'message', '')}".strip(
                    ": "
                )
            )
    return row, usage_row


def collect(
    args: argparse.Namespace, *, conn: Any = None, client: Any = None
) -> dict[str, Any]:
    """Store every ended batch not yet collected; with ``--poll-seconds``, wait until none is left."""
    from llm.usage.calls import record_llm_call

    seeds = load_seeds()
    own = conn is None
    conn = conn or connect(args.database_url)
    if client is None:
        import anthropic

        client = anthropic.Anthropic()
    summary: dict[str, Any] = {"batches": 0, "still_processing": 0, "rows": {}}
    try:
        ensure_tables(conn)
        while True:
            with conn.cursor() as cur:
                cur.execute(
                    f"SELECT batch_id, prompt_version, model, truncated_ids FROM {BATCH_TABLE} "
                    "WHERE collected_at IS NULL ORDER BY submitted_at"
                )
                pending = cur.fetchall()
            summary["still_processing"] = 0
            for batch_id, version, model, truncated_ids in pending:
                batch = client.messages.batches.retrieve(batch_id)
                with conn.cursor() as cur:
                    cur.execute(
                        f"UPDATE {BATCH_TABLE} SET processing_status = %s WHERE batch_id = %s",
                        [batch.processing_status, batch_id],
                    )
                conn.commit()
                if batch.processing_status != "ended":
                    summary["still_processing"] += 1
                    logger.info(
                        "Batch {} is {} ({})",
                        batch_id,
                        batch.processing_status,
                        batch.request_counts,
                    )
                    continue
                schema = _schema_for(version, model, seeds)
                results = list(client.messages.batches.results(batch_id))
                texts = fetch_texts(
                    conn, [event_document_id_of(r.custom_id) for r in results]
                )
                cut = set(truncated_ids or [])
                counts: dict[str, int] = {}
                logged: list[tuple[dict[str, Any], Any]] = []
                with conn.cursor() as cur:
                    for result in results:
                        doc_id = event_document_id_of(result.custom_id)
                        row, usage = result_row(
                            result,
                            batch_id=batch_id,
                            version=version,
                            model=model,
                            text_row=texts.get(doc_id),
                            seeds=seeds,
                            schema=schema,
                            truncated=doc_id in cut,
                        )
                        cur.execute(UPSERT_SQL, row)
                        counts[row["status"]] = counts.get(row["status"], 0) + 1
                        if usage is not None:
                            logged.append((row, usage))
                    cur.execute(
                        f"UPDATE {BATCH_TABLE} SET collected_at = now() WHERE batch_id = %s",
                        [batch_id],
                    )
                conn.commit()
                # Usage only after the commit: a crash before it leaves the batch uncollected, and a re-run must not
                # log the same tokens twice.
                for row, usage in logged:
                    try:
                        record_llm_call(
                            provider="anthropic",
                            model=row["model"],
                            usage=usage,
                            is_ok=row["status"] == "ok",
                            error_type=None if row["status"] == "ok" else row["status"],
                            api_mode="batch",
                            stage="meeting_digest",
                            video_id=row["video_id"],
                        )
                    except Exception as exc:  # noqa: BLE001 - usage logging never loses a stored answer
                        logger.warning("Usage row not written: {}", exc)
                summary["batches"] += 1
                for k, v in counts.items():
                    summary["rows"][k] = summary["rows"].get(k, 0) + v
                spent, _ = committed_usd(conn, version)
                logger.success(
                    "Collected batch {}: {}; {} has cost ${:,.4f} so far",
                    batch_id,
                    counts,
                    version,
                    spent,
                )
            if not summary["still_processing"] or args.poll_seconds <= 0:
                break
            logger.info(
                "{} batch(es) still processing; next look in {}s",
                summary["still_processing"],
                args.poll_seconds,
            )
            time.sleep(args.poll_seconds)
        mtd = month_to_date_claude_usd()
        summary["claude_month_to_date_usd"] = mtd
        if mtd is not None:
            logger.info(
                "Claude spend this month, all stages (usage log): ${:,.2f}", mtd
            )
        return summary
    finally:
        if own:
            conn.close()


def _schema_for(version: str, model: str, seeds: Seeds) -> dict[str, Any]:
    """The schema a batch was sent with. The current one when the version matches; a batch of an older version is
    checked against the current schema too (its answers matched its own schema on the API side), with a warning."""
    file_version, template = load_template()
    system = build_system(seeds, template)
    schema = response_schema(seeds)
    if prompt_version(file_version, system, schema, model) != version:
        logger.warning(
            "Batch of prompt version {} is checked against the current schema", version
        )
    return schema


# --- CLI --------------------------------------------------------------------------------------------------------


def _date(value: str) -> date:
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.meeting_digest",
        description="Haiku 5.5 digest of each text transcript: summary, decisions, topics, for and against (#3556).",
    )
    sub = ap.add_subparsers(dest="command", required=True)

    def selection(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--limit", type=int, default=500, help="most meetings (default 500)"
        )
        p.add_argument(
            "--since",
            type=_date,
            default=None,
            help="only meetings on or after this date (YYYY-MM-DD)",
        )
        p.add_argument("--state", default=None, help="only this 2-letter state")
        p.add_argument(
            "--include-summarized",
            action="store_true",
            help="also meetings that already have a summary",
        )
        p.add_argument(
            "--prompt-version",
            default=None,
            help="default: digest-v<N>-<hash of prompt, seeds, model>",
        )
        p.add_argument("--model", default=MODEL)
        p.add_argument(
            "--output-tokens",
            type=int,
            default=DEFAULT_OUTPUT_TOKENS,
            help=f"output tokens assumed per meeting until 50 answers of this version give a mean (default "
            f"{DEFAULT_OUTPUT_TOKENS}); submit uses the larger of the two",
        )
        p.add_argument("--database-url", default="")

    e = sub.add_parser(
        "estimate",
        help="project the cost with count_tokens on a sample (free; sends no paid request)",
    )
    selection(e)
    e.add_argument(
        "--sample",
        type=int,
        default=20,
        help="meetings to count tokens on (default 20)",
    )
    s = sub.add_parser("submit", help="create Message Batches under the cap")
    selection(s)
    s.add_argument(
        "--cap-usd",
        type=float,
        required=True,
        help="most this prompt version may cost in total",
    )
    s.add_argument(
        "--chars-per-token",
        type=float,
        default=CHARS_PER_TOKEN,
        help=f"default {CHARS_PER_TOKEN} (errs high)",
    )
    s.add_argument(
        "--dry-run", action="store_true", help="plan and price; send nothing"
    )
    c = sub.add_parser("collect", help="store the answers of every ended batch")
    c.add_argument(
        "--poll-seconds",
        type=int,
        default=0,
        help="wait and look again until no batch is left",
    )
    c.add_argument("--database-url", default="")
    t = sub.add_parser(
        "ensure-tables", help="create the bronze tables if they don't exist"
    )
    t.add_argument("--database-url", default="")
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "ensure-tables":
        conn = connect(args.database_url)
        try:
            ensure_tables(conn)
        finally:
            conn.close()
        logger.success("{} and {} exist", BATCH_TABLE, DIGEST_TABLE)
        return 0
    if getattr(args, "limit", 1) <= 0:
        raise SystemExit("--limit must be positive")
    if args.command == "estimate":
        out = estimate(args)
    elif args.command == "submit":
        if args.cap_usd <= 0:
            raise SystemExit("--cap-usd must be positive")
        try:
            out = submit(args)
        except CapExceeded as err:
            logger.error("{}", err)
            return 2
    else:
        out = collect(args)
    print(json.dumps(out, indent=2, default=str))
    return 2 if out.get("stopped_at_cap") else 0


if __name__ == "__main__":
    raise SystemExit(main())
