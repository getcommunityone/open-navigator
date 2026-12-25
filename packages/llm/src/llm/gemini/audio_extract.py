"""Gemini audio pass on whole meetings (#3042, plan #3040 section 4c).

One request per meeting to ``gemini-3.1-flash-lite``: the public YouTube URL at a very low frame rate
(``processing.fps = 0.05``, frames plus audio), so Google reads the video itself and we download nothing.

Probed 2026-12-10 on Athens AL 2026-04-27 (eNWbpVhnGDk): the audio-only layer (``content_layers = ["audio"]``) on a
YouTube URL is accepted but the model gets no usable audio and INVENTS a transcript (scripture, "the world of space").
The default layers at 1 fps cost about 91 tokens a second; at fps 0.05 about 28 a second, with the transcript matching
the captions word for word and timestamps within a second. So this module never sends ``content_layers``. The reply is the
whole meeting's diarized transcript plus a required short summary, the body and place heard, items and outcomes, and
sides on the Tier 1 sub-questions. It is kept whole, so later topics are reread from text, never from audio again
(owner, 2026-12-10: pay once per meeting).

Subcommands:

    python -m llm.gemini.audio_extract smoke --video-id eNWbpVhnGDk --cap-usd 0.50

``smoke`` sends one interactive request through the Interactions API in background mode and polls it, so a long
meeting doesn't depend on one connection staying open (a synchronous 92-minute request was cut off on 2026-12-10). It refuses to run when the worst case (the video at the audio rate and the full output cap) is over ``--cap-usd``, tries the keys
``GEMINI_API_KEY_1..10`` in order (an out-of-credit key answers 402 and is not charged), saves the raw reply and the
parsed JSON under ``data/cache/gemini_audio/<video_id>/``, logs usage with ``llm.usage.calls.record_llm_call`` and
prints tokens, cost and the checks. ``transcribe`` writes the verbatim turns in 30-minute slices, ``compare`` snaps
them to the YouTube captions, and ``analyze`` (Pass 2, on Claude, ``llm.claude.meeting_pass2``) reads them for the
summary, votes and quoted sides. ``submit`` and ``collect`` send Pass 1 through the Batch API (``llm.gemini.audio_batch``, #3098); ``load`` (bronze) comes next in #3042.

Every paid run needs the owner's yes and a cap (AGENTS.md "GPU and paid compute"). Full names stay in bronze and the
cache; served data applies "First L." (AGENTS.md "Privacy and data ethics").
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from llm.gemini import failures as fail
from llm.gemini.speaker_stitch import earlier_speakers, write_speaker_map

MODEL = "gemini-3.1-flash-lite"
#: A per-minute 429 waits this long and retries the same key, up to this many times (#3127).
MINUTE_WAIT_SECONDS = 30
MINUTE_RETRIES = 4
PROMPT_VERSION = "audio-v3"  # v3 (#3345): the date heard
INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"

FPS = 0.05
# Measured: 1,699 tokens for 60 s at fps 0.05 (2026-12-10); every full 30-minute slice of the Alabama run reported
# exactly 50,941 video tokens (28.3 a second), so 29 is an upper bound for the input of a slice.
VIDEO_TOKENS_PER_SECOND = 29
#: An audio file (an OpenPublica recording uploaded through the Files API, #3217) is billed at 32 tokens a second of
#: audio (ai.google.dev/gemini-api/docs/audio, "Technical details"), so its slices' worst case uses this rate.
AUDIO_TOKENS_PER_SECOND = 32
# Output per audio-hour is not measured yet; the pasted plan assumed 21k. Estimate high until the smoke test measures it.
EST_OUTPUT_TOKENS_PER_HOUR = 30_000
EST_PROMPT_TOKENS = 2_500
MAX_SLICE_SECONDS = int(2.5 * 3600)
#: Prompt tokens a transcribe slice may use on top of the video (the saved replies show at most 228).
SLICE_PROMPT_TOKENS_MAX = 1_000
#: The output cap a transcribe slice is sent with, per hour of slice. The 199 slices saved by the pilot, Athens and
#: Alabama runs (12-10, 30-minute slices) wrote at most 12,619 output tokens (median 8,506) and no thinking tokens, so
#: 32,768 for 30 minutes is 2.6 times the largest seen. The cost cap is checked against this, so it is the worst case.
SLICE_OUTPUT_TOKENS_PER_HOUR = 65_536
SLICE_OUTPUT_TOKENS_MIN, SLICE_OUTPUT_TOKENS_MAX = 8_192, 65_536

#: Which prices.yaml rate each input modality the usage block reports is priced at. The Interactions API reports a
#: YouTube URL's tokens as one "video" count, frames and soundtrack together (12-10: 8.8M "video" and 43k "text"
#: tokens over 199 slices, never an "audio" count), and at fps 0.05 nearly all of it is the soundtrack. It can't be
#: split, so "video" is priced at the audio rate: an upper bound, which is what a cap needs. Any modality not listed
#: here is priced at the audio rate too.
MODALITY_RATE = {
    "text": "input_usd_per_1m",
    "image": "input_usd_per_1m",
    "video": "audio_input_usd_per_1m",
    "audio": "audio_input_usd_per_1m",
}


def gemini_rates(mode: str = "interactive") -> dict[str, float]:
    """USD per 1M tokens for :data:`MODEL` from ``llm/usage/prices.yaml``, the one place prices live:
    ``input_usd_per_1m`` (text, image), ``audio_input_usd_per_1m`` and ``output_usd_per_1m``.

    Raises when the entry is missing, unsourced or has no audio rate: a paid run never guesses a price."""
    from llm.usage.prices import load_prices, model_price

    rates = model_price(MODEL, mode, load_prices())
    needed = ("input_usd_per_1m", "audio_input_usd_per_1m", "output_usd_per_1m")
    if rates is None or not all(
        isinstance(rates.get(k), (int, float)) and rates[k] > 0 for k in needed
    ):
        raise RuntimeError(
            f"prices.yaml has no sourced {mode} price with {', '.join(needed)} for {MODEL}"
        )
    return {k: float(rates[k]) for k in needed}


def gemini_usage_cost(usage: dict[str, Any], mode: str = "interactive") -> float:
    """Dollars for one Gemini interaction from its ``usage`` block.

    Each input modality in ``input_tokens_by_modality`` is priced at its :data:`MODALITY_RATE`; input the breakdown
    doesn't cover (or all of it, when there is no breakdown) at the audio rate. Cached tokens are charged in full (the
    model has no cached rate in prices.yaml), and thinking tokens at the output rate. Unrounded."""
    rates = gemini_rates(mode)
    total_in = int(usage.get("total_input_tokens") or 0)
    cost = 0.0
    covered = 0
    for row in usage.get("input_tokens_by_modality") or []:
        if not isinstance(row, dict):
            continue
        tokens = int(row.get("tokens") or 0)
        rate = MODALITY_RATE.get(
            str(row.get("modality") or "").lower(), "audio_input_usd_per_1m"
        )
        cost += tokens * rates[rate] / 1e6
        covered += tokens
    cost += max(total_in - covered, 0) * rates["audio_input_usd_per_1m"] / 1e6
    out = int(usage.get("total_output_tokens") or 0) + int(
        usage.get("total_thought_tokens") or 0
    )
    return cost + out * rates["output_usd_per_1m"] / 1e6


def slice_max_output_tokens(slice_seconds: int) -> int:
    """The ``max_output_tokens`` a transcribe slice of this length is sent with (see SLICE_OUTPUT_TOKENS_PER_HOUR)."""
    tokens = int(slice_seconds * SLICE_OUTPUT_TOKENS_PER_HOUR / 3600)
    return max(SLICE_OUTPUT_TOKENS_MIN, min(SLICE_OUTPUT_TOKENS_MAX, tokens))


def slice_worst_usd(
    slice_seconds: int,
    max_output_tokens: int,
    mode: str = "interactive",
    *,
    prompt_tokens: int = SLICE_PROMPT_TOKENS_MAX,
    tokens_per_second: int = VIDEO_TOKENS_PER_SECOND,
) -> float:
    """The most one transcribe slice can cost: its video at the audio rate, the prompt (``prompt_tokens``, at least
    :data:`SLICE_PROMPT_TOKENS_MAX`), and the full output cap. The cap check adds this before each request, so the
    cap holds even when every slice writes to the limit. An uploaded audio slice (#3217) passes
    ``tokens_per_second=AUDIO_TOKENS_PER_SECOND``."""
    rates = gemini_rates(mode)
    return (
        (slice_seconds * tokens_per_second + max(prompt_tokens, SLICE_PROMPT_TOKENS_MAX))
        * rates["audio_input_usd_per_1m"]
        / 1e6
        + max_output_tokens * rates["output_usd_per_1m"] / 1e6
    )

REQUIRED_KEYS = (
    "summary",
    "turns",
    "meeting",
    "items",
    "topic_question_answers",
    "sides",
    "missed_items_audit",
    "newsworthy_queries",
)

# Tier 1 (owner, 2026-12-10). Sub-questions come from the registry; health care and jobs use the section 4a list
# until issue 27 adds them to the registry. Reused ones point at their owning topic's slug.
TIER1_TOPICS = (
    "data-centers",
    "license-plate-readers",
    "short-term-rentals",
    "homelessness-and-shelters",
    "traffic-safety",
    "access-to-health-care",
    "jobs-and-workforce",
    "entertainment",
)
#: Every Tier 1 question, in order (#3346). Each is something people in our meetings take both sides on. Kept slugs are
#: byte-identical to the earlier set so their stored reads stay valid; ``q-`` slugs are new. The slug prefix is not
#: always the topic (``local-taxation.abatement`` is asked under jobs). ``llm.typesafe.propositions`` is unchanged.
PLANNED_SUBQUESTIONS: dict[str, list[tuple[str, str]]] = {
    "data-centers": [
        ("data-centers.p1-approve-project", "approve the named data center project"),
        (
            "data-centers.p2-siting",
            "allow a data center at the proposed location or district",
        ),
        (
            "data-centers.q-incentive",
            "give a data center a tax break, abatement or other incentive",
        ),
    ],
    "license-plate-readers": [
        (
            "license-plate-readers.q-cameras",
            "buy, renew, expand or keep license plate reader cameras (Flock or similar)",
        ),
        (
            "license-plate-readers.p2-limits",
            "adopt data retention or sharing limits for license plate reader data",
        ),
    ],
    "short-term-rentals": [
        (
            "short-term-rentals.p1-permit",
            "approve the named short-term rental permit",
        ),
        (
            "short-term-rentals.q-restrict",
            "restrict short-term rentals (a cap, moratorium, ban in residential areas or tighter operating rules)",
        ),
    ],
    "homelessness-and-shelters": [
        (
            "homelessness-and-shelters.p5-site",
            "approve the proposed location for a homeless shelter, service site or housing project",
        ),
        (
            "homelessness-and-shelters.q-enforcement",
            "clear encampments, or ban or tighten rules on public camping",
        ),
        (
            "homelessness-and-shelters.q-spending",
            "spend more public money on shelter, housing or services for people experiencing homelessness",
        ),
    ],
    "traffic-safety": [
        (
            "traffic-safety.q-cameras",
            "install or keep speed or red-light cameras",
        ),
        (
            "traffic-safety.q-lanes",
            "take a driving lane or street parking for bike lanes, sidewalks or a road diet",
        ),
        (
            "traffic-safety.q-street-change",
            "close a street to through traffic, or add speed humps or stop signs on a particular street",
        ),
        ("traffic-safety.p2-lower-speed-limit", "lower a speed limit"),
        (
            "traffic-safety.q-dangerous-road",
            "add a traffic signal, crosswalk, lower speed or other safety fix at a road or intersection where people have been hurt or killed",
        ),
    ],
    "access-to-health-care": [
        (
            "access-to-health-care.treatment-siting",
            "allow an addiction treatment, methadone or recovery facility at the proposed location",
        ),
        ("water-fluoridation.p1-fluoridate", "fluoridate community drinking water"),
        (
            "access-to-health-care.crisis-response",
            "send mental health clinicians to crisis calls, instead of or alongside police",
        ),
        (
            "access-to-health-care.harm-reduction",
            "allow or fund syringe services, naloxone distribution or other harm-reduction programs",
        ),
        (
            "access-to-health-care.hospital-authority",
            "form or fund a public health care or hospital authority, or use public money, to keep local hospitals open",
        ),
    ],
    "jobs-and-workforce": [
        (
            "local-taxation.abatement",
            "approve the named local tax abatement or tax incentive",
        ),
        (
            "jobs-and-workforce.labor-standards",
            "require prevailing wage, local hiring or a project labor agreement on public or subsidized projects",
        ),
        (
            "jobs-and-workforce.q-project-site",
            "allow a warehouse, plant or other large industrial project (not a data center) at the proposed location",
        ),
    ],
    # Entertainment (owner, 2026-12-15, #3770): for or against means for or against public money.
    "entertainment": [
        (
            "entertainment.q-sports-venue",
            "spend public money on a ballpark, stadium, arena or sports complex",
        ),
        (
            "entertainment.q-pickleball",
            "spend public money to build pickleball courts or convert other courts to pickleball",
        ),
        (
            "entertainment.q-events",
            "spend public money on concerts, festivals or an event venue such as an amphitheater",
        ),
    ],
}

#: slug -> (for_label, against_label): the two plain side names the page shows in place of For and Against (#3346).
SIDE_LABELS: dict[str, tuple[str, str]] = {
    "data-centers.p1-approve-project": ("Wants the project", "Against the project"),
    "data-centers.p2-siting": ("For building it here", "Against building it here"),
    "data-centers.q-incentive": ("Supports the tax break", "Against the tax break"),
    "license-plate-readers.q-cameras": ("Wants the cameras", "Against the cameras"),
    "license-plate-readers.p2-limits": ("Wants limits on the data", "Against limits"),
    "short-term-rentals.p1-permit": ("Approve the permit", "Deny the permit"),
    "short-term-rentals.q-restrict": ("Restrict them", "Against restrictions"),
    "homelessness-and-shelters.p5-site": ("For building it here", "Against building it here"),
    "homelessness-and-shelters.q-enforcement": ("Clear the camps", "Against clearing them"),
    "homelessness-and-shelters.q-spending": ("Spend more", "Against spending more"),
    "traffic-safety.q-cameras": ("Wants the cameras", "Against the cameras"),
    "traffic-safety.q-lanes": ("Change the street", "Keep the lanes and parking"),
    "traffic-safety.q-street-change": ("Wants the change", "Against the change"),
    "traffic-safety.p2-lower-speed-limit": ("Lower the limit", "Keep the limit"),
    "traffic-safety.q-dangerous-road": ("Wants the safety fix", "Against it"),
    "access-to-health-care.treatment-siting": ("For building it here", "Against building it here"),
    "water-fluoridation.p1-fluoridate": ("Fluoridate the water", "Against fluoride"),
    "access-to-health-care.crisis-response": ("Send clinicians", "Keep it with police"),
    "access-to-health-care.harm-reduction": ("Allow or fund it", "Against it"),
    "access-to-health-care.hospital-authority": ("Wants it", "Against it"),
    "local-taxation.abatement": ("Supports the tax break", "Against the tax break"),
    "jobs-and-workforce.labor-standards": ("Require it", "Against requiring it"),
    "jobs-and-workforce.q-project-site": ("For building it here", "Against building it here"),
    "entertainment.q-sports-venue": ("Spend the money", "Don't spend it"),
    "entertainment.q-pickleball": ("Build the courts", "Don't build them"),
    "entertainment.q-events": ("Spend the money", "Don't spend it"),
}

#: The sides rule both reading passes carry (#3346). One wording, so the two prompts cannot drift.
INDIRECT_OPPOSITION_RULE = (
    'Indirect opposition is against the phrase: "not in our neighborhood", "put it somewhere else", "we already have '
    'too many", or asking for a different place or a smaller version. A resident only asking for something, with no '
    'one opposing, is still for.'
)


def side_labels(slug: str) -> tuple[str, str]:
    """The (for, against) side names of a Tier 1 question. A slug with none is a bug, so this raises KeyError."""
    return SIDE_LABELS[slug]


def tier1_subquestions() -> list[tuple[str, str, str]]:
    """(topic, slug, 'for' verb phrase) for every Tier 1 sub-question."""
    from llm.typesafe.propositions import PROPOSITIONS

    out: list[tuple[str, str, str]] = []
    for topic in TIER1_TOPICS:
        if topic in PLANNED_SUBQUESTIONS:
            out.extend(
                (topic, slug, verb) for slug, verb in PLANNED_SUBQUESTIONS[topic]
            )
            continue
        for prop in PROPOSITIONS.get(topic, ()):
            out.append((topic, prop.slug, prop.verb_phrase))
    return out


def build_prompt(
    *,
    place: str,
    state: str,
    meeting_date: str,
    roster: list[str],
    jev_hints: list[str],
) -> str:
    subqs = tier1_subquestions()
    topics = "\n".join(f"- {t}" for t in TIER1_TOPICS)
    questions = "\n".join(
        f'- {slug} [{topic}]: "for" means for: {verb} (side names: {" / ".join(side_labels(slug))})'
        for topic, slug, verb in subqs
    )
    roster_txt = ", ".join(roster) if roster else "none on file (do not guess names)"
    hints = ", ".join(jev_hints) if jev_hints else "none"
    return f"""You are transcribing and analysing the audio of a public local government meeting.
Place: {place}, {state}. Meeting date: {meeting_date}.
Known officials of this government (use only to spell names you actually hear): {roster_txt}.
A cheap classifier flagged these topics (non-binding hints; check whether they were really discussed): {hints}.

Topics in scope:
{topics}

Sub-questions (each has a fixed direction; "for" always means for the phrase):
{questions}

Rules:
- Transcribe the WHOLE meeting as speaker turns, verbatim. Timestamps are from the start of the audio.
- A name is given only if it is heard (self-introduction, the chair calling the speaker, or roll call); say which in
  name_basis. Otherwise name is null. Never guess a name or a role. Role is official, staff, public or unknown.
- Side is read per sub-question: for, against, asked_question, no_side or unclear. There is no "neutral".
  Read sides only for the sub-questions listed above.
- {INDIRECT_OPPOSITION_RULE}
- Keep outcome (what the body decided) separate from sides (what speakers argued).
- Never infer a health condition, religion, immigration status or other sensitive trait. If a speaker describes their
  own illness or personal case, set individual_case true. If a speaker may be a minor or a student, set possible_minor
  true.
- meeting: body_heard, place_heard and date_heard are what is said in the video, never copied from the "Place" and
  "Meeting date" line above. date_heard is the date a speaker says this meeting is held on, not the date of another
  meeting or a deadline. If no year is said, use the year of the "Meeting date" line. If no date is said, it is null.
- summary is REQUIRED: a plain-words title of at most 12 words, and 2 to 3 sentences on what the meeting decided and
  what the public raised. Name no member of the public. State no side that the sides block does not support.

Return ONLY one JSON object, no markdown fences, with exactly these keys:
{{
 "summary": {{"title": str, "text": str}},
 "meeting": {{"body_heard": str|null, "body_heard_sec": int|null, "place_heard": str|null, "place_heard_sec": int|null,
              "date_heard": "YYYY-MM-DD"|null, "date_heard_sec": int|null, "is_public_meeting": bool}},
 "turns": [{{"t0": "MM:SS or H:MM:SS", "t0_sec": int, "t1_sec": int, "speaker_label": "S1", "name": str|null,
             "name_basis": "self_intro"|"chair_call"|"roll_call"|null, "role": "official"|"staff"|"public"|"unknown",
             "topic_ids": [str], "text": str, "possible_minor": bool, "individual_case": bool}}],
 "items": [{{"t0_sec": int, "topic_id": str|null, "citation": str|null, "motion_by": str|null, "second_by": str|null,
             "official_stance": str|null, "vote_tally": str|null, "outcome": "passed"|"failed"|"tabled"|"no_vote"}}],
 "topic_question_answers": [{{"proposition_slug": str, "public_side": str, "officials_side": str,
                              "evidence_sec": [int]}}],
 "sides": [{{"proposition_slug": str, "speaker_label": str, "side": str, "evidence_sec": int}}],
 "missed_items_audit": [{{"t0_sec": int, "what": str, "why_it_matters": str}}],
 "newsworthy_queries": [str]
}}"""


def estimate_cost(seconds: float, mode: str = "interactive") -> float:
    """The expected cost of a meeting of this length (video at the audio rate, the measured output rate). An
    estimate for planning only: the cap is enforced per request against :func:`slice_worst_usd`."""
    p = gemini_rates(mode)
    hours = seconds / 3600
    audio = seconds * VIDEO_TOKENS_PER_SECOND * p["audio_input_usd_per_1m"] / 1e6
    text = EST_PROMPT_TOKENS * p["input_usd_per_1m"] / 1e6
    out = hours * EST_OUTPUT_TOKENS_PER_HOUR * p["output_usd_per_1m"] / 1e6
    return round(audio + text + out, 4)


def _api_keys() -> list[tuple[str, str]]:
    """``(name, value)`` for every key set, free first then paid (``llm.gemini.keys``, #3127)."""
    from llm.gemini.keys import ordered_keys

    return [(k.name, k.value) for k in ordered_keys()]


def post_with_free_keys_first(body: dict[str, Any], pending: Any):
    """Send ``body`` with the first key not set aside, free keys before paid (#3127).

    A key that has run out (daily quota or no credit) is set aside until the reset and the next key is tried. A
    per-minute 429 waits and retries the same key. Returns ``(response, key_name, key_value, started)``; the
    response is ``None`` when every key is set aside, and may be any other HTTP status for the caller to report.
    """
    from llm.gemini import keys as key_state

    for ref in key_state.available_keys():
        name, key = ref.name, ref.value
        minute_waits = 0
        while True:
            t0 = time.monotonic()
            pending.sent()
            resp = httpx.post(
                INTERACTIONS_URL,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=body,
                timeout=900,
            )
            kind = key_state.classify_failure(resp.status_code, resp.text)
            if kind == "per_minute" and minute_waits < MINUTE_RETRIES:
                minute_waits += 1
                pending.settled()
                logger.warning(
                    "{}: per-minute limit (429), waiting {}s and retrying the same key",
                    name,
                    MINUTE_WAIT_SECONDS,
                )
                time.sleep(MINUTE_WAIT_SECONDS)
                continue
            break
        if kind in (key_state.REASON_DAILY, key_state.REASON_CREDIT):
            key_state.set_aside_for_failure(name, resp.status_code, resp.text)
            pending.settled()
            continue
        return resp, name, key, t0
    return None, None, None, time.monotonic()


def _find_usage(raw: Any) -> dict[str, Any]:
    """Pull token counts out of whatever usage block the reply has (Interactions or generateContent shape)."""
    found: dict[str, Any] = {}

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                lk = k.lower()
                if ("token" in lk or "modality" in lk) and not isinstance(
                    v, (dict, list)
                ):
                    found.setdefault(k, v)
                elif lk in ("usage", "usagemetadata", "usage_metadata"):
                    found["_block"] = v
                walk(v)
        elif isinstance(obj, list):
            for x in obj:
                walk(x)

    walk(raw)
    return found


def _find_text(raw: Any) -> str:
    """The model's own text: only ``model_output`` steps (``user_input`` echoes the prompt)."""
    return "\n".join(
        c.get("text", "")
        for step in (raw or {}).get("steps", [])
        if step.get("type") == "model_output"
        for c in step.get("content") or []
        if isinstance(c.get("text"), str)
    )


def parse_reply(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("no JSON object in the reply")
    return json.loads(cleaned[start : end + 1])


def check_reply(data: dict[str, Any], duration_seconds: float | None) -> list[str]:
    """Schema and sanity checks. An empty list means the reply passes."""
    problems = [f"missing key: {k}" for k in REQUIRED_KEYS if k not in data]
    summary = data.get("summary") or {}
    if not (isinstance(summary, dict) and summary.get("title") and summary.get("text")):
        problems.append("summary is required (title and text)")
    turns = data.get("turns") or []
    if not turns:
        problems.append("no turns")
    if turns and duration_seconds:
        last = max((t.get("t1_sec") or t.get("t0_sec") or 0) for t in turns)
        if last < 0.8 * duration_seconds:
            problems.append(
                f"turns end at {last}s of {int(duration_seconds)}s: transcript may be cut short"
            )
    for side in data.get("sides") or []:
        if side.get("side") not in (
            "for",
            "against",
            "asked_question",
            "no_side",
            "unclear",
        ):
            problems.append(f"bad side value: {side.get('side')}")
            break
    return problems


def _audio_root() -> Path:
    """``data/cache/gemini_audio``: one folder per meeting, and the batch meetings and progress files."""
    root = Path(
        os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5])
    )
    return root / "data" / "cache" / "gemini_audio"


def _cache_dir(video_id: str) -> Path:
    d = _audio_root() / video_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _run_stamp() -> str:
    """A run's file stamp: the UTC second plus the process id and a random suffix, so two runs in the same second
    (a rerun right after a crash) never share, and never overwrite, a pending, poll or ended file."""
    return f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{os.getpid()}{uuid.uuid4().hex[:4]}"


def run_smoke(ns: argparse.Namespace) -> int:
    seconds = ns.minutes * 60
    if seconds > MAX_SLICE_SECONDS:
        logger.error(
            "Meeting is {:.0f} min; smoke test takes one slice of at most 150 min",
            ns.minutes,
        )
        return 2
    est = estimate_cost(seconds, "interactive")
    prompt = build_prompt(
        place=ns.place,
        state=ns.state,
        meeting_date=ns.date,
        roster=ns.roster or [],
        jev_hints=ns.jev_hint or [],
    )
    # The worst case, not the estimate, must fit under the cap: the first --minutes of the video at the audio rate
    # (the request is cut there with end_offset, so a longer video can't send more), the prompt (a token is never
    # shorter than a byte) and the output cap the request is sent with.
    rates = gemini_rates("interactive")
    worst = (
        (seconds * VIDEO_TOKENS_PER_SECOND + max(EST_PROMPT_TOKENS, len(prompt.encode("utf-8"))))
        * rates["audio_input_usd_per_1m"]
        / 1e6
        + SLICE_OUTPUT_TOKENS_MAX * rates["output_usd_per_1m"] / 1e6
    )
    logger.info(
        "Estimate for {:.0f} min at interactive prices: ${:.3f}, worst case ${:.3f} (cap ${:.2f})",
        ns.minutes,
        est,
        worst,
        ns.cap_usd,
    )
    spent_before = spent_on_disk([ns.video_id])
    if spent_before + worst > ns.cap_usd:
        logger.error(
            "Worst case ${:.3f} plus ${:.3f} already spent or possibly billed is over the cap ${:.2f}; not sending",
            worst,
            spent_before,
            ns.cap_usd,
        )
        return 2

    body = {
        "model": MODEL,
        "background": True,
        "generation_config": {"max_output_tokens": SLICE_OUTPUT_TOKENS_MAX},
        "input": [
            {
                "type": "video",
                "uri": f"https://www.youtube.com/watch?v={ns.video_id}",
                "processing": {
                    "type": "static",
                    "fps": FPS,
                    "start_offset": "0s",
                    "end_offset": f"{int(seconds)}s",
                },
            },
            {"type": "text", "text": prompt},
        ],
    }
    out_dir = _cache_dir(ns.video_id)
    stamp = _run_stamp()
    (out_dir / f"{PROMPT_VERSION}-{stamp}-request.json").write_text(
        json.dumps(body, indent=1)
    )

    from llm.gemini import keys as key_state

    if not _api_keys():
        logger.error("No GEMINI_API_KEY_1..10 in the environment")
        return 2
    tiers = {k.name: k.tier for k in key_state.ordered_keys()}
    raw: Any = None
    used_key = None
    latency = None
    pending = PendingRequests(out_dir / f"{PROMPT_VERSION}-{stamp}-pending.json", worst)
    resp, name, key, t0 = post_with_free_keys_first(body, pending)
    if resp is not None and resp.status_code != 200:
        pending.settled()
        (out_dir / f"{PROMPT_VERSION}-{stamp}-error.json").write_text(resp.text)
        logger.error("{}: HTTP {}: {}", name, resp.status_code, resp.text[:600])
        return 1
    if resp is not None:
        pending.started(resp.json().get("id"))
        raw = _poll(resp.json(), key, out_dir / f"{PROMPT_VERSION}-{stamp}-poll.json")
        latency = time.monotonic() - t0
        used_key = name
    if raw is None:
        logger.error("{}", key_state.all_set_aside_message())
        return 1

    (out_dir / f"{PROMPT_VERSION}-{stamp}-raw.json").write_text(
        json.dumps(raw, indent=1)
    )
    pending.settled(interaction_id=raw.get("id") if isinstance(raw, dict) else None)
    usage = _find_usage(raw)
    text = _find_text(raw)
    try:
        data = parse_reply(text)
        problems = check_reply(data, seconds)
        (out_dir / f"{PROMPT_VERSION}-{stamp}-reply.json").write_text(
            json.dumps(data, indent=1, ensure_ascii=False)
        )
    except (ValueError, json.JSONDecodeError) as err:
        data, problems = {}, [f"reply did not parse: {err}"]

    in_tok = _first_int(
        usage,
        "total_input_tokens",
        "input_tokens",
        "promptTokenCount",
        "prompt_token_count",
    )
    out_tok = _first_int(
        usage,
        "total_output_tokens",
        "output_tokens",
        "candidatesTokenCount",
        "candidates_token_count",
    )
    think_tok = _first_int(
        usage, "total_thought_tokens", "thoughtsTokenCount", "thoughts_token_count"
    )
    cost = None
    if in_tok is not None and out_tok is not None:
        block = raw.get("usage") if isinstance(raw, dict) else None
        if not isinstance(block, dict) or "total_input_tokens" not in block:
            block = {
                "total_input_tokens": in_tok,
                "total_output_tokens": out_tok,
                "total_thought_tokens": think_tok or 0,
            }
        cost = round(gemini_usage_cost(block), 4)
    try:
        from llm.usage.calls import LLMCallUsage, record_llm_call

        record_llm_call(
            provider="gemini",
            model=MODEL,
            usage=LLMCallUsage(
                input_token_count=in_tok,
                output_token_count=out_tok,
                thinking_token_count=think_tok,
                latency_seconds=latency,
                attempt_count=1,
            ),
            is_ok=not problems,
            error_type=None if not problems else "check_failed",
            api_mode="interactive",
            stage="audio_extract",
            video_id=ns.video_id,
            api_key_name=used_key,
            api_key_tier=tiers.get(used_key or ""),
        )
    except Exception as err:  # noqa: BLE001 - usage logging must never lose the paid reply
        logger.warning("Usage row not written: {}", err)

    report = {
        "video_id": ns.video_id,
        "model": MODEL,
        "prompt_version": PROMPT_VERSION,
        "key": used_key,
        "minutes": ns.minutes,
        "estimate_usd": est,
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "thinking_tokens": think_tok,
        "cost_usd": cost,
        "cost_basis": "per input modality from prices.yaml; video tokens at the audio rate",
        "latency_seconds": round(latency or 0, 1),
        "usage_raw": usage,
        "problems": problems,
        "turns": len(data.get("turns") or []),
        "named_turns": sum(1 for t in data.get("turns") or [] if t.get("name")),
        "roles": _count(data.get("turns") or [], "role"),
        "sides": len(data.get("sides") or []),
        "items": len(data.get("items") or []),
        "summary": data.get("summary"),
        "cache_dir": str(out_dir),
    }
    (out_dir / f"{PROMPT_VERSION}-{stamp}-report.json").write_text(
        json.dumps(report, indent=1, ensure_ascii=False)
    )
    print(json.dumps(report, indent=1, ensure_ascii=False))
    if problems:
        logger.warning("Checks failed: {}", problems)
        return 1
    logger.success("Smoke test passed: {} turns, cost ${}", report["turns"], cost)
    return 0


def _http(
    method: str,
    url: str,
    *,
    tries: int = 4,
    before_retry: Callable[[], bool] | None = None,
    **kw: Any,
) -> httpx.Response:
    """One HTTP call to Gemini, retried with backoff when the connection drops (5, 15, 45 s).

    A dropped POST may already have started the interaction, so a retry can pay for one slice twice; that is the
    price of not losing the run (Birmingham, 12-10: the connection closed mid-reply on slice 4). ``before_retry`` is
    asked before each retry and the error is raised when it says no: ``run_transcribe`` uses it to count the dropped
    request at its worst case and to stop when another would not fit under the cap."""
    for attempt in range(1, tries + 1):
        try:
            return httpx.request(method, url, **kw)
        except httpx.TransportError as err:
            if attempt == tries or (before_retry is not None and not before_retry()):
                raise
            wait = 5 * 3 ** (attempt - 1)
            logger.warning(
                "{} {} failed ({}); retry {} of {} in {}s",
                method,
                url.split("/")[-1],
                err,
                attempt,
                tries - 1,
                wait,
            )
            time.sleep(wait)
    raise AssertionError("unreachable")


def saved_slice(out_dir: Path, start: int | str) -> dict[str, Any] | None:
    """A completed reply for this slice from an earlier run of the same video, so a rerun doesn't pay again.

    ``start`` is the slice's start second, or its :func:`slice_tag` (a dropout retry)."""
    tag = start if isinstance(start, str) else f"{start:05d}"
    for path in sorted(
        out_dir.glob(f"transcribe-*-{tag}-raw.json"), reverse=True
    ):
        try:
            raw = json.loads(path.read_text())
        except (OSError, ValueError):
            continue
        if raw.get("status") == "completed" and _find_text(raw).strip():
            return raw
    return None


class InteractionEnded(RuntimeError):
    """A background interaction finished without completing (``failed``, ``cancelled``, ``incomplete``).

    ``state`` is its final state. An ``incomplete`` one (the reply ran into the output cap) reports usage and is
    billed (12-10: one Birmingham-list slice wrote 65,532 tokens and ended so); a ``failed`` one reports none, and its
    error says "You will only be charged for tokens successfully generated"."""

    def __init__(self, state: dict[str, Any], waited: float) -> None:
        super().__init__(
            f"interaction ended as {state.get('status')!r} after {waited:.0f}s"
        )
        self.state = state
        #: why it failed (``unavailable`` for a server transient), or ``refused`` for a cancelled or incomplete one
        self.failure_class = fail.classify_ended(state) or fail.REFUSED


class PendingRequests:
    """Requests that may have been billed and have no saved reply yet, kept on disk (Gemini slices, Claude calls).

    The file is written before the request goes out. A request is settled once its reply (or final state) is saved,
    or the API refused it. Whatever is left, after a timed-out poll, a dropped POST that was retried, a crash or a
    reboot, :func:`spent_on_disk` counts at the worst case, so a rerun can't pay for the same request again out of the
    same cap. A Claude call has nothing on disk that prices it until the Pass 2 report is written, so it is settled
    with its cost (``paid_usd``), which stays in the file until the report is saved and :meth:`clear` drops it.

    ``interaction_ids`` lists only the requests the API named that are not settled yet. Settling a request removes its
    id, so a dropped POST that was retried (sent twice, one id) keeps the dropped one counted at its worst case after
    the retry's reply is saved: nothing can prove it wasn't billed. :func:`pending_on_disk` skips a listed id whose
    reply is saved (a crash between saving the reply and settling), never a settled one."""

    def __init__(self, path: Path, worst_usd: float) -> None:
        self.path = path
        self.worst_usd = worst_usd
        self.requests = 0
        self.paid_usd = 0.0
        self.interaction_ids: list[str] = []

    @property
    def usd(self) -> float:
        return self.requests * self.worst_usd + self.paid_usd

    @classmethod
    def load(cls, path: Path) -> PendingRequests:
        """The reservation saved at ``path`` (a batch request reserved at submit, settled when it is collected)."""
        rec = json.loads(path.read_text())
        pending = cls(path, float(rec.get("worst_usd_per_request") or 0))
        pending.requests = int(rec.get("requests") or 0)
        pending.paid_usd = float(rec.get("paid_usd") or 0)
        pending.interaction_ids = [str(i) for i in rec.get("interaction_ids") or []]
        return pending

    def _save(self) -> None:
        if self.requests > 0 or self.paid_usd > 0:
            self.path.write_text(
                json.dumps(
                    {
                        "worst_usd_per_request": self.worst_usd,
                        "requests": self.requests,
                        "interaction_ids": self.interaction_ids,
                        "paid_usd": round(self.paid_usd, 6),
                        "usd": round(self.usd, 6),
                    },
                    indent=1,
                )
            )
        else:
            self.path.unlink(missing_ok=True)

    def sent(self) -> None:
        """One more request is about to go out (written before it is sent)."""
        self.requests += 1
        self._save()

    def started(self, interaction_id: Any) -> None:
        """The API accepted a request and named its interaction."""
        if interaction_id:
            self.interaction_ids.append(str(interaction_id))
            self._save()

    def settled(self, paid_usd: float = 0.0, interaction_id: Any = None) -> None:
        """One request is accounted for: its reply or final state is saved, or the API refused it.

        ``paid_usd`` is what it cost when nothing else on disk records that yet (a Claude call before its report).
        ``interaction_id`` is the settled request's id, when the API named it: it leaves the unsettled list."""
        self.requests = max(self.requests - 1, 0)
        if interaction_id and str(interaction_id) in self.interaction_ids:
            self.interaction_ids.remove(str(interaction_id))
        self.paid_usd += max(float(paid_usd or 0), 0.0)
        self._save()

    def clear(self) -> None:
        """Everything here is now recorded elsewhere (the Pass 2 report is saved): drop the file."""
        self.requests, self.paid_usd = 0, 0.0
        self.interaction_ids = []
        self._save()


def _poll(
    first: dict[str, Any],
    key: str,
    trace: Path,
    *,
    every: float = 10,
    limit: float = 1800,
) -> Any:
    """Poll a background interaction until it finishes; the last state is written to ``trace``.

    Raises :class:`InteractionEnded` when it finished without completing, and a plain ``RuntimeError`` when it is
    still running at ``limit`` (its cost is then unknown)."""
    state = first
    waited = 0.0
    while (
        state.get("status") in ("in_progress", "queued", "pending") and waited < limit
    ):
        time.sleep(every)
        waited += every
        r = _http(
            "GET",
            f"{INTERACTIONS_URL}/{state['id']}",
            headers={"x-goog-api-key": key},
            timeout=60,
        )
        r.raise_for_status()
        state = r.json()
        trace.write_text(
            json.dumps({k: v for k, v in state.items() if k != "steps"}, indent=1)
        )
        logger.info("Interaction {} after {:.0f}s", state.get("status"), waited)
    if state.get("status") in ("in_progress", "queued", "pending"):
        raise RuntimeError(
            f"interaction {state.get('id')} still {state.get('status')!r} after {waited:.0f}s"
        )
    if state.get("status") != "completed":
        raise InteractionEnded(state, waited)
    return state


def _first_int(d: dict[str, Any], *names: str) -> int | None:
    for n in names:
        v = d.get(n)
        if isinstance(v, (int, float)) or (isinstance(v, str) and v.isdigit()):
            return int(v)
    block = d.get("_block")
    if isinstance(block, dict):
        return _first_int(
            {k: v for k, v in block.items() if not isinstance(v, (dict, list))}, *names
        )
    return None


def _count(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in rows:
        out[str(r.get(key))] = out.get(str(r.get(key)), 0) + 1
    return out


@dataclass(frozen=True)
class Turn:
    """One transcript turn with its time in seconds from the start of the video."""

    t0_sec: int
    speaker: str
    role: str
    name: str
    text: str


_TIME = re.compile(r"^\s*\[?(?:(\d+):)?(\d{1,3}):(\d{2})(?:[:.]\d+)?\]?\s*$")


def parse_clock(value: str) -> int | None:
    """'MM:SS', 'H:MM:SS' or 'MM:SS:mmm' to seconds; None when it isn't a time."""
    m = _TIME.match(value)
    if not m:
        return None
    hours = int(m.group(1) or 0)
    return hours * 3600 + int(m.group(2)) * 60 + int(m.group(3))


def slice_time_base(times: list[int], slice_start: int, slice_len: int, margin: int = 60) -> int:
    """The offset to add to a slice's written times: ``slice_start`` if Gemini wrote clip times, 0 if video times.

    Asked for clip times, gemini-3.1-flash-lite writes video times for every slice after the first (Athens, 12-10:
    slice 2 starts at 34:41, slice 3 at 60:00). The two readings don't overlap after the first slice, so the slice is
    read the way most of its times fit: inside [start, start + length] means video time. A short dropout retry
    (#3257) near the start of the meeting passes ``margin=0``: its two readings can overlap, and the tighter window
    still tells them apart by which one puts more times inside the slice (a tie reads as clip times)."""
    if slice_start <= 0 or not times:
        return slice_start
    as_video = sum(
        1
        for t in times
        if slice_start - margin <= t <= slice_start + slice_len + margin
    )
    as_clip = sum(1 for t in times if 0 <= t <= slice_len + margin)
    return 0 if as_video > as_clip else slice_start


def absolute_lines(
    text: str, slice_start: int, *, slice_no: int, slice_len: int = 1800, margin: int = 60
) -> list[str]:
    """Rewrite a slice's 'MM:SS | S1 | role | name | text' lines with absolute seconds and slice-local speaker labels.

    Whether to add the slice's offset is decided here, in code, from the times themselves (``slice_time_base``): the
    model doesn't follow the instruction reliably (#3042, 12-10). Output lines are
    'abs_sec | s<slice>:<label> | role | name | text'."""
    rows = []
    for ln in text.splitlines():
        parts = [x.strip() for x in ln.split("|", 4)]
        if len(parts) < 5:
            continue
        written = parse_clock(parts[0])
        if written is not None:
            rows.append((written, parts))
    base = slice_time_base([w for w, _ in rows], slice_start, slice_len, margin)
    return [
        f"{base + w} | s{slice_no}:{p[1]} | {p[2]} | {p[3]} | {p[4]}" for w, p in rows
    ]


def parse_turns(text: str) -> list[Turn]:
    """Parse 'abs_sec | speaker | role | name | text' lines."""
    turns = []
    for ln in text.splitlines():
        parts = [x.strip() for x in ln.split("|", 4)]
        if len(parts) == 5 and parts[0].isdigit():
            turns.append(Turn(int(parts[0]), parts[1], parts[2], parts[3], parts[4]))
    return turns


_WORD = re.compile(r"[a-z']+")


def content_words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) > 3}


def snap_to_captions(
    turns: list[Turn],
    cues: list[tuple[float, str]],
    *,
    window: int = 900,
    span: float = 12.0,
    min_overlap: float = 0.6,
) -> tuple[list[Turn], dict[str, Any]]:
    """Move each substantive turn to the caption cue it best matches, and measure the transcript against the captions.

    A turn with 6+ content words is matched against the words of the captions starting at each cue within ``window``
    seconds and the next ``span`` seconds. Matched turns take the cue's start time; others keep theirs. Returns the
    snapped turns and the metrics: word recall, the share of substantive lines matched (the invented-text check) and
    the median offset before snapping.
    """
    cue_words = [(start, content_words(txt)) for start, txt in cues]
    starts = [c[0] for c in cue_words]
    import bisect
    import statistics

    snapped: list[Turn] = []
    offsets: list[float] = []
    checked = matched = 0
    for t in turns:
        words = content_words(t.text)
        if len(words) < 6:
            snapped.append(t)
            continue
        checked += 1
        lo = bisect.bisect_left(starts, t.t0_sec - window)
        hi = bisect.bisect_right(starts, t.t0_sec + window)
        best: tuple[float, float] | None = None
        for i in range(lo, hi):
            pool: set[str] = set()
            j = i
            while j < len(cue_words) and cue_words[j][0] < starts[i] + span:
                pool |= cue_words[j][1]
                j += 1
            score = len(words & pool) / len(words)
            if (
                best is None
                or score > best[0]
                or (
                    score == best[0]
                    and abs(starts[i] - t.t0_sec) < abs(best[1] - t.t0_sec)
                )
            ):
                best = (score, starts[i])
        if best and best[0] >= min_overlap:
            matched += 1
            offsets.append(best[1] - t.t0_sec)
            snapped.append(Turn(int(best[1]), t.speaker, t.role, t.name, t.text))
        else:
            snapped.append(t)
    caption_words = sum(len(txt.split()) for _, txt in cues)
    gemini_words = sum(len(t.text.split()) for t in turns)
    metrics = {
        "caption_words": caption_words,
        "gemini_words": gemini_words,
        "word_recall": round(gemini_words / caption_words, 3)
        if caption_words
        else None,
        "lines_checked": checked,
        "lines_matched": matched,
        "match_rate": round(matched / checked, 3) if checked else None,
        "median_offset_seconds_before_snap": statistics.median(offsets)
        if offsets
        else None,
        "passed": bool(
            caption_words
            and checked
            and gemini_words / caption_words >= 0.8
            and matched / checked >= 0.7
        ),
    }
    return snapped, metrics


TRANSCRIBE_PROMPT = """Transcribe ALL speech in this clip of a public local government meeting, verbatim, as speaker turns.
Place: {place}, {state}. Meeting date: {date}. Known officials (only to spell names you hear): {roster}.
Write one line per turn, nothing else, in this exact format:
MM:SS | speaker label | role | name | text
- MM:SS is the time of the turn. (Code reads either the clip's own time or the video's time; just be consistent.)
- speaker label: S1, S2 ... for distinct voices.
- role: official, staff, public or unknown. Never guess.
- name: only if heard (self-introduction, the chair calling them, roll call); else -.
- text: every word, verbatim. Do not summarise or skip anything. If a stretch has no speech, skip it silently.
If you cannot hear any speech in the clip, write exactly: NO_AUDIO"""

# #3396: the speakers earlier slices heard, as text, so a person heard again gets the same name and role and the
# stitch step (``llm.gemini.speaker_stitch``) can join their labels. Never audio or a voice profile.
EARLIER_SPEAKERS_PROMPT = """
Speakers already heard earlier in this meeting, from earlier clips (label | role | name | their last words):
{speakers}
- Keep your own labels S1, S2 ... for this clip.
- If a voice in this clip is clearly one of these people (the chair calls them, they are named, or they go on with
  what they were saying), give the role and name listed for them. If you are not sure, treat it as a new speaker."""

# Changes whenever TRANSCRIBE_PROMPT or EARLIER_SPEAKERS_PROMPT does (AGENTS.md "Context for models and agents").
TRANSCRIBE_PROMPT_VERSION = "transcribe-v2"


def transcribe_prompt(
    place: str,
    state: str,
    date: str,
    roster: Sequence[str] | None,
    slice_seconds: int,
    earlier: Sequence[str] | None = None,
) -> str:
    """The Pass 1 prompt for one slice; ``transcribe`` and the batch ``submit`` (``llm.gemini.audio_batch``) share it.

    ``earlier`` is the earlier slices' speaker list (``speaker_stitch.earlier_speakers``); ``transcribe`` passes it
    from the second slice on. The batch sends every slice at once, so it has none."""
    prompt = TRANSCRIBE_PROMPT.format(
        place=place,
        state=state,
        date=date,
        roster=", ".join(roster or []) or "none on file",
        length=f"{slice_seconds // 60}:{slice_seconds % 60:02d}",
    )
    if earlier:
        prompt += EARLIER_SPEAKERS_PROMPT.format(speakers="\n".join(earlier))
    return prompt


def youtube_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"


END_MARGIN_S = 300  # a refused last slice counts as "past the end" when speech reached this close to its start


def last_turn_second(lines: Sequence[str]) -> int | None:
    """The start second of the last stitched turn (``abs_sec | ...`` lines), or ``None``."""
    for ln in reversed(lines):
        head = ln.split("|", 1)[0].strip()
        if head.isdigit():
            return int(head)
    return None


def video_ended_before(
    start: int, end: int, seconds: int, lines: Sequence[str]
) -> bool:
    """True when a refused slice is the last one and the transcript so far already reaches within
    :data:`END_MARGIN_S` of its start: the video ended there, so nothing is missing."""
    last = last_turn_second(lines)
    return (
        end >= seconds
        and start > 0
        and last is not None
        and last >= start - END_MARGIN_S
    )


# --- Pass 1 dropouts (#3257) ----------------------------------------------------------------------------------------
#
# Gemini sometimes skips minutes of speech in the middle of a slice and still finishes ``completed`` (Huntsville
# 2026-12-03: 6 stretches, 12 minutes, the longest 367 s of public comment; Birmingham 2026-04-28: 150 s of council
# debate). Each finished run compares its turns with a reference transcript (the YouTube captions, or OpenPublica's
# own transcript for an ``openpublica:`` meeting), re-asks once for every stretch the reference has speech in and
# Pass 1 has none, and keeps ``complete`` false for a stretch still empty after that one retry.

DROPOUT_MIN_GAP_S = 60  # a stretch this long with reference speech and no Pass 1 turn is a dropout
DROPOUT_JOIN_S = 15  # reference speech pieces this close together count as one stretch
DROPOUT_PAD_S = 15  # the retry slice starts and ends this far outside the stretch
DROPOUT_SLICE_NO = 100  # retry slices label their speakers s101:, s102:, ... apart from the main slices
CUE_MAX_S = 10.0  # a caption cue with no end counts as speech until the next cue, at most this long
TURN_MIN_S = 5.0  # a Pass 1 turn covers at least this long after its start
WORDS_PER_SECOND = 2.0  # ... and as long as its words take at a slow speaking pace


def _merge_intervals(
    intervals: Iterable[tuple[float, float]], join: float = 0.0
) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(intervals):
        if b <= a:
            continue
        if out and a <= out[-1][1] + join:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def find_dropouts(
    turn_seconds: Sequence[int],
    reference: Sequence[tuple[float, float]],
    min_gap_s: int = DROPOUT_MIN_GAP_S,
    *,
    turn_ends: Sequence[float] | None = None,
    join_s: float = DROPOUT_JOIN_S,
) -> list[tuple[int, int]]:
    """The (start, end) seconds the reference covers with speech and the Pass 1 turns don't, each at least
    ``min_gap_s`` long.

    A turn covers from its start to its end in ``turn_ends`` (same order as ``turn_seconds``), or to
    ``TURN_MIN_S`` after its start when no ends are given, and never past the next turn's start. Reference speech is
    joined across pauses of up to ``join_s`` seconds before the turns are taken out of it; a stretch with no reference
    speech (a recess) is never a dropout, however long."""
    if turn_ends is not None and len(turn_ends) != len(turn_seconds):
        raise ValueError("turn_ends must match turn_seconds")
    ends = list(turn_ends) if turn_ends is not None else [t + TURN_MIN_S for t in turn_seconds]
    pairs = sorted(zip((float(t) for t in turn_seconds), (float(e) for e in ends), strict=True))
    covered = _merge_intervals(
        (t, max(t + 1.0, min(e, pairs[i + 1][0]) if i + 1 < len(pairs) else e))
        for i, (t, e) in enumerate(pairs)
    )
    uncovered: list[tuple[float, float]] = []
    j = 0
    for a, b in _merge_intervals(reference, join_s):
        while j < len(covered) and covered[j][1] <= a:
            j += 1
        cur = a
        k = j
        while k < len(covered) and covered[k][0] < b:
            if covered[k][0] > cur:
                uncovered.append((cur, covered[k][0]))
            cur = max(cur, covered[k][1])
            k += 1
        if cur < b:
            uncovered.append((cur, b))
    return [
        (math.floor(a), math.ceil(b))
        for a, b in uncovered
        if b - a >= min_gap_s
    ]


_NON_SPEECH = re.compile(r"^\W*(\[[^\]]*\]|\([^)]*\)|♪+)\W*$")


def _is_speech(text: str) -> bool:
    """A cue with words: ``[Music]``, ``(applause)`` or ``♪`` alone is not speech, so a recess with music isn't a
    dropout."""
    t = text.strip()
    return bool(t) and not _NON_SPEECH.match(t)


def reference_intervals(segments: Iterable[dict[str, Any]]) -> list[tuple[float, float]]:
    """Speech intervals from transcript segments (``start``, optional ``end`` or ``duration``, ``text``).

    A segment with no end counts as speech until the next segment starts, at most :data:`CUE_MAX_S`."""
    # Sorted on the start alone: two segments can share a start, and comparing their dicts raises TypeError (#4926).
    rows = sorted(
        (
            (float(c["start"]), c)
            for c in segments
            if isinstance(c, dict) and c.get("start") is not None and _is_speech(str(c.get("text") or ""))
        ),
        key=lambda r: r[0],
    )
    out = []
    for i, (start, c) in enumerate(rows):
        end = c.get("end")
        if end is None and c.get("duration") is not None:
            end = start + float(c["duration"])
        if end is None:
            nxt = rows[i + 1][0] if i + 1 < len(rows) else start + CUE_MAX_S
            end = min(nxt, start + CUE_MAX_S)
        out.append((start, max(float(end), start)))
    return out


def dropout_reference(video_id: str) -> list[tuple[float, float]] | None:
    """The reference speech for the dropout check: the timed segments of the video's longest transcript in the
    warehouse (YouTube captions, or OpenPublica's transcript for an ``openpublica:`` id). ``None`` when there is none
    or the warehouse can't be read; the check is then skipped and the report says so."""
    try:
        import psycopg2

        from llm.typesafe.screen_transcripts import _database_url

        conn = psycopg2.connect(_database_url(""), connect_timeout=5)
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "select segments from gold.event_documents where video_id = %s and segments is not null "
                    "order by content_length desc nulls last limit 1",
                    (video_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()
    except Exception as err:  # noqa: BLE001 - the check is skipped, never the paid transcript
        logger.warning("No reference transcript for the dropout check ({}): {}", video_id, err)
        return None
    if not row or not row[0]:
        return None
    return reference_intervals(row[0]) or None


def turn_spans(lines: Sequence[str]) -> tuple[list[int], list[float]]:
    """Start seconds and estimated end seconds of stitched turns (``abs_sec | ...`` lines), for :func:`find_dropouts`."""
    turns = parse_turns("\n".join(lines))
    starts = [t.t0_sec for t in turns]
    ends = [t.t0_sec + max(TURN_MIN_S, len(t.text.split()) / WORDS_PER_SECOND) for t in turns]
    return starts, ends


def sort_lines(lines: Sequence[str]) -> list[str]:
    """Stitched turns in time order (stable), so a filled stretch sits where it was said."""
    def at(ln: str) -> int:
        head = ln.split("|", 1)[0].strip()
        return int(head) if head.isdigit() else 0

    return sorted(lines, key=at)


def dropout_lines(text: str, start: int, end: int, retry_no: int, stretch: tuple[int, int]) -> list[str]:
    """A dropout retry's turns, in video seconds, kept only inside the stretch itself: the padding overlaps turns the
    main slice already has."""
    a, b = stretch
    got = absolute_lines(
        text, start, slice_no=DROPOUT_SLICE_NO + retry_no + 1, slice_len=end - start, margin=0
    )
    return [ln for ln in got if a <= int(ln.split("|", 1)[0]) < b]


_DROPOUT_TAG = re.compile(r"-dropout(\d{5})to(\d{5})-raw\.json$")


def slice_tag(start: int, end: int, dropout: bool = False) -> str:
    """The file-name tag of a slice: its start (``01800``), or ``dropout05033to05400`` for a dropout retry, which
    :func:`saved_slice` for a main slice never matches."""
    return f"dropout{start:05d}to{end:05d}" if dropout else f"{start:05d}"


def run_transcribe(ns: argparse.Namespace) -> int:
    """Pass 1 for one meeting (see :func:`_transcribe`). A meeting given with ``ns.media_url`` (an OpenPublica
    recording on archive.org, #3217) has its audio downloaded, cut into the same slices, uploaded through the Gemini
    Files API and sent as audio; every upload and the local audio are deleted when the run ends, however it ends.
    Without ``media_url`` the YouTube path runs exactly as before."""
    media: dict[str, Any] = {"audio": None, "cleanups": []}
    try:
        return _transcribe(ns, media)
    finally:
        _run_cleanups(media["cleanups"])
        if media["audio"] is not None:
            media["audio"].close()


def _run_cleanups(cleanups: list[Callable[[], None]]) -> None:
    while cleanups:
        cleanups.pop()()


def _transcribe(ns: argparse.Namespace, media: dict[str, Any]) -> int:
    """Pass A: the whole meeting as verbatim turns, in slices (pay once; analysis reads this text later).

    The cap holds in the worst case. Before each slice is sent, its worst case (:func:`slice_worst_usd`: the video at
    the audio rate, the real prompt's length and the full output cap) is added to what is already committed:
    ``ns.spent_before_usd`` (real spend the caller counts against the same cap, e.g. a batch's ``spent_on_disk``;
    when the caller gives none, :func:`spent_on_disk` for this video, so ``--cap-usd`` is the video's total), the
    real cost of this run's slices, and every request sent without a reply yet, or dropped and retried, at its own
    worst case. If the sum would pass ``--cap-usd`` the run stops before sending.

    Every request that may be billed is written to a ``-pending.json`` file before it is sent (:class:`PendingRequests`)
    and settled when its reply or final state is saved or the API refuses it, so a timed-out poll, a dropped POST, a
    crash or a reboot still counts in :func:`spent_on_disk` on the next run. ``ns.unconfirmed_usd`` holds the same
    amount for this run.

    A slice whose real cost is over its reserved worst case (more than ``VIDEO_TOKENS_PER_SECOND``) stops the run
    after that slice is saved: the later reservations would be too low for the cap to hold.

    Exit codes: 0 the whole meeting; 1 a slice was refused (HTTP error); 2 nothing sent (no key); 4 stopped at the cap,
    or after a slice that cost more than its worst case (``over_worst_case_slice_second``). On 4 the slices already
    paid for are saved, the partial transcript is written, and a rerun reuses them (their cost counts against the
    rerun's cap, so raise ``--cap-usd`` to finish)."""
    seconds = int(ns.minutes * 60)
    slice_len = int(ns.slice_minutes * 60)
    max_out = slice_max_output_tokens(slice_len)
    spent_before = getattr(ns, "spent_before_usd", None)
    if spent_before is None:
        spent_before = spent_on_disk([ns.video_id])
    spent_before = float(spent_before)
    ns.unconfirmed_usd = 0.0
    est = estimate_cost(seconds)
    logger.info(
        "Estimate for {:.0f} min: ${:.3f}; worst case ${:.3f} a {}-min slice at {:,} output tokens "
        "(cap ${:.2f}, ${:.4f} already spent)",
        ns.minutes,
        est,
        slice_worst_usd(slice_len, max_out),
        slice_len // 60,
        max_out,
        ns.cap_usd,
        spent_before,
    )
    from llm.gemini import keys as key_state

    allow_paid = bool(getattr(ns, "allow_paid_keys", False))
    free_cap = int(getattr(ns, "cap_free_requests", None) or fail.FREE_DAILY_REQUESTS)
    ns.free_requests = int(getattr(ns, "free_requests_before", 0) or 0)
    ns.failure_class = None
    ns.stop_message = None
    key_name = ns.key
    key = dict(_api_keys()).get(key_name)
    if not key:
        logger.error("{} is not set ({})", key_name, fail.NO_KEY)
        ns.failure_class = fail.NO_KEY
        return 2
    if key_name in key_state.set_aside():
        # out of quota today (an earlier run): start on the next key rather than spend a request to learn it
        nxt = fail.next_key(key_name, allow_paid=allow_paid)
        if nxt is None:
            ns.failure_class, ns.stop_message = fail.FREE_DAILY_QUOTA, fail.resume_message()
            logger.error("{} is out of quota and no other key may be used: {}", key_name, ns.stop_message)
            return 5
        logger.warning("{} is set aside; starting on {}", key_name, nxt.name)
        key_name, key = nxt.name, nxt.value
    tier = fail.tier_of(key_name)
    ns.key_names = [key_name]
    out_dir = _cache_dir(ns.video_id)
    stamp = _run_stamp()
    lines: list[str] = []
    tot_in = tot_out = 0
    run_cost = 0.0  # billed dollars: what --cap-usd counts (0 on a free-tier key)
    run_list = 0.0  # the same slices at list price
    stopped_at = None
    over_worst_at: int | None = None
    audio = None
    tokens_per_second = VIDEO_TOKENS_PER_SECOND
    if getattr(ns, "media_url", None):
        from llm.gemini.openpublica_audio import MeetingAudio

        audio = media["audio"] = MeetingAudio(
            ns.media_url,
            out_dir / "_audio",
            key,
            fallback_url=getattr(ns, "fallback_url", None),
            listed_seconds=seconds,  # a download far shorter than the listed meeting is incomplete (#3231)
        )
        tokens_per_second = AUDIO_TOKENS_PER_SECOND

    def committed() -> float:
        return spent_before + run_cost + ns.unconfirmed_usd

    if audio is not None:
        # Download only when a slice will be sent: not when every slice is saved already (a rerun), nor when the cap
        # stops before the first one. Then the file's real length replaces the listed estimate, so no slice starts
        # past the end.
        unsaved = [s for s in range(0, seconds, slice_len) if saved_slice(out_dir, s) is None]
        first_worst = slice_worst_usd(min(slice_len, seconds), max_out, tokens_per_second=tokens_per_second)
        if unsaved and committed() + first_worst <= ns.cap_usd:
            audio.fetch()
            if audio.seconds:
                seconds = int(audio.seconds) + (0 if float(audio.seconds).is_integer() else 1)

    reference = getattr(ns, "dropout_reference", None)
    if reference is None and not getattr(ns, "no_dropout_check", False):
        reference = dropout_reference(ns.video_id)
    dropouts_found: list[tuple[int, int]] = []
    check = {"ran": False}

    def windows() -> Iterator[tuple[int, int, int | None]]:
        """The main slices, then (only once every one of them is read) one retry per dropout (#3257)."""
        for s in range(0, seconds, slice_len):
            yield s, min(s + slice_len, seconds), None
        if not reference:
            return
        check["ran"] = True
        starts, ends = turn_spans(lines)
        dropouts_found.extend(find_dropouts(starts, reference, turn_ends=ends))
        for i, (a, b) in enumerate(dropouts_found):
            logger.warning("Pass 1 has no speech at {}-{}s where the reference does: asking again", a, b)
            yield max(0, a - DROPOUT_PAD_S), min(seconds, b + DROPOUT_PAD_S), i

    for start, end, retry_no in windows():
        _run_cleanups(media["cleanups"])  # the previous slice's upload and local cut, once its request has ended
        tag = slice_tag(start, end, retry_no is not None)
        prompt = transcribe_prompt(
            ns.place, ns.state, ns.date, ns.roster, end - start, earlier=earlier_speakers(lines)
        )
        body = {
            "model": MODEL,
            "background": True,
            "generation_config": {"max_output_tokens": max_out},
            "input": [
                {
                    "type": "video",
                    "uri": youtube_url(ns.video_id),
                    "processing": {
                        "type": "static",
                        "fps": FPS,
                        "start_offset": f"{start}s",
                        "end_offset": f"{end}s",
                    },
                }
                if audio is None
                else None,  # the uploaded slice, filled in once the cap check has passed
                {"type": "text", "text": prompt},
            ],
        }
        reused = saved_slice(out_dir, tag)
        if reused is not None:
            raw = reused
            logger.info("slice {}-{}s: reusing the reply already paid for", start, end)
        else:
            # a token is never shorter than a byte, so the prompt's UTF-8 length bounds its tokens (a long roster)
            worst = slice_worst_usd(
                end - start,
                max_out,
                prompt_tokens=max(SLICE_PROMPT_TOKENS_MAX, len(prompt.encode("utf-8"))),
                tokens_per_second=tokens_per_second,
            )
            if committed() + (0.0 if tier == "free" else worst) > ns.cap_usd:
                logger.warning(
                    "Stopping before slice {}-{}s: ${:.4f} committed, its worst case ${:.4f} would pass the ${:.2f} cap",
                    start,
                    end,
                    committed(),
                    worst,
                    ns.cap_usd,
                )
                stopped_at = start
                break
            if audio is not None:
                body["input"][0], cleanup = audio.slice_input(start, end)
                media["cleanups"].append(cleanup)

            pending = PendingRequests(
                out_dir / f"transcribe-{stamp}-{tag}-pending.json", worst
            )
            unavailable_tries = minute_waits = 0
            slice_stop = False
            raw = None

            def recover(fc: str, start: int = start, end: int = end) -> str:
                """What to do about a failed request of class ``fc``: ``retry``, ``stop`` (the batch waits for the
                free quota), or ``fail``. Waits and key switches happen here."""
                nonlocal key_name, key, tier, unavailable_tries, minute_waits, switched
                _record_failure(ns.video_id, key_name, fc)
                if fc == fail.PER_MINUTE_QUOTA and minute_waits < MINUTE_RETRIES:
                    minute_waits += 1
                    logger.warning(
                        "{}: per-minute limit; waiting {}s and retrying the same key ({} of {})",
                        key_name, MINUTE_WAIT_SECONDS, minute_waits, MINUTE_RETRIES,
                    )
                    time.sleep(MINUTE_WAIT_SECONDS)
                    return "retry"
                if fc == fail.UNAVAILABLE and unavailable_tries < fail.UNAVAILABLE_RETRIES:
                    wait = fail.UNAVAILABLE_BACKOFF_SECONDS[unavailable_tries]
                    unavailable_tries += 1
                    logger.warning(
                        "slice {}-{}s: {}; retry {} of {} in {}s",
                        start, end, fc, unavailable_tries, fail.UNAVAILABLE_RETRIES, wait,
                    )
                    time.sleep(wait)
                    return "retry"
                if fc == fail.FREE_DAILY_QUOTA:
                    key_state.mark_exhausted(
                        key_name, key_state.next_reset(datetime.now(UTC)), key_state.REASON_DAILY
                    )
                    nxt = fail.next_key(key_name, allow_paid=allow_paid)
                    if nxt is not None:
                        logger.warning("{}: daily quota used; switching to {} ({})", key_name, nxt.name, nxt.tier)
                        key_name, key, tier = nxt.name, nxt.value, nxt.tier
                        ns.key_names.append(key_name)
                        switched = True
                        return "retry"
                    ns.failure_class, ns.stop_message = fc, fail.resume_message()
                    return "stop"
                ns.failure_class = fc
                return "fail"

            switched = False
            while True:
                worst_billed = 0.0 if tier == "free" else worst
                if tier == "free" and ns.free_requests >= free_cap:
                    ns.failure_class = fail.FREE_DAILY_QUOTA
                    ns.stop_message = f"free-request cap of {free_cap:,} reached; raise --cap-free-requests or wait for the reset"
                    logger.error("{}", ns.stop_message)
                    return 5
                if committed() + worst_billed > ns.cap_usd:
                    logger.warning("Not sending: the request would pass the cap")
                    stopped_at = start
                    slice_stop = True
                    break
                if switched and audio is not None:
                    # the upload belongs to the old key's project: drop it and upload again under the new key
                    _run_cleanups(media["cleanups"])
                    audio.key = key
                    body["input"][0], cleanup = audio.slice_input(start, end)
                    media["cleanups"].append(cleanup)
                switched = False

                def reserve_retry(
                    worst: float = worst_billed, pending: PendingRequests = pending
                ) -> bool:
                    # The dropped request may have been billed: it stays counted at its worst case, and the retry
                    # goes only if one more fits.
                    if committed() + worst > ns.cap_usd:
                        logger.warning("Not retrying: another request would pass the cap")
                        return False
                    ns.unconfirmed_usd += worst
                    pending.sent()
                    return True

                pending.worst_usd = worst_billed
                pending.sent()
                ns.unconfirmed_usd += worst_billed
                if tier == "free":
                    ns.free_requests += 1
                r = _http(
                    "POST",
                    INTERACTIONS_URL,
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    json=body,
                    timeout=120,
                    before_retry=reserve_retry,
                )
                if r.status_code != 200:
                    ns.unconfirmed_usd -= worst_billed  # refused, so not started and not billed
                    pending.settled()
                    fc = fail.classify_http(r.status_code, r.text)
                    logger.error(
                        "slice {}-{}: {} (HTTP {}): {}", start, end, fc, r.status_code, r.text[:400]
                    )
                    action = recover(fc)
                    if action == "retry":
                        continue
                    return 5 if action == "stop" else 1
                first = r.json()
                pending.started(first.get("id"))
                if audio is not None:
                    audio.in_flight = True  # its upload is kept until the request resolves
                try:
                    raw = _poll(
                        first, key, out_dir / f"transcribe-{stamp}-{tag}-poll.json"
                    )
                except RuntimeError as err:
                    if isinstance(err, InteractionEnded):
                        # It finished without completing: its final state (usage included when it was billed) is saved
                        # for spent_on_disk, and the reservation is settled at the real cost.
                        (out_dir / f"transcribe-{stamp}-{tag}-ended.json").write_text(
                            json.dumps({**err.state, "api_key_name": key_name, "api_key_tier": tier}, indent=1)
                        )
                        ended_cost = gemini_usage_cost(err.state.get("usage") or {})
                        run_list += ended_cost
                        run_cost += fail.billed_usd(ended_cost, tier) or 0.0
                        ns.unconfirmed_usd -= worst_billed
                        pending.settled(interaction_id=err.state.get("id") or first.get("id"))
                        if audio is not None:
                            audio.in_flight = False
                        logger.error(
                            "slice {}-{}s: interaction ended as {!r}: {}",
                            start, end, err.state.get("status"), err.failure_class,
                        )
                        if err.failure_class and ended_cost <= worst:
                            action = recover(err.failure_class)
                            if action == "retry":
                                continue
                            if action == "stop":
                                return 5
                        if ended_cost > worst:
                            # Same stop as a completed slice over its worst case: the per-second assumption is wrong.
                            logger.error(
                                "slice {}-{}s ended incomplete at ${:.4f}, over its worst case ${:.4f}: stopping "
                                "(check VIDEO_TOKENS_PER_SECOND)",
                                start,
                                end,
                                ended_cost,
                                worst,
                            )
                            over_worst_at = start
                            if end < seconds:
                                stopped_at = end
                            slice_stop = True
                            break
                    elif not getattr(err, "failure_class", None):
                        err.failure_class = fail.UNAVAILABLE  # still running at the poll limit
                    # Still running at the poll limit, or the poll failed: its worst case stays counted, on disk too.
                    if not video_ended_before(start, end, seconds, lines):
                        raise
                    # The length is estimated from the captions plus a margin, so the last slice can start at or just
                    # past the video's end, which Gemini refuses (INVALID_ARGUMENT). Speech already reached within
                    # END_MARGIN_S of it, so the transcript is whole (pilot 12-10: 2 of 20 meetings).
                    logger.warning(
                        "slice {}-{}s refused ({}); speech already ran to {}s, so the video ended: stopping here",
                        start,
                        end,
                        err,
                        last_turn_second(lines),
                    )
                    slice_stop = True
                    break
                break
            if slice_stop:
                break
            usage = raw.get("usage") or {}
            cost = gemini_usage_cost(usage)
            # saved before the reservation is settled: a crash between the two counts it twice, never not at all
            raw = {**raw, "api_key_name": key_name, "api_key_tier": tier}
            (out_dir / f"transcribe-{stamp}-{tag}-raw.json").write_text(
                json.dumps(raw, indent=1)
            )
            ns.unconfirmed_usd -= worst_billed
            pending.settled(interaction_id=raw.get("id") or first.get("id"))
            if audio is not None:
                audio.in_flight = False
            run_list += cost
            run_cost += fail.billed_usd(cost, tier) or 0.0
            if cost > worst:
                # The worst case rests on VIDEO_TOKENS_PER_SECOND; a slice over it means every later reservation is
                # too low and the cap no longer holds, so stop after saving this slice.
                logger.error(
                    "slice {}-{}s cost ${:.4f}, over its worst case ${:.4f}: stopping (check VIDEO_TOKENS_PER_SECOND)",
                    start,
                    end,
                    cost,
                    worst,
                )
                over_worst_at = start
        if reused is not None:
            (out_dir / f"transcribe-{stamp}-{tag}-raw.json").write_text(
                json.dumps(raw, indent=1)
            )
        text = _find_text(raw)
        u = (raw.get("usage") or {}) if reused is None else {}
        tot_in += int(u.get("total_input_tokens") or 0)
        slice_out = int(u.get("total_output_tokens") or 0) + int(
            u.get("total_thought_tokens") or 0
        )
        tot_out += slice_out
        if slice_out >= max_out:
            logger.warning(
                "slice {}-{}s wrote {:,} tokens, the output cap: its transcript may be cut short",
                start,
                end,
                slice_out,
            )
        n = sum(1 for ln in text.splitlines() if ln.count("|") >= 4)
        logger.info(
            "slice {}-{}s: {} turns, in={} out={}",
            start,
            end,
            n,
            u.get("total_input_tokens"),
            u.get("total_output_tokens"),
        )
        if retry_no is None:
            lines.extend(
                absolute_lines(
                    text, start, slice_no=start // slice_len + 1, slice_len=slice_len
                )
            )
        else:
            lines.extend(dropout_lines(text, start, end, retry_no, dropouts_found[retry_no]))
        if over_worst_at is not None:
            if end < seconds:
                stopped_at = end
            break
    cost = round(run_list, 4)  # list price; ``billed_usd`` below is what the key tier bills
    billed = round(run_cost, 4)
    lines = sort_lines(lines)
    dropout_check = "skipped: no reference transcript" if not reference else "ran"
    if reference and not check["ran"]:
        # the run stopped on its last main slice (the cap, a refused slice past the video's end, a slice over its
        # worst case): measure what is missing anyway, with no retry, so nothing passes unchecked
        starts, ends = turn_spans(lines)
        dropouts_found.extend(find_dropouts(starts, reference, turn_ends=ends))
        dropout_check = "ran without retries: the run stopped before they could be sent"
    dropouts_left: list[tuple[int, int]] = []
    if dropouts_found:
        starts, ends = turn_spans(lines)
        gaps = find_dropouts(starts, reference, turn_ends=ends)
        dropouts_left = [g for g in gaps if any(g[0] < b and a < g[1] for a, b in dropouts_found)]
        for a, b in dropouts_left:
            logger.error("Pass 1 still has no speech at {}-{}s after one retry: the meeting stays incomplete", a, b)
    dropouts_filled = [
        d for d in dropouts_found if not any(d[0] < b and a < d[1] for a, b in dropouts_left)
    ]
    (out_dir / f"transcribe-{stamp}.txt").write_text("\n".join(lines))
    _safe_speaker_map(out_dir / f"transcribe-{stamp}.txt", lines)  # #3396: text cues only, never voice
    try:
        from llm.usage.calls import LLMCallUsage, record_llm_call

        record_llm_call(
            provider="gemini",
            model=MODEL,
            usage=LLMCallUsage(input_token_count=tot_in, output_token_count=tot_out),
            is_ok=stopped_at is None and over_worst_at is None,
            error_type=(
                "slice_over_worst_case"
                if over_worst_at is not None
                else None
                if stopped_at is None
                else "stopped_at_cap"
            ),
            api_mode="interactive",
            stage="audio_transcribe",
            video_id=ns.video_id,
            api_key_name=key_name,
            api_key_tier=tier,
            list_usd=cost,
            billed_usd=billed,
        )
    except Exception as err:  # noqa: BLE001 - usage logging must never lose the paid reply
        logger.warning("Usage row not written: {}", err)
    words = sum(len(t.text.split()) for t in parse_turns("\n".join(lines)))
    ns.result = {
        "video_id": ns.video_id,
        "turns": len(lines),
        "words": words,
        "input_tokens": tot_in,
        "output_tokens": tot_out,
        "cost_usd": cost,  # alias of list_usd, for old readers
        "list_usd": cost,
        "billed_usd": billed,
        "api_key_name": key_name,
        "api_key_tier": tier,
        "api_key_names": ns.key_names,
        "free_requests": ns.free_requests,
        "complete": stopped_at is None and not dropouts_left,
        "stopped_at_cap_before_second": stopped_at,
        # the dropout check (#3257): stretches with reference speech and no Pass 1 turn, and those a retry filled
        "dropout_check": dropout_check,
        "dropouts_found": [list(d) for d in dropouts_found],
        "dropouts_filled": [list(d) for d in dropouts_filled],
        "dropouts_left": [list(d) for d in dropouts_left],
        "over_worst_case_slice_second": over_worst_at,
        "file": str(out_dir / f"transcribe-{stamp}.txt"),
        "transcribe_prompt_version": TRANSCRIBE_PROMPT_VERSION,
    }
    if audio is not None:
        ns.result["media_url"] = ns.media_url  # the recording it was read from (#3217)
    from llm.gemini.openpublica_audio import diarization_route

    # youtube_url, archive_audio, or None for a recording the route table doesn't name (#3118, #3119)
    ns.result["diarization_route"] = diarization_route(getattr(ns, "media_url", None))
    (out_dir / f"transcribe-{stamp}.json").write_text(json.dumps(ns.result, indent=1))
    print(json.dumps(ns.result, indent=1))
    return 0 if stopped_at is None and over_worst_at is None else 4


def _record_failure(video_id: str, key_name: str | None, failure_class: str) -> None:
    """One ``llm_calls`` row for a failed Gemini request, its ``error_type`` the failure class (#3412)."""
    try:
        from llm.usage.calls import LLMCallUsage, record_llm_call

        record_llm_call(
            provider="gemini",
            model=MODEL,
            usage=LLMCallUsage(),
            is_ok=False,
            error_type=failure_class,
            api_mode="interactive",
            stage="audio_transcribe",
            video_id=video_id,
            api_key_name=key_name,
            api_key_tier=fail.tier_of(key_name or ""),
            list_usd=0.0,
            billed_usd=0.0,
        )
    except Exception as err:  # noqa: BLE001 - usage logging never breaks a run
        logger.warning("Usage row not written: {}", err)


def _safe_speaker_map(turn_file: Path, lines: Sequence[str]) -> None:
    """Write the meeting-wide speaker map (#3396). It runs after paid slices, so a failure here only warns: it must
    never stop the run before its usage and result are recorded. ``restitch`` makes the map again at no cost."""
    try:
        write_speaker_map(turn_file, lines)
    except Exception as exc:  # noqa: BLE001 - the paid reply's record matters more than the map
        logger.warning("speaker map not written for {}: {}", turn_file.name, exc)


def run_restitch(ns: argparse.Namespace) -> int:
    """Rebuild a transcript file from the saved slice replies of one ``transcribe`` run, at no cost."""
    out_dir = _cache_dir(ns.video_id)
    raws = sorted(
        out_dir.glob(f"transcribe-{ns.stamp}-[0-9][0-9][0-9][0-9][0-9]-raw.json")
    )
    if not raws:
        logger.error("No saved slice replies for run {} in {}", ns.stamp, out_dir)
        return 2
    slice_len = int(ns.slice_minutes * 60)
    lines: list[str] = []
    retries = sorted(out_dir.glob(f"transcribe-{ns.stamp}-dropout*-raw.json"))
    found: list[list[int]] = []
    if retries:
        try:
            found = json.loads((out_dir / f"transcribe-{ns.stamp}.json").read_text()).get("dropouts_found") or []
        except (OSError, ValueError):
            logger.warning("No run report for {}: its {} dropout retries are left out", ns.stamp, len(retries))
    for raw_path in retries:
        m = _DROPOUT_TAG.search(raw_path.name)
        if not m:
            continue
        start, end = int(m.group(1)), int(m.group(2))
        match = [i for i, (a, b) in enumerate(found) if start <= a and b <= end]
        if not match:
            continue
        i = match[0]
        text = _find_text(json.loads(raw_path.read_text()))
        lines.extend(dropout_lines(text, start, end, i, (found[i][0], found[i][1])))
    for raw_path in raws:
        start = int(raw_path.name.split("-")[-2])
        text = _find_text(json.loads(raw_path.read_text()))
        part = absolute_lines(
            text, start, slice_no=start // slice_len + 1, slice_len=slice_len
        )
        logger.info(
            "slice from {}s: {} turns, first at {}s",
            start,
            len(part),
            part[0].split(" | ")[0] if part else "-",
        )
        lines.extend(part)
    lines = sort_lines(lines)
    path = out_dir / f"transcribe-{ns.stamp}.txt"
    path.write_text("\n".join(lines))
    _safe_speaker_map(path, lines)  # meeting-wide labels from text cues, never voice (#3396)
    print(
        json.dumps(
            {"video_id": ns.video_id, "turns": len(lines), "file": str(path)}, indent=1
        )
    )
    return 0


def _gemini_saved_states(out_dir: Path) -> list[Path]:
    """Every saved Gemini interaction state in a video's folder, replies first: completed slice and smoke replies
    (``*-raw.json``), slices that ended without completing (``*-ended.json``), then poll traces (``*-poll.json``),
    which before 12-11 were the only record of an interaction that ended ``incomplete`` (billed, never saved)."""
    return [
        f
        for pattern in ("*-raw.json", "*-ended.json", "*-poll.json")
        for f in sorted(out_dir.glob(pattern))
    ]


def pending_on_disk(video_ids: Sequence[str], seen: set[str] | None = None) -> float:
    """Dollars of requests that may have been billed with no saved reply (``*-pending.json``), each at its worst case,
    plus Claude calls settled with their cost (``paid_usd``) whose Pass 2 report isn't saved yet.

    A request whose interaction id is in ``seen`` (its reply was saved but the file not yet settled) is not counted."""
    total = 0.0
    for vid in video_ids:
        for f in _cache_dir(vid).glob("*-pending.json"):
            try:
                rec = json.loads(f.read_text())
                ids = [i for i in rec.get("interaction_ids") or [] if i in (seen or set())]
                left = max(int(rec.get("requests") or 0) - len(ids), 0)
                total += left * float(rec.get("worst_usd_per_request") or 0)
                total += float(rec.get("paid_usd") or 0)  # a settled Claude call, report not yet written
            except (OSError, ValueError, TypeError) as err:
                # an unreadable reservation can't be priced, and a cap never guesses low: refuse to go on
                raise RuntimeError(f"unreadable pending request file {f}: {err}") from err
    return total


def spent_on_disk(video_ids: Sequence[str]) -> float:
    """Dollars already paid, or possibly paid, for these videos, from what is saved.

    Each Gemini interaction is counted once by id (a reused slice is saved again under a new stamp with the same id),
    from its saved reply, its final state, or its poll trace, priced per input modality by :func:`gemini_usage_cost`.
    Requests still pending (:class:`PendingRequests`) count at their worst case. Each Pass 2 report's Claude cost
    counts once (``recheck`` reports pay nothing and are skipped)."""
    seen: set[str] = set()
    total = 0.0
    for vid in video_ids:
        out_dir = _cache_dir(vid)
        for f in _gemini_saved_states(out_dir):
            try:
                raw = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if not isinstance(raw, dict):
                continue
            key = str(raw.get("id") or f)
            if key in seen or (f.name.endswith("-poll.json") and not raw.get("usage")):
                continue
            seen.add(key)
            if raw.get("api_key_tier") == "free":
                continue  # a free-tier key bills nothing (#3412); a reply with no tier is counted at list price
            # a reply collected from the Batch API is billed at the batch rate (``llm.gemini.audio_batch``)
            mode = "batch" if raw.get("api_mode") == "batch" else "interactive"
            total += gemini_usage_cost(raw.get("usage") or {}, mode)
        for f in out_dir.glob("pass2-*-report.json"):
            try:
                rep = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            if "rechecked_from" not in rep:
                total += rep.get("cost_usd") or 0
                total += rep.get("unconfirmed_batch_usd") or 0  # a batch create that may have queued (#3124)
    total += pending_on_disk(video_ids, seen)
    return round(total, 4)


def run_gate(ns: argparse.Namespace) -> int:
    """Score each meeting for free (warehouse reads only, no paid call) and write ``read`` or ``skip`` with the reason."""
    from llm.gemini import topic_gate

    meetings = json.loads(Path(ns.meetings).read_text())
    ids = [m if isinstance(m, str) else m["video_id"] for m in meetings]
    rows = topic_gate.gate_meetings(ids, read_minutes=ns.read_minutes, max_skip_hits=ns.max_skip_hits)
    Path(ns.out).write_text(json.dumps(rows, indent=1))
    skipped = [r for r in rows if r["decision"] == "skip"]
    logger.success("Gate: {} read, {} skip of {}", len(rows) - len(skipped), len(skipped), len(rows))
    return 0


def _openpublica_item(m: dict[str, Any], ns: argparse.Namespace, ids: Sequence[str]) -> dict[str, Any] | None:
    """One batch meeting read from OpenPublica's speaker-labelled transcript (#3410): no Gemini call, no compare.

    Writes the turn file (``llm.openpublica.turns``; its Haiku role call, when a label is still unknown, is paid out of
    what ``--cap-usd`` has left), then runs Pass 2 on it. Returns ``None`` when the meeting is not an OpenPublica one
    or has no speaker segments, so the caller can leave it out or hand it to Gemini. A meeting whose text is thin
    (#3413) returns only ``{"status": "text_thin", "fallback_reason", "words_per_minute", ...}``: nothing was read."""
    from llm.claude import meeting_pass2 as p2
    from llm.openpublica import turns as op

    if not str(m["video_id"]).startswith("openpublica:"):
        return None
    left = ns.cap_usd - spent_on_disk(ids)
    min_wpm = getattr(ns, "min_openpublica_wpm", None)
    if min_wpm is None:
        min_wpm = op.MIN_WORDS_PER_MINUTE
    min_coverage = getattr(ns, "min_openpublica_coverage", None)
    if min_coverage is None:
        min_coverage = op.MIN_COVERAGE
    rows = op.run([m], _audio_root(), budget_usd=max(left, 0.0), min_wpm=min_wpm, min_coverage=min_coverage)
    got = rows[0]
    if got["status"] == "text_thin":
        # #3413: the caller hands it to Gemini (--allow-gemini) or leaves it out, and records why (thin text, or text
        # that spans too little of the listed length: then also its coverage)
        keys = ("fallback_reason", "words_per_minute", "min_words_per_minute", "coverage", "min_coverage")
        return {"status": "text_thin", **{k: got[k] for k in keys if k in got}}
    if got["status"] != "written":
        return None
    row: dict[str, Any] = {
        **m, "status": "started", "transcript_source": "openpublica", "cost_usd": got["cost_usd"],
        "transcript": got["turns_file"], "role_mix_turns": got["role_mix_turns"],
    }
    a_ns = argparse.Namespace(
        video_id=m["video_id"], place=m["place"], state=m["state"], date=m["date"],
        transcript=got["turns_file"], model=p2.DEFAULT_MODEL, effort="medium", no_escalate=False,
        cap_usd=ns.cap_usd, spent_before_usd=spent_on_disk(ids), transcript_source="openpublica",
    )
    code = run_analyze(a_ns)
    report = getattr(a_ns, "result", None) or {}
    total = round(row["cost_usd"] + (report.get("cost_usd") or 0), 5)
    _tag_row(row, list_usd=total, billed_usd=total)  # Haiku only: no Gemini call, so list price is billed
    row["model_used"] = report.get("model_used")
    row["report"] = str(_cache_dir(m["video_id"])) if report else None
    row["status"] = analyze_status(code)
    return row


def _response_text(resp: httpx.Response) -> str:
    """The body of an error response, or "" when it was streamed and never read: classifying a failure must never
    raise (#3552: ``ResponseNotRead`` here ended a whole batch after one archive.org 502)."""
    try:
        return resp.text
    except (httpx.ResponseNotRead, httpx.StreamError):
        return ""


def _exc_class(err: BaseException) -> str:
    """The failure class of an exception that ended a transcribe run (#3412). An HTTP error from a recording's host
    (archive.org, a government's site), not from Gemini, is a download failure: ``media`` (#3552)."""
    if getattr(err, "failure_class", None):
        return err.failure_class
    if isinstance(err, httpx.HTTPStatusError):
        if err.request.url.host != httpx.URL(INTERACTIONS_URL).host:
            return fail.MEDIA
        return fail.classify_http(err.response.status_code, _response_text(err.response))
    if isinstance(err, httpx.TransportError):
        return fail.UNAVAILABLE
    if isinstance(err, httpx.HTTPError):
        return fail.UNAVAILABLE
    if isinstance(err, (RuntimeError, OSError)):
        return fail.MEDIA  # a download, cut or upload that failed, or a disk error
    return fail.REFUSED


def _tag_row(row: dict[str, Any], *, list_usd: float, billed_usd: float, key_name: str | None = None,
             tier: str | None = None, failure_class: str | None = None) -> None:
    """Put the cost fields every progress row carries on ``row``; ``cost_usd`` stays an alias of ``list_usd``."""
    row["list_usd"] = round(list_usd, 5)
    row["billed_usd"] = round(billed_usd, 5)
    row["cost_usd"] = row["list_usd"]
    row["api_key_name"], row["api_key_tier"] = key_name, tier
    if failure_class:
        row["failure_class"] = failure_class


def _batch_summary(done: Sequence[dict[str, Any]], free_requests: int) -> dict[str, Any]:
    """Billed, list and free-request totals over the progress rows (a row from before #3412 counts at ``cost_usd``)."""
    listed = sum(float(d.get("list_usd", d.get("cost_usd")) or 0) for d in done)
    billed = sum(float(d.get("billed_usd", d.get("cost_usd")) or 0) for d in done)
    return {
        "billed_usd": round(billed, 4),
        "list_usd": round(listed, 4),
        "free_requests": free_requests,
        "failures": _count([d for d in done if d.get("failure_class")], "failure_class"),
        # set aside, not read: each needs Pass 2 split under the price tier before it can be read (#3443)
        "over_price_tier": [
            {"video_id": d.get("video_id"), "place": d.get("place"), "date": d.get("date")}
            for d in done
            if d.get("status") == "analyze_over_tier"
        ],
    }


PASS2_PRICE_TIER_TOKENS = 100_000
"""The Claude price tier a Pass 2 prompt must stay under; ``run_analyze`` sends nothing above it (#3443)."""
PASS2_TOKENS_PER_SECOND_LOW = 6
"""The lowest Pass 2 prompt rate seen, in tokens per second of meeting (Athens: 45k for 124 min is 6.05; Huntsville:
103,882 for 213 min is 8.1). ``run_batch`` sets a meeting aside before transcribing only when even this rate puts its
prompt over the tier (over about 277 minutes), so a meeting that might fit is never skipped on a guess (#3409)."""


def run_batch(ns: argparse.Namespace) -> int:
    """Run transcribe, compare and analyze for each meeting in a JSON list, stopping before the total passes the cap.

    Each meeting is ``{"video_id", "place", "state", "date", "minutes"}``. Before a meeting starts, its Gemini
    estimate plus the Claude worst case (Haiku and a Sonnet re-run at the output cap) must fit in what is left of
    ``--cap-usd``; otherwise the run stops there. The cap itself is held per request: ``run_transcribe`` checks each
    slice's worst case against the batch's spend on disk (:func:`spent_on_disk`, which counts every request that may
    have been billed without a reply at its worst case, from this run or an earlier one that crashed or timed out),
    and ``run_analyze`` gets only what is left. A meeting stopped at the cap stops the batch. A meeting whose transcript fails the caption check is still analysed and marked, so
    the result can be looked at. A ``stopped_over_worst_case`` row does not hold across a rerun: the meeting runs again
    with the same ``VIDEO_TOKENS_PER_SECOND``, so fix that constant before rerunning. Progress is written to ``--out`` after every meeting, so a stopped run loses nothing.

    An OpenPublica meeting (#3217) is ``{"video_id": "openpublica:<id>", "media_url", "place", "state", "date",
    "minutes"}`` (optionally ``fallback_url``, the government's own recording): its audio is downloaded and uploaded
    (``llm.gemini.openpublica_audio``). One with a YouTube copy on the same place and date, read already (a
    ``passed``/``failed_checks`` row in a progress file here) or in the same list, is skipped: the YouTube copy is read.
    """
    from llm.claude import meeting_pass2 as p2

    meetings = json.loads(Path(ns.meetings).read_text())
    if getattr(ns, "gate", False):
        from llm.gemini import topic_gate

        rows = topic_gate.gate_meetings([m["video_id"] for m in meetings])
        for r in rows:
            if r["decision"] == "skip":
                logger.info("Gate skips {}: {}", r["video_id"], r["reason"])
        order = {r["video_id"]: r["priority"] for r in rows if r["decision"] == "read"}
        # most substantive first, so a cap that stops the run early has spent on the meetings that matter
        meetings = sorted((m for m in meetings if m["video_id"] in order), key=lambda m: -order[m["video_id"]])
        logger.info("Gate: reading {} of {} meetings", len(meetings), len(rows))
    if getattr(ns, "ranked", None):
        from llm.claude import side_vote_score

        n = len(meetings)
        # highest side-or-vote score first (#3203); the scorer's skips are dropped, unscored meetings go last
        meetings = side_vote_score.rank_meetings(meetings, side_vote_score.load_rows(ns.ranked))
        logger.info("Ranked: reading {} of {} meetings, highest score first", len(meetings), n)
    duplicates: list[dict[str, Any]] = []
    if any(str(m["video_id"]).startswith("openpublica:") for m in meetings):
        from llm.gemini.openpublica_audio import (
            order_by_duplicate_guard,
            read_youtube_meetings,
        )

        meetings, dropped, unclear = order_by_duplicate_guard(meetings, read_youtube_meetings(_audio_root()))
        for m in dropped:
            yt = m["duplicate_check"].get("youtube_id")
            logger.info("{} {} {}: read once, from its YouTube copy {}", m["video_id"], m["place"], m["date"], yt)
            duplicates.append({**m, "status": "skipped_duplicate", "duplicate_of": yt, "cost_usd": 0.0})
        for m in unclear:
            logger.info("{} {} {}: may be a copy of {}; read last, if the cap allows", m["video_id"], m["place"],
                        m["date"], m["duplicate_check"].get("youtube_id"))
    out_path = Path(ns.out)
    done: list[dict[str, Any]] = (
        json.loads(out_path.read_text()) if out_path.exists() else []
    )
    # A meeting that didn't finish runs again; its saved slices are reused and counted again there, so drop its row
    done = [d for d in done if d.get("status") in FINISHED_STATUSES]
    if duplicates:
        done += [d for d in duplicates if d["video_id"] not in {x["video_id"] for x in done}]
        out_path.write_text(json.dumps(done, indent=1))
    finished = {d["video_id"] for d in done}
    ids = [m["video_id"] for m in meetings]
    # What the list has really cost, read from the saved replies, not from the rows: a meeting whose transcription
    # failed has paid slices but a $0 row, and a rerun that reuses slices adds nothing for them (pilot 12-10: the
    # rows said $2.48, the replies $2.84).
    # Requests that may have been billed but returned no usage (a timed-out poll, a dropped POST) are in it too, at
    # their worst case, from their -pending.json files: so a rerun after a crash still counts them.
    spent = spent_on_disk(ids)
    p = gemini_rates("interactive")
    source = getattr(ns, "transcripts_from", "gemini")
    free_used = 0
    stop_message: str | None = None
    if (source != "openpublica" or getattr(ns, "allow_gemini", False)) and not dict(_api_keys()).get(ns.key):
        # stop before any meeting is marked failed (#3412): a key missing from the environment fails every meeting
        logger.error("{} is not set ({}); stopping before any meeting is read", ns.key, fail.NO_KEY)
        return 2
    for m in meetings:
        if m["video_id"] in finished:
            continue
        if source == "openpublica":
            row = _openpublica_item(m, ns, ids)
            if row is not None and row["status"] == "text_thin":
                fallback = {k: v for k, v in row.items() if k != "status"}
                if not getattr(ns, "allow_gemini", False):
                    logger.info(
                        "{}: OpenPublica text is {} ({} words a minute{}); left out (pass --allow-gemini to transcribe it)",
                        m["video_id"],
                        "short" if fallback["fallback_reason"] == "openpublica_text_short" else "thin",
                        fallback["words_per_minute"],
                        f", {fallback['coverage']:.0%} of the listed length" if "coverage" in fallback else "",
                    )
                    done.append({**m, "status": "skipped_openpublica_text_thin", "transcript_source": None, "cost_usd": 0.0, **fallback})
                    out_path.write_text(json.dumps(done, indent=1))
                    continue
                # read with Gemini below; the progress row keeps why (transcript_source is set to gemini there)
                m = {**m, **fallback}
                row = None
            if row is not None:
                done.append(row)
                spent = spent_on_disk(ids)
                out_path.write_text(json.dumps(done, indent=1))
                if row["status"] not in ("passed", "failed_checks"):
                    if row["status"].startswith("analyze_stopped") or row["status"] == "stopped_at_cap":
                        logger.error("Stopping: {}", row["status"])
                        break
                    continue
                logger.success(
                    "{} {}: {} from the OpenPublica transcript for ${:.4f}; total ${:.4f} of ${:.2f}",
                    m["place"], m["date"], row["status"], row["cost_usd"], spent, ns.cap_usd,
                )
                continue
            if not getattr(ns, "allow_gemini", False):
                logger.info("{}: no OpenPublica speaker segments; left out (pass --allow-gemini to transcribe it)", m["video_id"])
                done.append({**m, "status": "skipped_no_openpublica_speakers", "transcript_source": None, "cost_usd": 0.0})
                out_path.write_text(json.dumps(done, indent=1))
                continue
        if not m.get("minutes"):
            # never guess a length: slices past the end of a video are refused (#3442)
            logger.warning("{} {} {}: no length in the list; left out", m["video_id"], m["place"], m["date"])
            done.append({**m, "status": "skipped_no_length", "cost_usd": 0.0})
            out_path.write_text(json.dumps(done, indent=1))
            continue
        secs = m["minutes"] * 60
        if secs * PASS2_TOKENS_PER_SECOND_LOW > PASS2_PRICE_TIER_TOKENS:
            # even at the lowest prompt rate seen, Pass 2 would refuse it: spend nothing transcribing it (#3409)
            logger.warning(
                "{} {} {}: {:g} minutes is over the Pass 2 price tier even at {} prompt tokens a second; set aside "
                "before transcribing",
                m["video_id"], m["place"], m["date"], m["minutes"], PASS2_TOKENS_PER_SECOND_LOW,
            )
            done.append({**m, "status": "analyze_over_tier", "over_tier_estimated": True, "cost_usd": 0.0})
            out_path.write_text(json.dumps(done, indent=1))
            continue
        tps = AUDIO_TOKENS_PER_SECOND if m.get("media_url") else VIDEO_TOKENS_PER_SECOND
        gem = (
            secs * tps * p["audio_input_usd_per_1m"] / 1e6
            + (secs / 3600) * 40_000 * p["output_usd_per_1m"] / 1e6
        )
        # about 6-7 prompt tokens a second of meeting (Athens: 45k for 124 min; Birmingham: 86k for 210 min)
        prompt_tokens = int(secs * 8)
        claude = p2.estimate_usd(p2.DEFAULT_MODEL, prompt_tokens) + p2.estimate_usd(
            p2.ESCALATION_MODEL, prompt_tokens
        )
        if spent + gem + claude > ns.cap_usd:
            logger.warning(
                "Stopping before {}: ${:.3f} spent or possibly billed, ${:.3f} more would pass the ${:.2f} cap",
                m["video_id"],
                spent,
                gem + claude,
                ns.cap_usd,
            )
            break
        row: dict[str, Any] = {**m, "status": "started", "cost_usd": 0.0, "transcript_source": "gemini"}
        _tag_row(row, list_usd=0.0, billed_usd=0.0)
        base = {
            "video_id": m["video_id"],
            "place": m["place"],
            "state": m["state"],
            "date": m["date"],
        }
        t_ns = argparse.Namespace(
            **base,
            minutes=m["minutes"],
            slice_minutes=30,
            roster=[],
            key=ns.key,
            cap_usd=ns.cap_usd,
            spent_before_usd=spent,
            allow_paid_keys=getattr(ns, "allow_paid_keys", False),
            cap_free_requests=getattr(ns, "cap_free_requests", None),
            free_requests_before=free_used,
        )
        if m.get("media_url"):  # an OpenPublica recording (#3217); YouTube meetings never carry these
            t_ns.media_url = m["media_url"]
            t_ns.fallback_url = m.get("fallback_url")
        try:
            code = run_transcribe(t_ns)
        except RuntimeError as err:
            from llm.gemini.openpublica_audio import DownloadRefused

            if not isinstance(err, DownloadRefused):
                err_class = _exc_class(err)
                logger.error("{}: transcribe stopped ({}): {}", m["video_id"], err_class, err)
                code = 9
            else:
                # a 403 or a repeated 429 means stop, not move on to the next file on the same host (AGENTS.md)
                row["status"] = "download_refused"
                row["failure_class"] = fail.MEDIA
                done.append(row)
                out_path.write_text(json.dumps(done, indent=1))
                logger.error("{}: {}; stopping the batch", m["video_id"], err)
                return 1
        except (httpx.HTTPError, ValueError, OSError) as err:
            # one meeting's failed download (an HTTP error, a disk error) fails that meeting; the batch goes on (#3552)
            err_class = _exc_class(err)
            logger.error("{}: transcribe stopped ({}): {}", m["video_id"], err_class, err)
            code = 9
        free_used = getattr(t_ns, "free_requests", free_used)
        t_res = getattr(t_ns, "result", None) or {}
        row_key = (t_res.get("api_key_name") or (getattr(t_ns, "key_names", None) or [ns.key])[-1])
        row_tier = t_res.get("api_key_tier") or fail.tier_of(row_key)
        if code == 2 and getattr(t_ns, "failure_class", None) == fail.NO_KEY:
            logger.error("{} is not set ({}); stopping the batch, {} not marked failed", ns.key, fail.NO_KEY, m["video_id"])
            return 2
        if code == 5:
            # the free quota is used: the meeting is not failed, its saved slices are reused by the rerun
            logger.error("{}: stopping the batch: {}", m["video_id"], t_ns.stop_message)
            stop_message = t_ns.stop_message
            break
        if code == 9 and getattr(t_ns, "failure_class", None) is None:
            _record_failure(m["video_id"], row_key, err_class)
        if code == 4:
            over = (getattr(t_ns, "result", None) or {}).get("over_worst_case_slice_second")
            row["status"] = "stopped_over_worst_case" if over is not None else "stopped_at_cap"
            _tag_row(row, list_usd=t_res.get("list_usd") or 0.0, billed_usd=t_res.get("billed_usd") or 0.0,
                     key_name=row_key, tier=row_tier)
            spent = spent_on_disk(ids)
            done.append(row)
            out_path.write_text(json.dumps(done, indent=1))
            logger.warning(
                "{}: stopped at the cap mid-meeting; its paid slices are saved for a rerun. Stopping the batch",
                m["video_id"],
            )
            break
        if code != 0 or not getattr(t_ns, "result", None):
            row["status"] = f"transcribe_failed_{code}"
            failure_class = getattr(t_ns, "failure_class", None) or (err_class if code == 9 else fail.REFUSED)
            _tag_row(row, list_usd=t_res.get("list_usd") or 0.0, billed_usd=t_res.get("billed_usd") or 0.0,
                     key_name=row_key, tier=row_tier, failure_class=failure_class)
            spent = spent_on_disk(ids)
            done.append(row)
            out_path.write_text(json.dumps(done, indent=1))
            logger.error(
                "{}: transcribe failed ({}, {}); skipping it (a rerun reuses its saved slices)",
                m["video_id"],
                code,
                failure_class,
            )
            continue
        gem_list = t_res.get("list_usd", t_res.get("cost_usd")) or 0.0
        gem_billed = t_res.get("billed_usd", gem_list)
        row["transcript"] = t_ns.result["file"]
        row["complete"] = t_res.get("complete")
        row["dropouts_left"] = t_res.get("dropouts_left") or []  # still empty after one retry (#3257)
        c_ns = argparse.Namespace(
            video_id=m["video_id"], transcript=t_ns.result["file"]
        )
        run_compare(c_ns)
        cmp = getattr(c_ns, "result", None) or {}
        row["compare"] = {
            k: cmp.get(k)
            for k in (
                "word_recall",
                "match_rate",
                "passed",
                "median_offset_seconds_before_snap",
            )
        }
        transcript = cmp.get("snapped_file") or t_ns.result["file"]
        a_ns = argparse.Namespace(
            **base,
            transcript=transcript,
            model=p2.DEFAULT_MODEL,
            effort="medium",
            no_escalate=False,
            # Claude may use whatever the batch has left: the per-meeting figure above is only an estimate
            cap_usd=ns.cap_usd,
            spent_before_usd=spent_on_disk(ids),
        )
        code = run_analyze(a_ns)
        report = getattr(a_ns, "result", None) or {}
        claude = report.get("cost_usd") or 0  # Claude is billed at list price
        _tag_row(row, list_usd=gem_list + claude, billed_usd=gem_billed + claude, key_name=row_key, tier=row_tier)
        row["model_used"] = report.get("model_used")
        row["report"] = str(_cache_dir(m["video_id"])) if report else None
        row["status"] = analyze_status(code)
        done.append(row)
        spent = spent_on_disk(ids)
        out_path.write_text(json.dumps(done, indent=1))
        logger.success(
            "{} {}: {} for ${:.4f} billed (${:.4f} at list, {}); total ${:.4f} of ${:.2f}",
            m["place"],
            m["date"],
            row["status"],
            row["billed_usd"],
            row["list_usd"],
            row_tier,
            spent,
            ns.cap_usd,
        )
        if code == OVER_PRICE_TIER:
            logger.warning("{} {}: set aside, the transcript is over the price tier; going on", m["place"], m["date"])
            continue
        if code not in (0, 1):
            logger.error("Stopping: analyze ended with code {}", code)
            return 1
    summary = _batch_summary(done, free_used)
    logger.info(
        "Billed ${:.4f}, list ${:.4f}, {:,} free-tier requests this run",
        summary["billed_usd"], summary["list_usd"], free_used,
    )
    print(
        json.dumps(
            {
                "meetings": len(done),
                **summary,
                "stopped": stop_message,
                "spent_usd": spent,
                "possibly_billed_usd": round(pending_on_disk(ids), 4),
                "skipped_duplicates": len(duplicates),
                "by_transcript_source": _count(done, "transcript_source"),
                "out": str(out_path),
            },
            indent=1,
        )
    )
    return 3 if stop_message else 0


def load_caption_cues(video_id: str) -> list[tuple[float, str]]:
    """Timed YouTube caption cues for a video from the warehouse (read-only)."""
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url

    conn = psycopg2.connect(_database_url(""))
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select segments from gold.event_documents where video_id = %s and segments is not null "
                "order by content_length desc nulls last limit 1",
                (video_id,),
            )
            row = cur.fetchone()
    finally:
        conn.close()
    if not row or not row[0]:
        return []
    return sorted(
        (float(c["start"]), c.get("text") or "")
        for c in row[0]
        if c.get("start") is not None
    )


def run_compare(ns: argparse.Namespace) -> int:
    """Pass 0 checks: snap a stored transcript to the captions and report completeness and invented-text rates."""
    path = Path(ns.transcript)
    turns = parse_turns(path.read_text())
    if not turns:
        logger.error("No 'abs_sec | speaker | role | name | text' turns in {}", path)
        return 2
    cues = load_caption_cues(ns.video_id)
    if not cues:
        logger.warning(
            "No caption cues for {}: nothing to compare or snap", ns.video_id
        )
        return 1
    snapped, metrics = snap_to_captions(turns, cues)
    out = path.with_name(path.stem + "-snapped.txt")
    out.write_text(
        "\n".join(
            f"{t.t0_sec} | {t.speaker} | {t.role} | {t.name} | {t.text}"
            for t in snapped
        )
    )
    metrics.update(
        {
            "video_id": ns.video_id,
            "compare_source": "youtube_captions",
            "snapped_file": str(out),
        }
    )
    path.with_name(path.stem + "-compare.json").write_text(
        json.dumps(metrics, indent=1)
    )
    ns.result = metrics
    print(json.dumps(metrics, indent=1))
    return 0 if metrics["passed"] else 1


#: Statuses a Claude request is retried on. Each was refused before any output (not billed), so a retry adds nothing to
#: what the call can cost. The client is built with ``max_retries=0``: the SDK's own retries would also resend after
#: a dropped connection or a timeout, which may have been billed, and nothing here would count them.
CLAUDE_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504, 529})
CLAUDE_RETRIES = 2
CLAUDE_RETRY_WAIT_S = 10.0


def _refused_before_output(err: BaseException) -> bool:
    """True when the API refused a request with an HTTP error status, before any output (not billed).

    An ``error`` event inside a streamed reply (``overloaded_error`` part way through an answer) is raised by the SDK
    as an ``APIStatusError`` too, but on the 200 response the stream came on: tokens may have been generated, so it is
    not a refusal."""
    import anthropic

    return isinstance(err, anthropic.APIStatusError) and getattr(err, "status_code", None) != 200


def _is_transport_error(err: BaseException) -> bool:
    """True for a failure of the connection, not of the request or the answer: a dropped or refused connection, a
    timeout, a protocol error such as ``RemoteProtocolError: peer closed connection``, or an ``error`` event in the
    middle of a stream (an APIStatusError on a 200 response). These are retried once on the same model (#3097)."""
    import anthropic

    if isinstance(err, (anthropic.APIConnectionError, httpx.TransportError)):
        return True  # APITimeoutError is an APIConnectionError
    return isinstance(err, anthropic.APIStatusError) and getattr(err, "status_code", None) == 200


def _claude_attempt(
    client: Any,
    model: str,
    system: str | list[dict[str, Any]],
    user_text: str,
    turns: list,
    slugs: set[str],
    ns: argparse.Namespace,
    reply_path: Path,
    prompt_tokens: int = 0,
    pending: PendingRequests | None = None,
    prefix_tokens: int = 0,
) -> dict:
    """One Pass 2 call on Claude and its code checks.

    The reply is written to ``reply_path`` as soon as it arrives, before anything that can fail, so a paid answer is
    never lost. A bad answer (refusal, cut off, empty, wrong shape) doesn't raise: the checks say what failed. An API
    error (credit, auth, network, rate limit) is returned in ``api_error`` for the caller to stop on.

    A request the API refused with an error status (402, 429, 5xx, before any output) was not run and costs nothing;
    a 429 or 5xx is retried up to ``CLAUDE_RETRIES`` times. Any other failure with no usage may have been billed (a
    stream dropped or an error event mid-answer) and is counted at its worst case (``estimate_usd(model,
    prompt_tokens)``, ``cost_estimated``), so the report, and ``spent_on_disk`` after it, never record $0 for it.

    ``pending`` holds the request on disk at its worst case while it is out, and is settled with its cost once the
    call ends, so a crash or kill before the report is written still leaves it counted (:func:`spent_on_disk`).

    ``system`` is the cached-prefix block list (:func:`meeting_pass2.build_system_blocks`); ``prefix_tokens`` is an
    upper bound on its size, priced at the cache-write rate in the worst case. The result carries ``retry_reason``:
    set when the call failed in transport, came back empty, or came back with no JSON, so the caller repeats it once on
    the same model instead of escalating (:func:`meeting_pass2.next_action`)."""
    import anthropic

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import call_claude_analysis
    from llm.usage.calls import record_llm_call

    text, usage, error, api_error = "", None, None, None
    refused = False
    transport = empty = False
    for try_no in range(CLAUDE_RETRIES + 1):
        if pending is not None:
            pending.sent()
        refused = False
        try:
            result = call_claude_analysis(
                model=model,
                system=system,
                user_text=user_text,
                max_tokens=p2.MAX_OUTPUT_TOKENS,
                effort=ns.effort,
                cache=False,  # the cached prefix is marked on the system block; the transcript is never read again
                client=client,
            )
            text, usage = result.text, result.usage
        except anthropic.APIError as err:
            api_error = f"{type(err).__name__}: {getattr(err, 'message', err)}"
            error = api_error
            refused = _refused_before_output(err)
            transport = not refused and _is_transport_error(err)
            if refused and pending is not None:
                pending.settled()  # refused: not run, not billed
            if (
                refused
                and getattr(err, "status_code", None) in CLAUDE_RETRY_STATUSES
                and try_no < CLAUDE_RETRIES
            ):
                logger.warning("{} refused ({}); retrying", model, api_error)
                time.sleep(CLAUDE_RETRY_WAIT_S * (try_no + 1))
                text, usage, error, api_error = "", None, None, None
                transport = False
                continue
        except Exception as err:  # noqa: BLE001 - refusal, truncation or empty answer: record it and let the checks fail
            error = f"{type(err).__name__}: {err}"
            usage = getattr(err, "usage", None)
            text = getattr(err, "text", "") or ""
            transport = _is_transport_error(err)
            empty = isinstance(err, RuntimeError) and str(err).startswith("Empty response")
        break
    if text:
        reply_path.write_text(text)
    cost = p2.cost_usd(model, usage)
    estimated = cost is None and error is not None and not refused
    if estimated:
        cost = p2.estimate_usd(model, prompt_tokens, cache_write_tokens=prefix_tokens)
    if pending is not None and not refused:
        # its cost now (actual, or worst case when unknown): stays on disk until the report records it
        pending.settled(cost if cost is not None else pending.worst_usd)
    try:
        record_llm_call(
            provider="anthropic",
            model=model,
            usage=usage,
            is_ok=error is None,
            error_type=error.split(":")[0] if error else None,
            api_mode="interactive",
            stage="transcript_analysis",
            video_id=ns.video_id,
        )
    except Exception as err:  # noqa: BLE001 - usage logging must never lose the paid reply
        logger.warning("Usage row not written: {}", err)
    check = (
        p2.check_answer(text, turns, slugs)
        if not error
        else p2.Pass2Check(parsed=False, parse_error=error)
    )
    # a transport failure that the API reported as an error is retried once, not escalated; not when it was a
    # refused status (those were retried above and are an API error to stop on)
    retry = None if refused else p2.retry_reason(check, transport_error=transport, empty=empty)
    return {
        "model": model,
        "retry_reason": retry,
        "cache_read_tokens": getattr(usage, "cached_input_token_count", None),
        "cache_write_tokens": getattr(usage, "cache_write_token_count", None),
        "text": text,
        "usage": usage,
        "error": error,
        "api_error": api_error,
        "check": check,
        "cost_usd": cost,
        "cost_estimated": estimated,
        "reply_file": str(reply_path) if text else None,
    }


def pass2_report(
    video_id: str,
    transcript: Path,
    n_turns: int,
    tokens: int,
    attempts: list[dict[str, Any]],
    transcript_source: str = "gemini",
) -> dict[str, Any]:
    """The Pass 2 report for a meeting from its attempts (oldest first); the last one is the answer."""
    from llm.claude import meeting_pass2 as p2

    final = attempts[-1]
    check = final["check"]
    reasons = check.needs_escalation()
    return {
        "video_id": video_id,
        # the transcript source is part of the version (#3410): a read from OpenPublica's transcript is a separate row
        "prompt_version": p2.PROMPT_VERSION if transcript_source == "gemini" else f"{p2.PROMPT_VERSION}+{transcript_source}",
        "transcript_source": transcript_source,
        "transcript": str(transcript),
        "turns": n_turns,
        "prompt_tokens": tokens,
        "attempts": p2.attempt_rows(attempts),
        "cost_usd": round(sum(a["cost_usd"] or 0 for a in attempts), 5),
        "model_used": final["model"],
        "passed": not reasons,
        "problems": reasons,
        "summary": check.data.get("summary"),
        "meeting": check.data.get("meeting"),
        "items": check.data.get("items"),
        "votes": check.data.get("votes"),
        "outcomes": check.outcomes,
        "outcome_notes": check.outcome_notes,
        "sides_kept": check.sides_kept,
        "sides_dropped": check.sides_dropped,
        "flags": check.data.get("flags"),
        "missed_items_audit": check.data.get("missed_items_audit"),
    }


def worst_case_usd(
    model: str,
    tokens: int,
    prefix_tokens: int,
    *,
    escalate: bool,
    retries: int,
    mode: str = "interactive",
) -> float:
    """The most one meeting's Pass 2 can cost: ``model`` and its ``retries`` retries, and, when ``escalate``, Sonnet and
    its retries, each at the output cap with the cached prefix priced as a cache write (so no read is assumed)."""
    from llm.claude import meeting_pass2 as p2

    def one(m: str) -> float:
        return p2.estimate_usd(m, tokens, mode, cache_write_tokens=prefix_tokens)

    total = (1 + retries) * one(model)
    if escalate and model != p2.ESCALATION_MODEL:
        total += (1 + retries) * one(p2.ESCALATION_MODEL)
    return round(total, 5)


OVER_PRICE_TIER = 4
"""run_analyze's exit code when the Pass 2 prompt is over the 100,000-token price tier and cannot be chunked (#3443)."""
# A batch row in one of these is done: a rerun skips it. Over-tier without a chunkable transcript stays set aside;
# chunked Pass 2 (#3443) writes passed / failed_checks like a normal analyze.
FINISHED_STATUSES = ("passed", "failed_checks", "analyze_over_tier")


def analyze_status(code: int) -> str:
    """A batch row's status from run_analyze's exit code."""
    return {0: "passed", 1: "failed_checks", OVER_PRICE_TIER: "analyze_over_tier"}.get(code, f"analyze_stopped_{code}")


def run_analyze(ns: argparse.Namespace) -> int:
    """Pass 2: summary, items, votes and quoted sides from a stored Pass 1 transcript, on Claude (owner, 2026-12-10).

    The worst case (both calls at the output cap) plus what is already spent must fit under ``--cap-usd``:
    ``ns.spent_before_usd`` when the caller gives it (a batch's :func:`spent_on_disk`), else :func:`spent_on_disk` for
    this video, so standalone ``--cap-usd`` is the video's total, Gemini slices and earlier reports included.

    When the full prompt is over the 100,000-token price tier, the transcript is read in consecutive turn windows
    under the tier and the answers are merged (#3443). Exit codes: 0 passed the checks; 1 paid, but the final answer
    failed the checks; 2 nothing was sent (no turns, over the cap, or the API refused before any call); 3 an API error
    stopped the run after it began; 4 nothing was sent because the prompt is over the tier and cannot be chunked
    (fixed instructions alone are over, or a single turn is) — a batch sets that meeting aside and goes on."""
    import anthropic

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import (
        ClaudeCountTokensError,
        ClaudePromptTooLongError,
        guard_prompt_length,
    )

    path = Path(ns.transcript)
    turns = p2.number_turns(parse_turns(path.read_text()))
    if not turns:
        logger.error("No 'abs_sec | speaker | role | name | text' turns in {}", path)
        return 2
    subqs = tier1_subquestions()
    slugs = {slug for _, slug, _ in subqs}
    system = p2.build_system_blocks(subqs)
    # an upper bound on the cached prefix's tokens, to price it at the cache-write rate in the worst case
    prefix_chars = sum(len(block["text"]) for block in system)
    user_text = p2.build_user(
        place=ns.place,
        state=ns.state,
        meeting_date=ns.date,
        transcript=p2.render_transcript(turns),
    )
    # no SDK retries on the paid call (see CLAUDE_RETRY_STATUSES); counting tokens is free, so it may retry
    client = anthropic.Anthropic(max_retries=0)
    try:
        tokens = guard_prompt_length(
            anthropic.Anthropic(max_retries=2),
            model=ns.model,
            system=system,
            user_text=user_text,
            max_prompt_tokens=PASS2_PRICE_TIER_TOKENS,
        )
    except ClaudePromptTooLongError as err:
        logger.warning(
            "Full Pass 2 prompt is over the price tier ({}); reading the transcript in windows (#3443)",
            getattr(err, "message", err),
        )
        return _run_analyze_chunked(
            ns,
            path=path,
            turns=turns,
            system=system,
            prefix_chars=prefix_chars,
            slugs=slugs,
            client=client,
            over_tier_message=str(getattr(err, "message", err)),
        )
    except (ClaudeCountTokensError, anthropic.APIError) as err:
        logger.error("Not sent: {}", getattr(err, "message", err))
        return 2
    tokens = tokens or 0
    prefix = min(tokens, prefix_chars // 2)
    worst = worst_case_usd(
        ns.model, tokens, prefix, escalate=not ns.no_escalate, retries=p2.RETRIES_PER_MODEL
    )
    spent_before = getattr(ns, "spent_before_usd", None)
    if spent_before is None:
        spent_before = spent_on_disk([ns.video_id])
    spent_before = float(spent_before)
    logger.info(
        "{} turns, {:,} prompt tokens; worst case ${:.4f} at {:,} output tokens a call, with a retry and an "
        "escalation (cap ${:.2f}, ${:.4f} already spent)",
        len(turns),
        tokens,
        worst,
        p2.MAX_OUTPUT_TOKENS,
        ns.cap_usd,
        spent_before,
    )
    if spent_before + worst > ns.cap_usd:
        logger.error("Worst-case estimate plus what is already spent is over the cap; not sending")
        return 2

    out_dir = _cache_dir(ns.video_id)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    held: list[PendingRequests] = []

    def attempt(model: str, n: int = 0) -> dict:
        tag = f"-retry{n}" if n else ""
        reply = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-{model}{tag}-reply.txt"
        pending = PendingRequests(
            out_dir / f"{p2.PROMPT_VERSION}-{stamp}-{model}{tag}-pending.json",
            p2.estimate_usd(model, tokens, cache_write_tokens=prefix),
        )
        held.append(pending)
        return _claude_attempt(
            client, model, system, user_text, turns, slugs, ns, reply, tokens, pending, prefix
        )

    attempts = [attempt(ns.model)]
    # one rule for what comes next (meeting_pass2.next_action): a transport failure or an unparseable reply is
    # repeated once on the same model; only a failed content check escalates to Sonnet
    while True:
        action, model = p2.next_action(attempts, no_escalate=ns.no_escalate)
        if action in ("done", "stop"):
            break
        last = attempts[-1]
        if action == "retry":
            logger.warning(
                "{} attempt failed ({}); retrying once on the same model",
                last["model"],
                last["retry_reason"],
            )
            retries = sum(1 for a in attempts if a["model"] == model)
            attempts.append(attempt(model, retries))
        else:
            logger.warning(
                "{} failed the checks ({}); re-running on {}",
                last["model"],
                "; ".join(last["check"].needs_escalation()),
                model,
            )
            attempts.append(attempt(model))
    reasons = attempts[-1]["check"].needs_escalation()

    final = attempts[-1]
    check = final["check"]
    api_error = final["api_error"]
    report = pass2_report(
        ns.video_id, path, len(turns), tokens, attempts, getattr(ns, "transcript_source", "gemini")
    )
    report_path = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-report.json"
    report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    for pending in held:  # the report now records every attempt's cost
        pending.clear()
    ns.result = report
    brief = {
        k: report[k]
        for k in (
            "video_id",
            "turns",
            "prompt_tokens",
            "attempts",
            "cost_usd",
            "model_used",
            "passed",
            "problems",
            "summary",
            "outcomes",
        )
    }
    brief |= {
        "sides_kept": len(check.sides_kept),
        "sides_dropped": len(check.sides_dropped),
        "report": str(report_path),
    }
    print(json.dumps(brief, indent=1, ensure_ascii=False))
    if api_error:
        paid = any(a["cost_usd"] for a in attempts)
        logger.error(
            "Stopped on an API error ({}): {}",
            "after a paid call" if paid else "nothing billed",
            api_error,
        )
        return 3 if paid else 2
    if reasons:
        logger.warning("Pass 2 failed the checks: {}", reasons)
        return 1
    logger.success("Pass 2 passed on {} for ${}", final["model"], report["cost_usd"])
    return 0


def _run_analyze_chunked(
    ns: argparse.Namespace,
    *,
    path: Path,
    turns: list,
    system: list[dict[str, Any]],
    prefix_chars: int,
    slugs: set[str],
    client: Any,
    over_tier_message: str,
) -> int:
    """Pass 2 in turn windows under the price tier, then one merged report (#3443)."""
    from llm.claude import meeting_pass2 as p2
    from llm.claude import pass2_chunking as chunking
    from llm.claude.text_client import ClaudePromptTooLongError, guard_prompt_length

    try:
        windows = chunking.analyze_windows(
            turns, system_chars=prefix_chars, limit=PASS2_PRICE_TIER_TOKENS
        )
    except ValueError as err:
        logger.error("Not sent (cannot chunk): {} ({})", err, over_tier_message)
        return OVER_PRICE_TIER
    if len(windows) < 2:
        logger.error("Not sent: prompt over the price tier and the transcript does not split ({})", over_tier_message)
        return OVER_PRICE_TIER

    prefix = prefix_chars // 2
    spent_before = getattr(ns, "spent_before_usd", None)
    if spent_before is None:
        spent_before = spent_on_disk([ns.video_id])
    spent_before = float(spent_before)
    # Reserve worst case for every window on the default model (no per-window escalation in this path).
    per_window = p2.estimate_usd(ns.model, PASS2_PRICE_TIER_TOKENS, cache_write_tokens=prefix)
    worst = round(per_window * len(windows), 5)
    logger.info(
        "{} turns over the tier → {:,} windows under {:,} tokens; worst case ${:.4f} "
        "(cap ${:.2f}, ${:.4f} already spent)",
        len(turns),
        len(windows),
        PASS2_PRICE_TIER_TOKENS,
        worst,
        ns.cap_usd,
        spent_before,
    )
    if spent_before + worst > ns.cap_usd:
        logger.error("Worst-case chunked estimate plus what is already spent is over the cap; not sending")
        return 2

    out_dir = _cache_dir(ns.video_id)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    held: list[PendingRequests] = []
    attempts: list[dict[str, Any]] = []
    part_data: list[dict[str, Any]] = []
    counter = __import__("anthropic").Anthropic(max_retries=2)

    for i, window in enumerate(windows, start=1):
        user_text = chunking.build_chunk_user(
            place=ns.place,
            state=ns.state,
            meeting_date=ns.date,
            window=window,
            part=i,
            parts=len(windows),
        )
        try:
            tokens = guard_prompt_length(
                counter,
                model=ns.model,
                system=system,
                user_text=user_text,
                max_prompt_tokens=PASS2_PRICE_TIER_TOKENS,
            ) or 0
        except ClaudePromptTooLongError as err:
            logger.error("Window {} of {} is still over the tier: {}", i, len(windows), err)
            return OVER_PRICE_TIER
        reply = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-chunk{i}-{ns.model}-reply.txt"
        pending = PendingRequests(
            out_dir / f"{p2.PROMPT_VERSION}-{stamp}-chunk{i}-{ns.model}-pending.json",
            p2.estimate_usd(ns.model, tokens, cache_write_tokens=prefix),
        )
        held.append(pending)
        attempt = _claude_attempt(
            client, ns.model, system, user_text, turns, slugs, ns, reply, tokens, pending, prefix
        )
        attempts.append(attempt)
        if attempt.get("api_error"):
            report = pass2_report(
                ns.video_id, path, len(turns), tokens, attempts, getattr(ns, "transcript_source", "gemini")
            )
            report["chunked"] = {"chunks": len(windows), "stopped_at": i}
            report_path = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-report.json"
            report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
            for p in held:
                p.clear()
            ns.result = report
            paid = any(a.get("cost_usd") for a in attempts)
            logger.error("Stopped on an API error in window {}: {}", i, attempt["api_error"])
            return 3 if paid else 2
        if not attempt["check"].parsed:
            logger.error("Window {} of {} returned no usable JSON: {}", i, len(windows), attempt["check"].parse_error)
            # keep going when later windows can still add sides/items; empty part is skipped in the merge
            continue
        part_data.append(attempt["check"].data)

    if not part_data:
        logger.error("Not sent: every Pass 2 window failed to parse")
        for p in held:
            p.clear()
        return OVER_PRICE_TIER

    merged = chunking.merge_pass2_answers(part_data)
    check = p2.check_answer(json.dumps(merged), turns, slugs)
    # Attach the merged answer as the final attempt's check so the report carries sides/outcomes.
    final_attempt = {
        **attempts[-1],
        "check": check,
        "text": json.dumps(merged, ensure_ascii=False),
        "reply_file": str(out_dir / f"{p2.PROMPT_VERSION}-{stamp}-merged-reply.txt"),
        "model": ns.model,
        "chunked": True,
    }
    Path(final_attempt["reply_file"]).write_text(final_attempt["text"], encoding="utf-8")
    report_attempts = list(attempts) + [final_attempt]
    prompt_tokens = sum(int(a.get("prompt_tokens") or 0) for a in attempts) or PASS2_PRICE_TIER_TOKENS
    report = pass2_report(
        ns.video_id,
        path,
        len(turns),
        prompt_tokens,
        report_attempts,
        getattr(ns, "transcript_source", "gemini"),
    )
    report["chunked"] = merged.get("_chunked") or {"chunks": len(windows)}
    report_path = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-report.json"
    report_path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    for pending in held:
        pending.clear()
    ns.result = report
    reasons = check.needs_escalation()
    brief = {
        "video_id": ns.video_id,
        "turns": len(turns),
        "chunks": len(windows),
        "cost_usd": report.get("cost_usd"),
        "model_used": report.get("model_used"),
        "passed": not reasons,
        "problems": reasons,
        "report": str(report_path),
    }
    print(json.dumps(brief, indent=1, ensure_ascii=False))
    if reasons:
        logger.warning("Chunked Pass 2 failed the checks: {}", reasons)
        return 1
    logger.success("Chunked Pass 2 passed on {} windows for ${}", len(windows), report.get("cost_usd"))
    return 0


def run_recheck(ns: argparse.Namespace) -> int:
    """Re-run the Pass 2 code checks on the Claude replies already saved, and write a new report. Sends nothing.

    For when the checks change after a run (pilot 12-10: bare speaker labels). Each attempt's saved reply is checked
    again; the first one, in the order they were paid for, that now passes becomes the answer. The cost is what was
    already paid. Exit codes: 0 every meeting passes, 1 some still fail, 2 a meeting had no report or reply."""
    from llm.claude import meeting_pass2 as p2

    subqs = tier1_subquestions()
    slugs = {slug for _, slug, _ in subqs}
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    worst = 0
    for video_id in ns.video_id:
        out_dir = _cache_dir(video_id)
        reports = sorted(
            (p for v in p2.READ_VERSIONS for p in out_dir.glob(f"{v}-*-report.json")),
            key=lambda p: p.name.split("-")[2],  # the run time, so the newest read wins whatever its version
        )
        if not reports:
            logger.error("{}: no Pass 2 report to recheck", video_id)
            worst = max(worst, 2)
            continue
        old = json.loads(reports[-1].read_text())
        turns = p2.number_turns(parse_turns(Path(old["transcript"]).read_text()))
        # every attempt, in the order they were paid for; one with no saved reply (a dropped connection) can't be
        # checked again, so it keeps the failure it was recorded with
        attempts: list[dict[str, Any]] = []
        for a in old.get("attempts", []):
            reply = Path(a.get("reply_file") or "")
            has_reply = reply.is_file()
            check = (
                p2.check_answer(reply.read_text(), turns, slugs)
                if has_reply
                else p2.Pass2Check(parsed=False, parse_error=a.get("error") or "no saved reply")
            )
            attempts.append(
                {
                    "model": a["model"],
                    "check": check,
                    "has_reply": has_reply,
                    "error": a.get("error"),
                    "cost_usd": a.get("cost_usd"),
                    "cost_estimated": a.get("cost_estimated", False),
                    "reply_file": a.get("reply_file"),
                    "retry_reason": a.get("retry_reason"),
                    "cache_read_tokens": a.get("cache_read_tokens"),
                    "cache_write_tokens": a.get("cache_write_tokens"),
                    # why the run went on from this attempt, as recorded then, for when the checks now pass it
                    "recorded_reasons": a.get("problems") or a.get("escalation_reasons") or [],
                }
            )
        if not any(a["has_reply"] for a in attempts):
            logger.error("{}: no saved reply to recheck", video_id)
            worst = max(worst, 2)
            continue
        final_idx = next(
            (i for i, a in enumerate(attempts) if a["has_reply"] and not a["check"].needs_escalation()),
            len(attempts) - 1,
        )
        final_a, check = attempts[final_idx], attempts[final_idx]["check"]
        reasons = check.needs_escalation()
        report = {
            **old,
            "rechecked_from": str(reports[-1]),
            "attempts": p2.attempt_rows(attempts),
            "model_used": final_a["model"],
            "passed": not reasons,
            "problems": reasons,
            "summary": check.data.get("summary"),
            "meeting": check.data.get("meeting"),
            "items": check.data.get("items"),
            "votes": check.data.get("votes"),
            "outcomes": check.outcomes,
            "outcome_notes": check.outcome_notes,
            "sides_kept": check.sides_kept,
            "sides_dropped": check.sides_dropped,
            "flags": check.data.get("flags"),
            "missed_items_audit": check.data.get("missed_items_audit"),
        }
        # a recheck asks nothing new, so the report keeps the version of the prompt that was paid for
        read_version = "-".join(reports[-1].name.split("-")[:2])
        path = out_dir / f"{read_version}-{stamp}-report.json"
        path.write_text(json.dumps(report, indent=1, ensure_ascii=False))
        logger.info(
            "{}: {} on {} ({} sides kept, {} dropped; was {}){}",
            video_id,
            "passed" if not reasons else "still fails",
            final_a["model"],
            len(check.sides_kept),
            len(check.sides_dropped),
            "passed" if old.get("passed") else "failed",
            "" if not reasons else ": " + "; ".join(reasons),
        )
        worst = max(worst, 0 if not reasons else 1)
    return worst


# --- Pass 2 through the Message Batches API (#3097) ---------------------------------------------------------------
#
# ``analyze-batch`` sends Pass 2 for many stored transcripts as one batch at half price; ``collect-analyze-batch``
# reads the results, runs the same code checks and the same :func:`meeting_pass2.next_action` rule as ``analyze``, and
# submits what still needs doing (a retry on the same model, an escalation to Sonnet) as the next batch. Each
# request's worst case (output at the cap, the cached prefix as a cache write, batch prices) is written to the
# meeting's ``*-pending.json`` before the batch is created, and :func:`spent_on_disk` counts it until the request is
# settled with its real cost, so the cap holds across a crash and across stages.


def _batches_dir() -> Path:
    root = Path(os.environ.get("OPEN_NAVIGATOR_ROOT", Path(__file__).resolve().parents[5]))
    d = root / "data" / "cache" / "claude_batches"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _latest_transcript(video_id: str) -> Path | None:
    files = sorted(_cache_dir(video_id).glob("transcribe-*-snapped.txt"))
    return files[-1] if files else None


def _meeting_inputs(item: dict[str, Any]) -> tuple[list, str]:
    """(numbered turns, user message) of a meeting item."""
    from llm.claude import meeting_pass2 as p2

    turns = p2.number_turns(parse_turns(Path(item["transcript"]).read_text()))
    user_text = p2.build_user(
        place=item["place"],
        state=item["state"],
        meeting_date=item["date"],
        transcript=p2.render_transcript(turns),
    )
    return turns, user_text


def _batch_request(item: dict[str, Any], model: str, effort: str, system: list[dict[str, Any]]) -> dict[str, Any]:
    from llm.claude import meeting_pass2 as p2

    _, user_text = _meeting_inputs(item)
    return {
        "custom_id": item["video_id"],
        "params": {
            "model": model,
            "max_tokens": p2.MAX_OUTPUT_TOKENS,
            "system": system,
            "messages": [{"role": "user", "content": user_text}],
            "output_config": {"effort": effort},
        },
    }


def _submit_stage(
    client: Any,
    items: list[dict[str, Any]],
    *,
    stage: int,
    effort: str,
    cap_usd: float,
    no_escalate: bool,
    run_video_ids: Sequence[str] | None = None,
) -> str | None:
    """Reserve each item's worst case, create one batch and write its manifest; the batch id, or ``None`` if none.

    Each item carries ``model`` (what to send it to), ``tokens``, ``prefix_tokens``, its ``attempts`` so far and the
    ``pending_files`` of its earlier requests. An item whose worst case doesn't fit under ``cap_usd`` is left out and
    comes back in ``left_out`` with a reason."""
    import anthropic

    from llm.claude import meeting_pass2 as p2

    system = p2.build_system_blocks(tier1_subquestions())
    ids = [i["video_id"] for i in items]
    # The cap is the whole run's: meetings that finished in an earlier stage still count.
    run_ids = list(dict.fromkeys([*(run_video_ids or []), *ids]))
    spent = spent_on_disk(run_ids)
    stamp = _run_stamp()
    sent: list[dict[str, Any]] = []
    for item in items:
        worst = p2.estimate_usd(
            item["model"], item["tokens"], "batch", cache_write_tokens=item["prefix_tokens"]
        )
        if spent + worst > cap_usd:
            item["left_out"] = f"worst case ${worst:.4f} would pass the ${cap_usd:.2f} cap (${spent:.4f} spent or reserved)"
            continue
        pending = PendingRequests(
            _cache_dir(item["video_id"]) / f"{p2.PROMPT_VERSION}-{stamp}-{item['model']}-batch-pending.json", worst
        )
        pending.sent()  # on disk before the batch exists, so a crash can't lose it
        item["pending_files"] = [*item.get("pending_files", []), str(pending.path)]
        spent += worst
        sent.append(item)
    if not sent:
        return None
    try:
        batch = client.messages.batches.create(
            requests=[_batch_request(i, i["model"], effort, system) for i in sent]
        )
    except anthropic.APIStatusError as err:
        if getattr(err, "status_code", None) != 200:  # refused before anything was queued: not billed
            for item in sent:
                PendingRequests.load(Path(item["pending_files"][-1])).settled()
                item["pending_files"].pop()
        raise
    manifest = {
        "batch_id": batch.id,
        "stage": stage,
        "effort": effort,
        "cap_usd": cap_usd,
        "no_escalate": no_escalate,
        "run_video_ids": run_ids,
        "prompt_version": p2.PROMPT_VERSION,
        "items": {i["video_id"]: {k: v for k, v in i.items() if k != "left_out"} for i in sent},
        "left_out": {i["video_id"]: i["left_out"] for i in items if i.get("left_out")},
    }
    (_batches_dir() / f"{batch.id}.json").write_text(json.dumps(manifest, indent=1))
    logger.success("Batch {} created: {} requests (stage {})", batch.id, len(sent), stage)
    return str(batch.id)


def run_analyze_batch(ns: argparse.Namespace) -> int:
    """Send Pass 2 for many stored transcripts as one Message Batch (50 percent off), under ``--cap-usd``.

    ``--videos`` is a JSON list of ``{"video_id", "place", "state", "date"}`` and optionally ``"transcript"`` (default:
    the newest ``transcribe-*-snapped.txt`` of that video). Every request's worst case is reserved before the batch is
    created, from the first meeting on until the cap would be passed; the rest are listed as left out. Then run
    ``collect-analyze-batch --batch-id <id>`` once the batch has ended. Exit codes: 0 a batch was created; 2 nothing
    was sent."""
    import anthropic

    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import (
        ClaudeCountTokensError,
        ClaudePromptTooLongError,
        guard_prompt_length,
    )

    videos = json.loads(Path(ns.videos).read_text())
    system = p2.build_system_blocks(tier1_subquestions())
    prefix_chars = sum(len(b["text"]) for b in system)
    counter = anthropic.Anthropic(max_retries=2)
    items: list[dict[str, Any]] = []
    for v in videos:
        transcript = Path(v["transcript"]) if v.get("transcript") else _latest_transcript(v["video_id"])
        if transcript is None or not transcript.is_file():
            logger.error("{}: no transcript to analyse; skipped", v["video_id"])
            continue
        item = {**v, "transcript": str(transcript), "model": ns.model, "attempts": []}
        turns, user_text = _meeting_inputs(item)
        if not turns:
            logger.error("{}: no turns in {}; skipped", v["video_id"], transcript)
            continue
        try:
            tokens = guard_prompt_length(
                counter, model=ns.model, system=system, user_text=user_text, max_prompt_tokens=PASS2_PRICE_TIER_TOKENS
            )
        except (ClaudePromptTooLongError, ClaudeCountTokensError, anthropic.APIError) as err:
            logger.error("{}: not sent: {}", v["video_id"], getattr(err, "message", err))
            continue
        item["tokens"] = tokens or 0
        item["prefix_tokens"] = min(item["tokens"], prefix_chars // 2)
        items.append(item)
    if not items:
        logger.error("Nothing to send")
        return 2
    client = anthropic.Anthropic(max_retries=0)  # a create that is retried could queue (and bill) twice
    batch_id = _submit_stage(
        client, items, stage=1, effort=ns.effort, cap_usd=ns.cap_usd, no_escalate=ns.no_escalate
    )
    left = [i["video_id"] for i in items if i.get("left_out")]
    print(json.dumps({"batch_id": batch_id, "sent": len(items) - len(left), "left_out_at_cap": left}, indent=1))
    return 0 if batch_id else 2


def _batch_attempt(
    item: dict[str, Any], result: Any, turns: list, slugs: set[str], out_dir: Path, stamp: str
) -> dict[str, Any]:
    """One collected batch result as an attempt dict (the shape :func:`_claude_attempt` returns), settled on disk."""
    from llm.claude import meeting_pass2 as p2
    from llm.claude.text_client import _usage_row

    model, n = item["model"], sum(1 for a in item["attempts"] if a["model"] == item["model"])
    text, usage, error, api_error, transport, empty = "", None, None, None, False, False
    cost: float | None = None
    estimated = False
    kind = getattr(getattr(result, "result", None), "type", None) if result is not None else None
    if kind == "succeeded":
        message = result.result.message
        usage = _usage_row(getattr(message, "usage", None))
        stop = getattr(message, "stop_reason", None)
        text = "".join(b.text for b in (message.content or []) if getattr(b, "type", None) == "text").strip()
        if stop == "refusal":
            error = "ClaudeRefusalError: Claude declined to answer"
        elif stop == "max_tokens":
            error = f"ClaudeTruncatedError: Claude output was cut off at max_tokens={p2.MAX_OUTPUT_TOKENS:,}"
        elif not text:
            error, empty = f"RuntimeError: Empty response from {model} (stop_reason={stop})", True
        cost = p2.cost_usd(model, usage, "batch")
    elif kind == "errored":
        err = result.result.error.error
        api_error = error = f"{getattr(err, 'type', 'error')}: {getattr(err, 'message', err)}"
        cost = 0.0  # an errored batch request is not billed
        transport = getattr(err, "type", "") != "invalid_request_error"
    elif kind in ("canceled", "expired"):
        error = f"batch request {kind}"
        cost, transport = 0.0, True  # neither is billed
    else:  # no result came back: it may have run, so count its worst case
        error, transport = "no result in the batch", True
        cost = p2.estimate_usd(model, item["tokens"], "batch", cache_write_tokens=item["prefix_tokens"])
        estimated = True
    tag = f"-retry{n}" if n else ""
    reply_path = out_dir / f"{p2.PROMPT_VERSION}-{stamp}-{model}{tag}-reply.txt"
    if text:
        reply_path.write_text(text)
    pending = PendingRequests.load(Path(item["pending_files"][-1]))
    pending.settled(cost if cost is not None else pending.worst_usd)  # its cost stays on disk until the report
    try:
        from llm.usage.calls import record_llm_call

        record_llm_call(
            provider="anthropic", model=model, usage=usage, is_ok=error is None,
            error_type=error.split(":")[0] if error else None, api_mode="batch",
            stage="transcript_analysis", video_id=item["video_id"],
        )
    except Exception as err:  # noqa: BLE001 - usage logging must never lose a paid reply
        logger.warning("Usage row not written: {}", err)
    check = p2.check_answer(text, turns, slugs) if not error else p2.Pass2Check(parsed=False, parse_error=error)
    return {
        "model": model,
        "retry_reason": p2.retry_reason(check, transport_error=transport, empty=empty),
        "cache_read_tokens": getattr(usage, "cached_input_token_count", None),
        "cache_write_tokens": getattr(usage, "cache_write_token_count", None),
        "text": text,
        "usage": None,
        "error": error,
        "api_error": api_error if not transport else None,
        "check": check,
        "cost_usd": cost,
        "cost_estimated": estimated,
        "reply_file": str(reply_path) if text else None,
    }


def _rebuild_attempt(saved: dict[str, Any], turns: list, slugs: set[str]) -> dict[str, Any]:
    """An attempt saved in a batch manifest, with its code checks run again on the saved reply."""
    from llm.claude import meeting_pass2 as p2

    reply = Path(saved.get("reply_file") or "")
    check = (
        p2.check_answer(reply.read_text(), turns, slugs)
        if reply.is_file() and not saved.get("error")
        else p2.Pass2Check(parsed=False, parse_error=saved.get("error") or "no saved reply")
    )
    return {**saved, "check": check}


def _saved_attempt(a: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in a.items() if k not in ("check", "text", "usage")}


# Per-batch progress kept on each manifest item, so an interrupted collect can be run again (#3124). Never copied into
# the next stage's manifest.
_COLLECT_KEYS = ("collected", "finished", "report_file", "stopped_at_cap")


def _save_manifest(path: Path, manifest: dict[str, Any]) -> None:
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, indent=1))
    tmp.replace(path)


def run_collect_analyze_batch(ns: argparse.Namespace) -> int:
    """Collect an ended Pass 2 batch: check each reply, write finished meetings' reports, submit the follow-ups.

    A meeting is finished when :func:`meeting_pass2.next_action` says done or stop; a retry or an escalation goes in
    the next batch (printed as ``next_batch_id``; collect that one the same way). A follow-up whose worst case would
    pass the cap is not sent: its meeting is finished with the attempts so far and ``stopped_at_cap`` set. Exit
    codes: 0 collected; 4 the batch has not ended yet; 2 no such batch.

    Progress is saved on each manifest item as it happens (``collected`` once its result is settled, ``finished`` and
    ``report_file`` before its report is written), so a collect that dies partway through can be run again: a settled
    result is not settled twice and a finished meeting is not reported twice (#3124). A follow-up ``create`` that
    fails without a refusal may still have queued the batch, so its reservations are kept, recorded on the item as
    ``unconfirmed_pending_files``, and end up in the meeting's report as ``unconfirmed_batch_usd``."""
    import anthropic

    from llm.claude import meeting_pass2 as p2

    path = _batches_dir() / f"{ns.batch_id}.json"
    if not path.is_file():
        logger.error("No manifest for batch {}", ns.batch_id)
        return 2
    manifest = json.loads(path.read_text())
    client = anthropic.Anthropic(max_retries=2)
    batch = client.messages.batches.retrieve(ns.batch_id)
    if batch.processing_status != "ended":
        logger.warning("Batch {} is {}; collect it again later", ns.batch_id, batch.processing_status)
        return 4
    if manifest.get("collected"):
        logger.warning("Batch {} was already collected", ns.batch_id)
        return 0
    results = {r.custom_id: r for r in client.messages.batches.results(ns.batch_id)}
    slugs = {slug for _, slug, _ in tier1_subquestions()}
    cap = ns.cap_usd if getattr(ns, "cap_usd", None) is not None else manifest["cap_usd"]
    no_escalate = bool(manifest.get("no_escalate"))
    stamp = _run_stamp()
    already_sent = "next_batch_id" in manifest  # an earlier collect created the follow-up batch
    follow: list[dict[str, Any]] = []
    sent_follow: list[dict[str, Any]] = []
    finished: dict[str, str] = {}

    def finish(item: dict[str, Any], history: list, turns: list, status: str, stopped_at_cap: str | None = None) -> None:
        if not item.get("finished"):  # on disk before the report, so a rerun writes it at most once
            item["finished"], item["report_file"] = status, str(_report_path(_cache_dir(item["video_id"]), stamp))
            if stopped_at_cap:
                item["stopped_at_cap"] = stopped_at_cap
            _save_manifest(path, manifest)
        _finish_batch_item(item, history, turns, stopped_at_cap=item.get("stopped_at_cap"))
        finished[item["video_id"]] = item["finished"]

    for vid, item in manifest["items"].items():
        turns, _ = _meeting_inputs(item)
        history = [_rebuild_attempt(a, turns, slugs) for a in item["attempts"]]
        if not item.get("collected"):
            history.append(_batch_attempt(item, results.get(vid), turns, slugs, _cache_dir(vid), stamp))
            item["attempts"] = [_saved_attempt(a) for a in history]
            item["collected"] = True  # settled on disk: a rerun must not settle it again
            _save_manifest(path, manifest)
        if item.get("finished"):
            finish(item, history, turns, item["finished"])
            continue
        action, model = p2.next_action(history, no_escalate=no_escalate)
        if action in ("retry", "escalate"):
            item["model"] = model
            if already_sent:
                sent_follow.append(item)
            else:
                follow.append({**item, "_history": history})
            continue
        finish(item, history, turns, "passed" if history[-1]["check"].needs_escalation() == [] else "failed_checks")
    next_id = manifest.get("next_batch_id")
    if follow:
        sendable = [{k: v for k, v in f.items() if k != "_history" and k not in _COLLECT_KEYS} for f in follow]
        try:
            next_id = _submit_stage(
                anthropic.Anthropic(max_retries=0), sendable, stage=manifest["stage"] + 1,
                effort=manifest["effort"], cap_usd=cap, no_escalate=no_escalate,
                run_video_ids=manifest.get("run_video_ids") or list(manifest["items"]),
            )
        except Exception:
            # A create that failed without a refusal keeps its reservations (it may have queued): record them on the
            # item, so they are counted until its report and then carried in it, never left behind untracked.
            for f, sent in zip(follow, sendable, strict=True):
                item = manifest["items"][f["video_id"]]
                kept = [p for p in sent.get("pending_files", []) if p not in item.get("pending_files", [])]
                if kept:
                    item["pending_files"] = [*item.get("pending_files", []), *kept]
                    item["unconfirmed_pending_files"] = [*item.get("unconfirmed_pending_files", []), *kept]
            _save_manifest(path, manifest)
            raise
        manifest["next_batch_id"] = next_id
        for f, sent in zip(follow, sendable, strict=True):
            if not sent.get("left_out"):
                sent_follow.append(sent)
        _save_manifest(path, manifest)
        for f, sent in zip(follow, sendable, strict=True):
            if sent.get("left_out"):  # no room under the cap: finish with what was paid for
                item = manifest["items"][f["video_id"]]
                turns, _ = _meeting_inputs(item)
                finish(item, f["_history"], turns, "stopped_at_cap", stopped_at_cap=sent["left_out"])
    manifest["collected"] = True
    manifest["next_batch_id"] = next_id
    _save_manifest(path, manifest)
    print(json.dumps({"batch_id": ns.batch_id, "finished": finished, "next_batch_id": next_id,
                      "followed_up": [i["video_id"] for i in sent_follow]}, indent=1))
    return 0


def _report_path(out_dir: Path, stamp: str) -> Path:
    from llm.claude import meeting_pass2 as p2

    return out_dir / f"{p2.PROMPT_VERSION}-{stamp}-report.json"


def _finish_batch_item(
    item: dict[str, Any], history: list[dict[str, Any]], turns: list, stopped_at_cap: str | None = None
) -> None:
    """Write the meeting's report at ``item["report_file"]`` (unless an earlier collect already did) and drop its
    reservations, now recorded in the report. Safe to run again."""
    report_file = Path(item["report_file"])
    if not report_file.is_file():
        report = pass2_report(item["video_id"], Path(item["transcript"]), len(turns), item["tokens"], history)
        report["batch"] = True
        if stopped_at_cap:
            report["stopped_at_cap"] = stopped_at_cap
        # a follow-up create that failed without a refusal may have queued (and billed): keep its worst case
        unconfirmed = sum(
            PendingRequests.load(Path(f)).usd for f in item.get("unconfirmed_pending_files", []) if Path(f).is_file()
        )
        if unconfirmed:
            report["unconfirmed_batch_usd"] = round(unconfirmed, 6)
        tmp = report_file.with_suffix(".json.tmp")  # whole or absent: a half-written report must not clear the costs
        tmp.write_text(json.dumps(report, indent=1, ensure_ascii=False))
        tmp.replace(report_file)
    for f in item.get("pending_files", []):  # the report now records every attempt's cost
        if Path(f).is_file():
            PendingRequests.load(Path(f)).clear()


def main(argv: list[str] | None = None) -> int:
    fail.load_env()  # GEMINI_API_KEY_n and GEMINI_KEY_TIER_n from .env, as the other package CLIs do (#3412)
    ap = argparse.ArgumentParser(
        prog="python -m llm.gemini.audio_extract", description=__doc__.split("\n\n")[0]
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser(
        "smoke", help="one interactive request for one meeting, with a cost cap"
    )
    s.add_argument("--video-id", required=True)
    s.add_argument(
        "--minutes",
        type=float,
        required=True,
        help="meeting length, for the estimate and the cap",
    )
    s.add_argument("--place", required=True)
    s.add_argument("--state", required=True)
    s.add_argument("--date", required=True)
    s.add_argument(
        "--roster", nargs="*", help="names of officials of the confirmed jurisdiction"
    )
    s.add_argument(
        "--jev-hint", nargs="*", help="topics Jev flagged (non-binding hints)"
    )
    s.add_argument("--cap-usd", type=float, required=True)
    t = sub.add_parser(
        "transcribe", help="pass A: verbatim turns for the whole meeting, in slices"
    )
    t.add_argument("--video-id", required=True)
    t.add_argument("--minutes", type=float, required=True)
    t.add_argument("--slice-minutes", type=float, default=30)
    t.add_argument("--place", required=True)
    t.add_argument("--state", required=True)
    t.add_argument("--date", required=True)
    t.add_argument("--roster", nargs="*")
    t.add_argument("--key", default="GEMINI_API_KEY_1")
    t.add_argument("--cap-usd", type=float, required=True)
    media = t.add_mutually_exclusive_group()
    media.add_argument(
        "--media-url",
        help="an OpenPublica recording (archive.org) to download and send as audio, for a video id with no YouTube copy (#3217)",
    )
    media.add_argument(
        "--archive-item",
        help="an archive.org identifier: its file list is read from archive.org/metadata/<id> and its smallest audio "
        "derivative is sent, the archive_audio route (#3119)",
    )
    t.add_argument("--fallback-url", help="the government's own recording, read only when archive.org has no copy")
    t.add_argument(
        "--no-dropout-check",
        action="store_true",
        help="skip the check for stretches the reference transcript has and Pass 1 lacks, and their retry (#3257)",
    )
    c = sub.add_parser(
        "compare",
        help="pass 0 checks: snap a stored transcript to captions, report recall and match rate",
    )
    c.add_argument("--video-id", required=True)
    c.add_argument(
        "--transcript",
        required=True,
        help="an 'abs_sec | speaker | role | name | text' file from transcribe",
    )
    rc = sub.add_parser(
        "recheck",
        help="re-run the Pass 2 checks on saved Claude replies (sends nothing)",
    )
    rc.add_argument("--video-id", nargs="+", required=True)
    b = sub.add_parser(
        "batch",
        help="transcribe, compare and analyze a list of meetings under one cost cap",
    )
    b.add_argument(
        "--meetings",
        required=True,
        help='JSON list of {"video_id","place","state","date","minutes"}',
    )
    b.add_argument(
        "--out",
        required=True,
        help="progress file; a rerun skips meetings already finished",
    )
    b.add_argument("--key", default="GEMINI_API_KEY_1")
    b.add_argument(
        "--cap-usd",
        type=float,
        required=True,
        help="a cap on billed dollars: a call on a free-tier key bills $0 and adds nothing to it (#3412)",
    )
    b.add_argument(
        "--cap-free-requests",
        type=int,
        default=fail.FREE_DAILY_REQUESTS,
        help="stop after this many requests on free-tier keys (default: the free tier's daily request limit)",
    )
    b.add_argument(
        "--allow-paid-keys",
        action="store_true",
        help="when the free keys' daily quota is used, go on with a paid key instead of stopping until the reset",
    )
    b.add_argument(
        "--transcripts-from",
        choices=("gemini", "openpublica"),
        default="gemini",
        help="gemini: transcribe each meeting's audio; openpublica (#3410): use its speaker-labelled OpenPublica "
        "transcript and go straight to Pass 2, leaving out a meeting that has none unless --allow-gemini",
    )
    b.add_argument(
        "--allow-gemini",
        action="store_true",
        help="with --transcripts-from openpublica, transcribe meetings that have no speaker segments, or whose "
        "OpenPublica text is thin (#3413), with Gemini",
    )
    b.add_argument(
        "--min-openpublica-wpm",
        type=float,
        default=None,
        help="#3413: an OpenPublica transcript below this many words a minute is thin and not read from "
        "(default: llm.openpublica.turns.MIN_WORDS_PER_MINUTE; 0 = no check)",
    )
    b.add_argument(
        "--min-openpublica-coverage",
        type=float,
        default=None,
        help="#3413: an OpenPublica transcript spanning less than this share of the meeting's listed minutes is short "
        "and not read from (default: llm.openpublica.turns.MIN_COVERAGE; 0 = no check)",
    )
    b.add_argument(
        "--gate",
        action="store_true",
        help="free gate first (#3099): skip passing-mention meetings, read the rest most substantive first",
    )
    b.add_argument(
        "--ranked",
        default=None,
        help="JSON lines from `python -m llm.claude.side_vote_score score` (#3203): read the highest side-or-vote "
        "scores first and drop the meetings it skips; with --gate, this order replaces the gate's",
    )
    g = sub.add_parser("gate", help="free: score meetings read or skip from captions and topic links (no paid call)")
    g.add_argument("--meetings", required=True, help="JSON list of video ids or of objects with video_id")
    g.add_argument("--out", required=True)
    g.add_argument("--read-minutes", type=float, default=3.0, help="substantive minutes that make a meeting read")
    g.add_argument(
        "--max-skip-hits", type=int, default=0, help="a meeting with more phrase hits than this is always read"
    )
    r = sub.add_parser(
        "restitch",
        help="rebuild a transcript from one run's saved slice replies (no cost)",
    )
    r.add_argument("--video-id", required=True)
    r.add_argument(
        "--stamp", required=True, help="the run's stamp, e.g. 20261210T193555Z"
    )
    r.add_argument("--slice-minutes", type=float, default=30)
    a = sub.add_parser(
        "analyze",
        help="pass 2: summary, votes and quoted sides from a stored transcript, on Claude",
    )
    a.add_argument("--video-id", required=True)
    a.add_argument(
        "--transcript", required=True, help="the -snapped.txt file from compare"
    )
    a.add_argument("--place", required=True)
    a.add_argument("--state", required=True)
    a.add_argument("--date", required=True)
    a.add_argument("--model", default="claude-haiku-5-5")
    a.add_argument("--effort", default="medium", choices=("low", "medium", "high"))
    a.add_argument("--no-escalate", action="store_true", help="never re-run on Sonnet")
    a.add_argument("--cap-usd", type=float, required=True)
    ab = sub.add_parser(
        "analyze-batch",
        help="pass 2 for many stored transcripts through the Message Batches API (half price)",
    )
    ab.add_argument("--videos", required=True, help='JSON list of {"video_id","place","state","date"[,"transcript"]}')
    ab.add_argument("--model", default="claude-haiku-5-5")
    ab.add_argument("--effort", default="medium", choices=("low", "medium", "high"))
    ab.add_argument("--no-escalate", action="store_true", help="never re-run on Sonnet")
    ab.add_argument("--cap-usd", type=float, required=True)
    cb = sub.add_parser(
        "collect-analyze-batch",
        help="collect an ended Pass 2 batch, write reports, submit retries and escalations as the next batch",
    )
    cb.add_argument("--batch-id", required=True)
    cb.add_argument("--cap-usd", type=float, default=None, help="default: the cap the batch was submitted with")
    sb = sub.add_parser(
        "submit",
        help="pass 1 for many meetings through the Gemini Batch API (half price), under --cap-usd",
    )
    sb.add_argument("--meetings", required=True, help='JSON list of {"video_id","place","state","date","minutes"}')
    sb.add_argument("--cap-usd", type=float, required=True)
    sb.add_argument("--key", default="GEMINI_API_KEY_1", help="the job belongs to this key; collect uses the same one")
    sb.add_argument("--slice-minutes", type=float, default=30)
    sb.add_argument("--dry-run", action="store_true", help="write the request file and print the worst case; create no job")
    cl = sub.add_parser("collect", help="collect an ended Pass 1 batch job: save each slice, settle its reservation")
    cl.add_argument("--job", required=True, help="the job id printed by submit")
    rl = sub.add_parser(
        "release",
        help="settle a Pass 1 batch job's kept reservations and output overruns, after checking the Google console",
    )
    rl.add_argument("--job", required=True, help="the job id printed by submit")
    rl.add_argument("--key", default=None, help="one slice, <video_id>:<start>; default every slice the job holds")
    rl.add_argument("--dry-run", action="store_true", help="list what would be released; change nothing")
    ns = ap.parse_args(argv)
    if ns.cmd in ("submit", "collect", "release"):
        from llm.gemini import audio_batch

        run = {"submit": audio_batch.run_submit, "collect": audio_batch.run_collect, "release": audio_batch.run_release}
        return run[ns.cmd](ns)
    if ns.cmd == "analyze-batch":
        return run_analyze_batch(ns)
    if ns.cmd == "collect-analyze-batch":
        return run_collect_analyze_batch(ns)
    if ns.cmd == "analyze":
        return run_analyze(ns)
    if ns.cmd == "restitch":
        return run_restitch(ns)
    if ns.cmd == "gate":
        return run_gate(ns)
    if ns.cmd == "batch":
        return run_batch(ns)
    if ns.cmd == "recheck":
        return run_recheck(ns)
    if ns.cmd == "compare":
        return run_compare(ns)
    if ns.cmd == "smoke":
        return run_smoke(ns)
    if ns.cmd == "transcribe":
        if getattr(ns, "archive_item", None):
            from llm.gemini.openpublica_audio import archive_item_url

            try:
                ns.media_url = archive_item_url(ns.archive_item)
            except ValueError as err:
                ap.error(str(err))
        return run_transcribe(ns)
    return 2


if __name__ == "__main__":
    sys.exit(main())
