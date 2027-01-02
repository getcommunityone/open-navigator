"""Why a public speaker was for or against a topic question: a text-only Haiku tag per side (#3566).

Pass 2 keeps each public side with a 5 to 30 word quote, and about half of those quotes only state a position. This step
reads the speaker's own run of turns around the side's turn (``public.meeting_reading_turn``, the served, name-filtered
transcript; never audio) and tags the side with one or two reasons from the question's and side's fixed list
(``dbt_project/seeds/question_reason.csv``, served as ``topic_question_reason``). It never re-judges the side.

Code checks every answer before it is kept (:func:`check_answer`):

- a slug that is not on that question's and side's active list is rejected: the reason becomes ``other`` and the slug is
  logged in ``dropped``;
- an evidence quote is kept only when its words are found, in order, in one of the speaker's turns sent; the quote stored
  is the turn's own text for that span, so dbt can find it again word for word. A quote that isn't there is dropped and
  the reason is kept without one;
- at most two reasons; ``no_reason_given`` and ``off_topic`` only when no reason was given;
- ``cause`` and ``moral_evaluation`` (#3595, steps 2 and 3 of a frame: what the speaker says causes the problem or what
  the policy will cause, and the speaker's judgment, one short plain sentence each) are kept only when the main reason's
  evidence quote passed the verbatim check above; otherwise both are dropped (logged in ``dropped``). Either is null
  when the speaker gave none, and one holding a bracket (a ``[name]`` redaction) is dropped.

Each checked tag is one JSON line in ``data/cache/side_reasons/`` (``llm.claude.load_side_reasons`` copies them to
bronze; dbt does the rest). A side already tagged under this classifier version and list version is never sent again.

Cost: ``count_tokens`` (free) sizes every prompt first. ``--dry-run`` stops there and prints the estimate; nothing is
sent. Otherwise each call's worst case (prompt at the input rate, output at its cap, one retry) is reserved on disk
before the call and checked against ``--cap-usd`` together with what earlier runs already paid for these sides.

Usage::

    python -m llm.claude.side_reasons --question license-plate-readers.q-cameras --dry-run
    python -m llm.claude.side_reasons --check-set --cap-usd 0.10          # the pilot on the check set
    python -m llm.claude.side_reasons --all --cap-usd 1.00                # every public for/against side
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import threading
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

#: v2 (#3595) adds cause and moral_evaluation; v3 (#6027) adds representing_organization, representative_role,
#: and org_evidence_quote so speaking businesses (including local businesses) and organizations are linked on the record.
CLASSIFIER_VERSION = "side-reasons-v3"
DEFAULT_MODEL = "claude-haiku-5-5"
#: Output cap per call, thinking included; the cost cap reserves it, so the estimate is an upper bound.
#: Haiku 5.5 adaptive thinking (effort="low") + JSON exceeds 600 tokens (453/527 truncated in #5974).
MAX_OUTPUT_TOKENS = 1600
#: Typical output of one answer (thinking + JSON on Haiku 5.5), for the dry-run's expected (not worst) cost.
TYPICAL_OUTPUT_TOKENS = 550
#: The speaker's run of turns sent, at most this many characters, centred on the side's own turn.
SPEECH_CHARS = 2_500
MAX_REASONS = 2
QUOTE_MIN_WORDS = 5
QUOTE_MAX_WORDS = 30
OTHER_TEXT_MAX_WORDS = 8
#: Most words kept in a cause or a moral evaluation (one short plain sentence).
FRAME_TEXT_MAX_WORDS = 20
RETRIES = 1

KINDS = ("reason", "other", "no_reason_given", "off_topic")
SPEAKER_CHECKS = ("resident", "applicant_or_agent", "official_or_staff", "unclear")
OFF_TOPIC = ("other_question", "procedure", "not_about_it")
REPRESENTATIVE_ROLES = frozenset(
    {
        "owner",
        "executive",
        "employee",
        "attorney",
        "engineer",
        "consultant",
        "spokesperson",
        "member",
        "representative",
    }
)
_GENERIC_ORG_NAMES = frozenset(
    {
        "the applicant",
        "applicant",
        "petitioner",
        "the petitioner",
        "the developer",
        "developer",
        "property owner",
        "the property owner",
        "a business",
        "local business",
        "small business",
        "the city",
        "city",
        "the county",
        "county",
        "city council",
        "town council",
        "county commission",
        "the town",
        "the state",
        "public",
        "the public",
        "residents",
        "neighbors",
    }
)
ORG_NAME_MAX_CHARS = 120

DEFAULT_REASONS = Path("dbt_project/seeds/question_reason.csv")
DEFAULT_OUT_DIR = Path("data/cache/side_reasons")
CHECK_SET = Path(__file__).with_name("side_reasons_check_set.tsv")


# --- The reason lists --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Reason:
    reason_id: str
    proposition_slug: str
    side: str
    reason_slug: str
    label: str
    include_rule: str
    exclude_rule: str


@dataclass
class ReasonList:
    """One question's and side's active reasons, in display order, and the list version they carry."""

    proposition_slug: str
    side: str
    reasons: list[Reason] = field(default_factory=list)
    list_version: int = 1

    @property
    def slugs(self) -> set[str]:
        return {r.reason_slug for r in self.reasons}


def load_reason_lists(
    path: Path = DEFAULT_REASONS,
) -> dict[tuple[str, str], ReasonList]:
    """The active reasons per (proposition_slug, side) from the seed (retired rows are left out)."""
    lists: dict[tuple[str, str], ReasonList] = {}
    with Path(path).open(newline="", encoding="utf-8") as fh:
        rows = sorted(
            csv.DictReader(fh),
            key=lambda r: (r["proposition_slug"], r["side"], int(r["display_order"])),
        )
    for r in rows:
        key = (r["proposition_slug"], r["side"])
        rl = lists.setdefault(key, ReasonList(*key))
        rl.list_version = max(rl.list_version, int(r.get("list_version") or 1))
        if (r.get("retired_on") or "").strip():
            continue
        rl.reasons.append(
            Reason(
                reason_id=r["reason_id"],
                proposition_slug=r["proposition_slug"],
                side=r["side"],
                reason_slug=r["reason_slug"],
                label=r["label"],
                include_rule=r["include_rule"],
                exclude_rule=r.get("exclude_rule") or "",
            )
        )
    return lists


# --- Sides and the speaker's turns -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Turn:
    turn_id: str
    turn_no: int
    speaker_label: str
    text: str | None
    start_seconds: int | None = None


@dataclass(frozen=True)
class Side:
    meeting_reading_side_id: str
    video_id: str
    proposition_slug: str
    side: str
    turn_id: str
    speaker_label: str
    quote: str | None
    question_label: str
    side_label: str
    speaker_group: str = "public"


def speech_window(
    turns: Sequence[Turn],
    turn_id: str,
    speaker_label: str,
    max_chars: int = SPEECH_CHARS,
) -> list[Turn]:
    """The speaker's unbroken run of turns around ``turn_id`` (same speaker label, stopping at anyone else), in time
    order, cut to about ``max_chars`` by adding turns nearest the side's own turn first. Turns with no served text (held
    back by the name filter) stay in the run but are not sent. Empty when the turn is not in ``turns``."""
    ordered = sorted(turns, key=lambda t: t.turn_no)
    at = next((i for i, t in enumerate(ordered) if t.turn_id == turn_id), None)
    if at is None:
        return []
    lo = at
    while lo > 0 and ordered[lo - 1].speaker_label == speaker_label:
        lo -= 1
    hi = at
    while hi + 1 < len(ordered) and ordered[hi + 1].speaker_label == speaker_label:
        hi += 1
    run = ordered[lo : hi + 1]
    centre = at - lo
    picked: set[int] = set()
    used = 0
    for d in range(len(run)):
        for j in sorted({centre - d, centre + d}):
            if 0 <= j < len(run) and run[j].text:
                size = len(run[j].text or "")
                if picked and used + size > max_chars:
                    continue
                picked.add(j)
                used += size
    return [run[j] for j in sorted(picked)]


# --- Prompt ------------------------------------------------------------------------------------------------------


def build_system(
    question_label: str, for_label: str, against_label: str, lists: Sequence[ReasonList]
) -> str:
    """The fixed instructions plus this question's two reason lists: the same bytes for every side of the question,
    so the API can cache them."""

    def block(rl: ReasonList) -> str:
        name = for_label if rl.side == "for" else against_label
        lines = [f'Reasons on the "{rl.side}" side ({name}):']
        for r in rl.reasons:
            rule = f"{r.include_rule}" + (
                f" Not: {r.exclude_rule}" if r.exclude_rule else ""
            )
            lines.append(f"- {r.reason_slug}: {r.label}. {rule}")
        return "\n".join(lines)

    lists_text = "\n\n".join(block(rl) for rl in lists)
    return f"""You tag WHY a speaker (a member of the public or a local official) took a side at a local government meeting. The question is whether to
{question_label}. "for" means {for_label}; "against" means {against_label}.

You get the side the speaker already took (do not change it), the short quote that showed it, and the speaker's own turns
around it, each starting with its turn id in brackets. Transcripts are automatic: words can be misheard. A word in
[brackets] such as [name] was removed for privacy.

{lists_text}

Rules:
- Pick at most {MAX_REASONS} reasons, from the list for the speaker's side only, the main one first. Use a reason only when
  the speaker says it in these turns. Do not infer a reason from the side alone.
- If the speaker gives a reason that is not on the list, use kind "other" with other_text: the reason in at most
  {OTHER_TEXT_MAX_WORDS} plain, neutral words.
- If the speaker only states the side ("I support the moratorium", "please vote no"), use kind "no_reason_given".
- If the turns are not about this question at all, use kind "off_topic" with off_topic one of {", ".join(OFF_TOPIC)}.
- For each reason give evidence_quote: {QUOTE_MIN_WORDS} to {QUOTE_MAX_WORDS} consecutive words copied exactly from ONE
  turn, the words that give the reason, and that turn's id as evidence_turn_id.
- cause: what THIS speaker says is causing the problem, or what the policy will cause, in one short plain sentence
  (at most {FRAME_TEXT_MAX_WORDS} words), in their own direction ("The cameras keep a record of everyone, not just
  suspects."). null when the speaker names no cause.
- moral_evaluation: THIS speaker's judgment of it, good or bad, fair or unfair, in one short plain sentence (at most
  {FRAME_TEXT_MAX_WORDS} words), in their direction ("Tracking everyone who drives through town is wrong."). null when
  the speaker makes no judgment. Never add a judgment, cause or fact the speaker did not give; never name anyone; no
  numbers the speaker did not say; never mention the speaker's own health, family, money, home or other personal
  details. Both must be supported by the main reason's evidence_quote.
- speaker_check says who is speaking: "resident" (a member of the public speaking for themselves or neighbours),
  "applicant_or_agent" (the applicant, owner, developer, company, or someone speaking on their behalf),
  "official_or_staff" (an elected official, staff or consultant presenting), or "unclear". Judge only from the words.
- representing_organization: the specific named business, local business (shop, restaurant, contractor, local developer),
  company, vendor, chamber of commerce, law firm, nonprofit, or organization ONLY when the speaker explicitly states on
  the record that they own, operate, represent, or speak on behalf of it (for example "I own Joe's Hardware",
  "representing Flock Safety", "on behalf of the Downtown Merchants Association"). Strictly null for private residents
  speaking for themselves (never infer an employer or workplace), null for generic labels like "the applicant" or
  "the city", and null for sitting public officials speaking for the government.
- representative_role: when representing_organization is set, one of {", ".join(sorted(REPRESENTATIVE_ROLES))}; else null.
- org_evidence_quote: when representing_organization is set, {QUOTE_MIN_WORDS} to {QUOTE_MAX_WORDS} consecutive words
  copied exactly from ONE turn proving they own or speak on behalf of that organization; else null.
- Never guess a person's traits, health, religion, origin or motives. Tag what was said, not who said it.

Return ONLY one JSON object, no markdown fences:
{{"reasons": [{{"kind": "reason"|"other"|"no_reason_given"|"off_topic", "slug": str|null, "other_text": str|null,
"off_topic": str|null, "evidence_quote": str|null, "evidence_turn_id": str|null}}], "cause": str|null,
"moral_evaluation": str|null, "speaker_check": str, "representing_organization": str|null,
"representative_role": str|null, "org_evidence_quote": str|null}}"""


def build_system_blocks(system: str) -> list[dict[str, Any]]:
    """The instructions as one block marked ``cache_control`` (the cached prefix)."""
    return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]


def build_user(side: Side, window: Sequence[Turn]) -> str:
    turns = "\n".join(f"[{t.turn_id}] {t.text}" for t in window if t.text)
    quote = side.quote or "(the quote is held back for privacy)"
    group = f"Speaker group: {side.speaker_group}\n" if side.speaker_group != "public" else ""
    return f'{group}Side taken: {side.side} ({side.side_label})\nQuote that showed it: "{quote}"\n\nThe speaker\'s turns:\n{turns}'


# --- Checking the answer -----------------------------------------------------------------------------------------


def parse_reply(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the reply")
    data = json.loads(cleaned[start : end + 1])
    if not isinstance(data, dict) or not isinstance(data.get("reasons"), list):
        raise ValueError("the reply has no reasons list")  # noqa: TRY004 - callers catch ValueError
    return data


_WORD = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z0-9]+)*")


def find_verbatim(quote: str, window: Sequence[Turn]) -> tuple[str, Turn] | None:
    """The span of a turn whose words are the quote's words in order (case, punctuation and spacing aside), as the
    turn's own text, with that turn. ``None`` when no turn holds it or the quote is not 5 to 30 words."""
    words = [w.lower().replace("’", "'") for w in _WORD.findall(quote or "")]
    if not (QUOTE_MIN_WORDS <= len(words) <= QUOTE_MAX_WORDS):
        return None
    for t in window:
        if not t.text:
            continue
        tokens = [
            (m.group(0).lower().replace("’", "'"), m.start(), m.end())
            for m in _WORD.finditer(t.text)
        ]
        for i in range(len(tokens) - len(words) + 1):
            if all(tokens[i + k][0] == words[k] for k in range(len(words))):
                return t.text[tokens[i][1] : tokens[i + len(words) - 1][2]], t
    return None


def _short(text: Any, max_words: int) -> str | None:
    words = str(text or "").split()
    return " ".join(words[:max_words]) or None


def _is_unsafe(text: str) -> bool:
    """Exclude unsafe/explicit third-party text (#4997). Fails closed if safety module is unavailable."""
    try:
        from api.content_safety import is_unsafe_speech

        return bool(is_unsafe_speech(text))
    except ImportError:
        return True


def _clean_org_name(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = " ".join(value.split()).strip(" \"'.,;:")
    if not cleaned or len(cleaned) > ORG_NAME_MAX_CHARS:
        return None
    if "[" in cleaned or "]" in cleaned:
        return None
    if cleaned.lower() in _GENERIC_ORG_NAMES:
        return None
    if _is_unsafe(cleaned):
        return None
    return cleaned


def _check_org_attribution(
    data: dict[str, Any], speaker_check: str, window: Sequence[Turn], dropped: list[dict[str, Any]]
) -> tuple[str | None, str | None, str | None, str | None]:
    raw_org = data.get("representing_organization")
    if speaker_check == "official_or_staff":
        if raw_org:
            dropped.append({"why": "organization ignored for official_or_staff"})
        return None, None, None, None
    org = _clean_org_name(raw_org)
    if not org:
        if isinstance(raw_org, str) and raw_org.strip():
            dropped.append(
                {
                    "why": "organization rejected as generic, redacted, or unsafe",
                    "representing_organization": raw_org.strip()[:120],
                }
            )
        return None, None, None, None
    raw_role = data.get("representative_role")
    role = (
        raw_role.strip().lower()
        if isinstance(raw_role, str) and raw_role.strip().lower() in REPRESENTATIVE_ROLES
        else None
    )
    raw_org_quote = data.get("org_evidence_quote")
    found = find_verbatim(str(raw_org_quote), window) if raw_org_quote else None
    if not found:
        dropped.append(
            {
                "why": "organization without verbatim evidence quote",
                "representing_organization": org,
            }
        )
        return None, None, None, None
    matched_quote, turn = found
    if "[name]" in matched_quote.lower() or _is_unsafe(matched_quote):
        dropped.append(
            {
                "why": "organization evidence quote redacted or unsafe",
                "representing_organization": org,
            }
        )
        return None, None, None, None
    return org, role, matched_quote, turn.turn_id


def check_answer(
    data: dict[str, Any], reason_list: ReasonList, window: Sequence[Turn]
) -> dict[str, Any]:
    """The answer as the tag that is stored: ``{"reasons": [...], "speaker_check": str, "cause": str|None,
    "moral_evaluation": str|None, "representing_organization": str|None, "representative_role": str|None,
    "org_evidence_quote": str|None, "org_evidence_turn_id": str|None, "dropped": [...]}``.

    Each kept reason has rank, kind, reason_id, reason_slug, other_text, off_topic_slug, evidence_quote,
    evidence_turn_id and evidence_start_seconds. An off-list slug becomes ``other``; a quote not found verbatim is
    dropped; no_reason_given and off_topic are kept only when no reason is. cause and moral_evaluation are kept only
    when the main (rank 1) reason is a reason or other with a verbatim evidence quote (#3595).
    representing_organization (#6027) is kept only with a verbatim org_evidence_quote from the speaker's turns."""
    dropped: list[dict[str, Any]] = []
    by_slug = {r.reason_slug: r for r in reason_list.reasons}
    kept: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in data.get("reasons") or []:
        if not isinstance(item, dict):
            dropped.append({"why": "not an object", "item": str(item)[:200]})
            continue
        kind = item.get("kind") if item.get("kind") in KINDS else None
        slug = (item.get("slug") or "").strip() or None
        if kind is None:
            kind = "reason" if slug else "other"
        row: dict[str, Any] = {
            "kind": kind,
            "reason_id": None,
            "reason_slug": None,
            "other_text": None,
            "off_topic_slug": None,
            "evidence_quote": None,
            "evidence_turn_id": None,
            "evidence_start_seconds": None,
        }
        if kind == "reason":
            if slug in by_slug:
                row["reason_id"], row["reason_slug"] = by_slug[slug].reason_id, slug
            else:
                dropped.append({"why": "slug not on the list", "slug": slug})
                row["kind"] = "other"
                row["other_text"] = _short(
                    item.get("other_text") or (slug or "").replace("-", " "),
                    OTHER_TEXT_MAX_WORDS,
                )
        elif kind == "other":
            row["other_text"] = _short(item.get("other_text"), OTHER_TEXT_MAX_WORDS)
        elif kind == "off_topic":
            row["off_topic_slug"] = (
                item.get("off_topic")
                if item.get("off_topic") in OFF_TOPIC
                else "not_about_it"
            )
        if row["kind"] in ("reason", "other"):
            quote = item.get("evidence_quote")
            found = find_verbatim(str(quote), window) if quote else None
            if found:
                row["evidence_quote"], turn = found
                row["evidence_turn_id"], row["evidence_start_seconds"] = (
                    turn.turn_id,
                    turn.start_seconds,
                )
            elif quote:
                dropped.append(
                    {
                        "why": "evidence not verbatim in the turns",
                        "quote": str(quote)[:300],
                    }
                )
        key = (
            row["reason_id"]
            or f"{row['kind']}:{row['other_text'] or row['off_topic_slug'] or ''}"
        )
        if key in seen:
            continue
        seen.add(key)
        kept.append(row)
    given = [r for r in kept if r["kind"] in ("reason", "other")]
    if given:
        kept = given
    elif any(r["kind"] == "off_topic" for r in kept):
        kept = [next(r for r in kept if r["kind"] == "off_topic")]
    else:
        kept = [{**_empty_reason(), "kind": "no_reason_given"}]
    kept = kept[:MAX_REASONS]
    for rank, r in enumerate(kept, 1):
        r["rank"] = rank
    check = (
        data.get("speaker_check")
        if data.get("speaker_check") in SPEAKER_CHECKS
        else "unclear"
    )
    cause, moral = (
        frame_text(data.get("cause")),
        frame_text(data.get("moral_evaluation")),
    )
    main = kept[0]
    if (cause or moral) and not (
        main["kind"] in ("reason", "other") and main["evidence_quote"]
    ):
        dropped.append(
            {
                "why": "cause and judgment without a verbatim evidence quote",
                "cause": cause,
                "moral_evaluation": moral,
            }
        )
        cause = moral = None
    org, org_role, org_quote, org_turn_id = _check_org_attribution(
        data, check, window, dropped
    )
    return {
        "reasons": kept,
        "speaker_check": check,
        "cause": cause,
        "moral_evaluation": moral,
        "representing_organization": org,
        "representative_role": org_role,
        "org_evidence_quote": org_quote,
        "org_evidence_turn_id": org_turn_id,
        "dropped": dropped,
    }


def frame_text(value: Any) -> str | None:
    """A cause or moral evaluation as stored: one line, at most FRAME_TEXT_MAX_WORDS words, or None when empty, not a
    string, or holding a bracketed redaction such as ``[name]`` (it would show a held-back name's place)."""
    if not isinstance(value, str):
        return None
    words = value.split()
    if not words or any("[" in w or "]" in w for w in words):
        return None
    text = " ".join(words[:FRAME_TEXT_MAX_WORDS])
    if len(words) > FRAME_TEXT_MAX_WORDS:
        text = text.rstrip(",;:") + "..."
    return text


def _empty_reason() -> dict[str, Any]:
    return {
        "kind": "no_reason_given",
        "reason_id": None,
        "reason_slug": None,
        "other_text": None,
        "off_topic_slug": None,
        "evidence_quote": None,
        "evidence_turn_id": None,
        "evidence_start_seconds": None,
    }


def tag_row(
    side: Side, tag: dict[str, Any], *, list_version: int, model: str, cost_usd: float
) -> dict[str, Any]:
    """One JSON line for ``data/cache/side_reasons`` (the loader copies it to bronze as written)."""
    return {
        "meeting_reading_side_id": side.meeting_reading_side_id,
        "video_id": side.video_id,
        "proposition_slug": side.proposition_slug,
        "side": side.side,
        "list_version": list_version,
        "classifier_version": CLASSIFIER_VERSION,
        "model": model,
        "tagged_at": datetime.now(UTC).isoformat(),
        "tag": tag,
        "cost_usd": round(cost_usd, 6),
    }


# --- The warehouse (read-only, the public schema) ----------------------------------------------------------------


_SIDES_SQL = """
    SELECT s.meeting_reading_side_id, s.video_id, s.proposition_slug, s.side, s.turn_id, s.speaker_label,
           s.quote_served, q.label, q.for_label, q.against_label, s.speaker_group
    FROM public.meeting_reading_side s
    JOIN public.topic_question q ON q.proposition_slug = s.proposition_slug
    WHERE s.speaker_group = ANY(%(groups)s::text[]) AND s.side IN ('for', 'against')
      AND (%(questions)s::text[] IS NULL OR s.proposition_slug = ANY(%(questions)s::text[]))
      AND (%(ids)s::text[] IS NULL OR s.meeting_reading_side_id = ANY(%(ids)s::text[]))
    ORDER BY s.proposition_slug, s.video_id, s.start_seconds NULLS LAST, s.meeting_reading_side_id
"""

_TURNS_SQL = """
    SELECT video_id, turn_id, turn_no, speaker_label, text, start_seconds
    FROM public.meeting_reading_turn WHERE video_id = ANY(%s::text[])
"""


def database_url(explicit: str | None = None) -> str:
    if explicit:
        return explicit
    from llm.gemini.analyze_backlog import _resolve_database_url

    return _resolve_database_url("")


def load_sides(
    url: str,
    questions: Sequence[str] | None,
    side_ids: Sequence[str] | None,
    speaker_groups: Sequence[str] = ("public", "official"),
) -> tuple[list[Side], dict[str, list[Turn]]]:
    """The for/against sides asked for, and every served turn of their meetings."""
    import psycopg2

    conn = psycopg2.connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                _SIDES_SQL,
                {
                    "groups": list(speaker_groups),
                    "questions": list(questions) if questions else None,
                    "ids": list(side_ids) if side_ids else None,
                },
            )
            sides = [
                Side(
                    meeting_reading_side_id=r[0],
                    video_id=r[1],
                    proposition_slug=r[2],
                    side=r[3],
                    turn_id=r[4],
                    speaker_label=r[5],
                    quote=r[6],
                    question_label=r[7],
                    side_label=(r[8] if r[3] == "for" else r[9]) or r[3],
                    speaker_group=r[10] or "public",
                )
                for r in cur.fetchall()
            ]
            turns: dict[str, list[Turn]] = {}
            vids = sorted({s.video_id for s in sides})
            if vids:
                cur.execute(_TURNS_SQL, (vids,))
                for vid, tid, no, label, text, start in cur.fetchall():
                    turns.setdefault(vid, []).append(
                        Turn(tid, int(no), label, text, start)
                    )
    finally:
        conn.close()
    return sides, turns


def question_labels(url: str) -> dict[str, tuple[str, str, str]]:
    import psycopg2

    conn = psycopg2.connect(url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT proposition_slug, label, for_label, against_label FROM public.topic_question"
            )
            return {
                r[0]: (r[1], r[2] or "for", r[3] or "against") for r in cur.fetchall()
            }
    finally:
        conn.close()


def check_set_side_ids(path: Path = CHECK_SET) -> list[str]:
    with Path(path).open(newline="", encoding="utf-8") as fh:
        return [
            r["meeting_reading_side_id"]
            for r in csv.DictReader(fh, delimiter="\t")
            if r.get("meeting_reading_side_id")
        ]


# --- Cost and the paid call --------------------------------------------------------------------------------------


class CapReached(RuntimeError):
    """The next call's worst case would pass ``--cap-usd``; nothing was sent."""


def worst_case_usd(model: str, tokens: int, prefix_tokens: int) -> float:
    from llm.claude import meeting_pass2 as p2

    one = p2.estimate_usd(
        model, tokens, output_tokens=MAX_OUTPUT_TOKENS, cache_write_tokens=prefix_tokens
    )
    return round((1 + RETRIES) * one, 6)


def expected_usd(model: str, tokens: int) -> float:
    from llm.claude import meeting_pass2 as p2

    return p2.estimate_usd(model, tokens, output_tokens=TYPICAL_OUTPUT_TOKENS)


def count_tokens(
    client: Any, model: str, system: list[dict[str, Any]], user_text: str
) -> int:
    """The prompt's size from ``count_tokens`` (free). Falls back to characters / 3.5 when it can't be counted."""
    try:
        counted = client.messages.count_tokens(
            model=model,
            system=system,
            messages=[{"role": "user", "content": user_text}],
        )
        return int(counted.input_tokens)
    except Exception as exc:  # noqa: BLE001 - an estimate never stops the dry run
        logger.warning("count_tokens failed ({}); estimating from characters", exc)
        return int((len(system[0]["text"]) + len(user_text)) / 3.5) + 20


def tagged_keys(out_dir: Path) -> dict[tuple[str, int], float]:
    """(side id, list version) already tagged under this classifier version, with what each cost, from disk."""
    done: dict[tuple[str, int], float] = {}
    for f in sorted(Path(out_dir).glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("classifier_version") == CLASSIFIER_VERSION:
                done[(row["meeting_reading_side_id"], int(row["list_version"]))] = (
                    float(row.get("cost_usd") or 0)
                )
    return done


def pending_on_disk(out_dir: Path) -> float:
    """What leftover reservations of a crashed run may have cost (unsettled requests at their worst case)."""
    total = 0.0
    for f in Path(out_dir).glob(f"{CLASSIFIER_VERSION}-*-pending.json"):
        try:
            rec = json.loads(f.read_text())
            total += int(rec.get("requests") or 0) * float(
                rec.get("worst_usd_per_request") or 0
            )
            total += float(rec.get("paid_usd") or 0)
        except (OSError, ValueError, TypeError, AttributeError) as err:
            raise RuntimeError(f"unreadable pending request file {f}: {err}") from err
    return round(total, 6)


def call_tagger(
    client: Any,
    model: str,
    system: list[dict[str, Any]],
    user_text: str,
    prompt_tokens: int,
    prefix_tokens: int,
    pending: Any,
    side_id: str,
) -> dict[str, Any]:
    """One tag call: a dropped connection or an unparseable reply is retried once. Every attempt that may have been
    billed is counted (its usage, else its worst case). Returns ``text``, ``cost_usd``, ``error``."""
    import anthropic

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import call_claude_analysis
    from llm.usage.calls import record_llm_call

    total, attempts = 0.0, 0
    text, error = "", None
    while True:
        attempts += 1
        usage, error, text = None, None, ""
        retryable_status = False
        pending.sent()
        try:
            result = call_claude_analysis(
                model=model,
                system=system,
                user_text=user_text,
                max_tokens=MAX_OUTPUT_TOKENS,
                effort="low",
                cache=False,
                max_prompt_tokens=0,  # counted already
                client=client,
            )
            text, usage = result.text, result.usage
        except anthropic.APIError as err:
            error = f"{type(err).__name__}: {getattr(err, 'message', err)}"
            retryable_status = isinstance(err, anthropic.RateLimitError) or getattr(err, "status_code", None) in (429, 529)
        except Exception as err:  # noqa: BLE001 - refusal, truncation or empty answer: keep what it cost
            error = f"{type(err).__name__}: {err}"
            usage = getattr(err, "usage", None)
            text = getattr(err, "text", "") or ""
        cost = p2.cost_usd(model, usage)
        if cost is None:
            cost = p2.estimate_usd(
                model,
                prompt_tokens,
                output_tokens=MAX_OUTPUT_TOKENS,
                cache_write_tokens=prefix_tokens,
            )
        total += cost
        pending.settled(cost)
        try:
            record_llm_call(
                provider="anthropic",
                model=model,
                usage=usage,
                is_ok=error is None,
                error_type=error.split(":")[0] if error else None,
                api_mode="interactive",
                stage="side_reasons",
            )
        except Exception as exc:  # noqa: BLE001 - usage logging must never lose the paid reply
            logger.warning("Usage row not written: {}", exc)
        if error is None:
            try:
                parse_reply(text)
            except ValueError:
                error = "unparseable reply"
        if (
            error
            and attempts <= RETRIES
            and (
                error == "unparseable reply"
                or "Connection" in error
                or "Timeout" in error
                or retryable_status
            )
        ):
            delay = (2.0 * attempts + random.uniform(0.0, 1.0)) if retryable_status else 1.0
            logger.warning("{}: attempt failed ({}); retrying once", side_id, error)
            time.sleep(delay)
            continue
        return {"text": text, "cost_usd": round(total, 6), "error": error}


# --- The run -----------------------------------------------------------------------------------------------------


@dataclass
class Job:
    side: Side
    system: list[dict[str, Any]]
    user_text: str
    reason_list: ReasonList
    window: list[Turn]
    tokens: int = 0


def plan_jobs(
    sides: Iterable[Side],
    turns: dict[str, list[Turn]],
    lists: dict[tuple[str, str], ReasonList],
    labels: dict[str, tuple[str, str, str]],
    done: dict[tuple[str, int], float],
) -> tuple[list[Job], dict[str, int]]:
    """The calls to make, and why the rest are skipped (no list, already tagged, no served turns)."""
    jobs: list[Job] = []
    skipped = {"no_reason_list": 0, "already_tagged": 0, "no_turns": 0}
    systems: dict[str, list[dict[str, Any]]] = {}
    for s in sides:
        rl = lists.get((s.proposition_slug, s.side))
        if rl is None or not rl.reasons:
            skipped["no_reason_list"] += 1
            continue
        if (s.meeting_reading_side_id, rl.list_version) in done:
            skipped["already_tagged"] += 1
            continue
        window = speech_window(turns.get(s.video_id, []), s.turn_id, s.speaker_label)
        if not window:
            skipped["no_turns"] += 1
            continue
        if s.proposition_slug not in systems:
            label, for_label, against_label = labels.get(
                s.proposition_slug, (s.question_label, "for", "against")
            )
            both = [
                x
                for x in (
                    lists.get((s.proposition_slug, "for")),
                    lists.get((s.proposition_slug, "against")),
                )
                if x
            ]
            systems[s.proposition_slug] = build_system_blocks(
                build_system(label, for_label, against_label, both)
            )
        jobs.append(
            Job(s, systems[s.proposition_slug], build_user(s, window), rl, window)
        )
    return jobs, skipped


def run(
    ns: argparse.Namespace,
    *,
    client: Any = None,
    count_client: Any = None,
    data: tuple | None = None,
) -> int:
    """Exit codes: 0 done (or dry run); 2 stopped at the cap with sides left."""
    out_dir = Path(ns.out_dir)
    lists = load_reason_lists(Path(ns.reasons))
    side_ids = check_set_side_ids(Path(ns.check_set_file)) if ns.check_set else None
    questions = None if (ns.all or ns.check_set) else ns.question
    if data is None:
        url = database_url(ns.database_url)
        groups = [g.strip() for g in str(getattr(ns, "speaker_groups", "public,official")).split(",") if g.strip()]
        sides, turns = load_sides(url, questions, side_ids, speaker_groups=groups or ("public", "official"))
        labels = question_labels(url)
    else:
        sides, turns, labels = data
    if ns.limit:
        sides = sides[: ns.limit]
    done = tagged_keys(out_dir) if out_dir.exists() else {}
    jobs, skipped = plan_jobs(sides, turns, lists, labels, done)
    jobs.sort(key=lambda j: (j.side.proposition_slug, j.side.video_id, j.side.turn_id))
    logger.info("{:,} sides; {:,} to tag; skipped {}", len(sides), len(jobs), skipped)
    if not jobs:
        return 0
    workers = max(1, int(getattr(ns, "workers", 1)))
    if client is None and not ns.dry_run:
        import anthropic

        client = anthropic.Anthropic(
            max_retries=0
        )  # no SDK retries on the paid call: they would go uncounted
    if count_client is None:
        import anthropic

        count_client = anthropic.Anthropic(max_retries=2)  # counting tokens is free
    expected = worst = 0.0
    if workers > 1 and len(jobs) > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            counts = list(pool.map(lambda j: count_tokens(count_client, ns.model, j.system, j.user_text), jobs))
        for job, tok in zip(jobs, counts, strict=True):
            job.tokens = tok
            expected += expected_usd(ns.model, job.tokens)
            worst += worst_case_usd(ns.model, job.tokens, 0)
    else:
        for job in jobs:
            job.tokens = count_tokens(count_client, ns.model, job.system, job.user_text)
            expected += expected_usd(ns.model, job.tokens)
            worst += worst_case_usd(ns.model, job.tokens, 0)
    logger.info(
        "Estimate for {:,} sides on {} (workers={}): about ${:.4f} expected, ${:.4f} worst case ({:,} prompt tokens)",
        len(jobs), ns.model, workers, expected, worst, sum(j.tokens for j in jobs),
    )  # fmt: skip
    if ns.dry_run:
        logger.info("Dry run: nothing sent.")
        return 0
    from llm.claude import meeting_pass2 as p2
    from llm.gemini.audio_extract import PendingRequests

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = Path(ns.out) if ns.out else out_dir / f"{CLASSIFIER_VERSION}-{stamp}.jsonl"
    ids = {j.side.meeting_reading_side_id for j in jobs}
    spent = round(
        sum(c for (sid, _v), c in done.items() if sid in ids)
        + pending_on_disk(out_dir),
        6,
    )
    tagged = 0
    if workers <= 1 or len(jobs) <= 1:
        for n, job in enumerate(jobs, 1):
            prefix = min(job.tokens, len(job.system[0]["text"]) // 4)
            reserve = worst_case_usd(ns.model, job.tokens, prefix)
            if spent + reserve > ns.cap_usd:
                logger.error(
                    "Stopped at {} of {}: worst case ${:.5f} plus ${:.5f} spent is over the cap ${:.2f}",
                    n - 1, len(jobs), reserve, spent, ns.cap_usd,
                )  # fmt: skip
                return 2
            pending = PendingRequests(
                out_dir / f"{CLASSIFIER_VERSION}-{stamp}-pending.json",
                p2.estimate_usd(
                    ns.model,
                    job.tokens,
                    output_tokens=MAX_OUTPUT_TOKENS,
                    cache_write_tokens=prefix,
                ),
            )
            res = call_tagger(
                client,
                ns.model,
                job.system,
                job.user_text,
                job.tokens,
                prefix,
                pending,
                job.side.meeting_reading_side_id,
            )
            spent += res["cost_usd"]
            if res["error"]:
                logger.warning(
                    "{}: not tagged ({})", job.side.meeting_reading_side_id, res["error"]
                )
                pending.clear()
                continue
            tag = check_answer(parse_reply(res["text"]), job.reason_list, job.window)
            row = tag_row(
                job.side,
                tag,
                list_version=job.reason_list.list_version,
                model=ns.model,
                cost_usd=res["cost_usd"],
            )
            with out.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            pending.clear()  # the row now records the cost
            tagged += 1
        logger.success(
            "Tagged {:,} of {:,} sides into {}; ${:.4f} spent on these sides in total",
            tagged,
            len(jobs),
            out,
            spent,
        )
        return 0

    # All mutable state below (spent, in_flight_reserved, tagged, in_flight, out writes) runs on the main thread.
    lock = threading.Lock()
    in_flight_reserved = 0.0
    stopped_at_cap = False
    stop_reason: tuple[int, float, float] | None = None
    first_exc: BaseException | None = None
    in_flight: dict[Future[dict[str, Any]], tuple[Job, Any, float]] = {}

    def _settle(done_futs: Iterable[Future[dict[str, Any]]]) -> None:
        nonlocal spent, in_flight_reserved, tagged, first_exc
        for fut in done_futs:
            job, pending, reserve = in_flight.pop(fut)
            try:
                res = fut.result()
                with lock:
                    spent += res["cost_usd"]
                    if res["error"]:
                        logger.warning(
                            "{}: not tagged ({})", job.side.meeting_reading_side_id, res["error"]
                        )
                        pending.clear()
                        continue
                    tag = check_answer(parse_reply(res["text"]), job.reason_list, job.window)
                    row = tag_row(
                        job.side,
                        tag,
                        list_version=job.reason_list.list_version,
                        model=ns.model,
                        cost_usd=res["cost_usd"],
                    )
                    with out.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                    pending.clear()  # the row now records the cost
                    tagged += 1
            except Exception as exc:  # noqa: BLE001 - drain remaining paid futures before propagating
                logger.exception("{}: failed while settling result", job.side.meeting_reading_side_id)
                if first_exc is None:
                    first_exc = exc
            finally:
                with lock:
                    in_flight_reserved = max(0.0, in_flight_reserved - reserve)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for n, job in enumerate(jobs, 1):
            if first_exc is not None:
                break
            prefix = min(job.tokens, len(job.system[0]["text"]) // 4)
            reserve = worst_case_usd(ns.model, job.tokens, prefix)
            while True:
                while len(in_flight) >= workers:
                    done_futs, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                    _settle(done_futs)
                if first_exc is not None:
                    break
                with lock:
                    over_cap = spent + in_flight_reserved + reserve > ns.cap_usd
                    if not over_cap:
                        in_flight_reserved += reserve
                        break
                    cur_spent = spent
                if in_flight:
                    done_futs, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                    _settle(done_futs)
                    continue
                stopped_at_cap = True
                stop_reason = (n - 1, reserve, cur_spent)
                break
            if stopped_at_cap or first_exc is not None:
                break
            pending = PendingRequests(
                out_dir / f"{CLASSIFIER_VERSION}-{stamp}-{job.side.meeting_reading_side_id}-pending.json",
                p2.estimate_usd(
                    ns.model,
                    job.tokens,
                    output_tokens=MAX_OUTPUT_TOKENS,
                    cache_write_tokens=prefix,
                ),
            )
            fut = pool.submit(
                call_tagger,
                client,
                ns.model,
                job.system,
                job.user_text,
                job.tokens,
                prefix,
                pending,
                job.side.meeting_reading_side_id,
            )
            in_flight[fut] = (job, pending, reserve)
        while in_flight:
            done_futs, _ = wait(in_flight, return_when=FIRST_COMPLETED)
            _settle(done_futs)
    if first_exc is not None:
        raise first_exc
    if stopped_at_cap and stop_reason is not None:
        done_n, reserve, cur_spent = stop_reason
        logger.error(
            "Stopped at {} of {}: worst case ${:.5f} plus ${:.5f} spent is over the cap ${:.2f}",
            done_n, len(jobs), reserve, cur_spent, ns.cap_usd,
        )  # fmt: skip
        return 2
    logger.success(
        "Tagged {:,} of {:,} sides into {}; ${:.4f} spent on these sides in total",
        tagged,
        len(jobs),
        out,
        spent,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.side_reasons",
        description="Tag why each public speaker was for or against a topic question, from their served turns (#3566).",
    )
    pick = ap.add_mutually_exclusive_group(required=True)
    pick.add_argument(
        "--question", action="append", help="a topic question slug (repeatable)"
    )
    pick.add_argument(
        "--all", action="store_true", help="every question that has a reason list"
    )
    pick.add_argument(
        "--check-set",
        action="store_true",
        help="only the sides in the check set (the pilot)",
    )
    ap.add_argument("--check-set-file", default=str(CHECK_SET))
    ap.add_argument(
        "--cap-usd",
        type=float,
        default=0.0,
        help="most these sides may cost in total (required unless --dry-run)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="count tokens and print the estimate; send nothing",
    )
    ap.add_argument("--limit", type=int, default=0, help="at most this many sides")
    ap.add_argument(
        "--workers",
        type=int,
        default=8,
        help="concurrent Claude requests for token counting and tagging (default: 8)",
    )
    ap.add_argument(
        "--speaker-groups",
        default="public,official",
        help="comma-separated meeting_reading_side.speaker_group values to tag (default: public,official)",
    )
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument(
        "--reasons", default=str(DEFAULT_REASONS), help="the question_reason seed"
    )
    ap.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    ap.add_argument(
        "--out",
        default="",
        help="JSONL file to append to (default: a new file in --out-dir)",
    )
    ap.add_argument("--database-url", default=None)
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    ns = ap.parse_args(argv)
    if ns.workers < 1:
        ap.error("--workers must be >= 1")
    if not ns.dry_run and ns.cap_usd <= 0:
        ap.error("--cap-usd is required (and above 0) unless --dry-run")
    return run(ns)


if __name__ == "__main__":
    raise SystemExit(main())
