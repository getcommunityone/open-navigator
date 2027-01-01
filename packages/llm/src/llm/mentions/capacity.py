"""What a public speaker says they are, from their own words, by code (#3390).

A public speaker who opens with "I'm a homeowner and a business owner" or "I'm here on behalf of the Sierra Club" has
told us the capacity they speak in. This module finds those self-statements in the speaker's own public turns of the
stored Pass 1 transcript, with plain patterns and no model or paid call, and writes ``capacity.json`` next to
``mentions.json`` (``llm.mentions.extract``).

Capacities (``CAPACITIES``):

- ``resident`` ("I live in", "I'm a homeowner") or ``neighbor`` (they live next to, across from or near the site);
- ``business_owner`` ("I own a restaurant", "I'm a small business owner");
- ``advocacy_group`` (they say they speak for a named group: "on behalf of", "I represent", "I'm the president of");
  the group's name goes in ``speaker_org_name``. The loader upgrades it to ``nonprofit`` when the name matches an
  IRS-registered nonprofit in ``mdm_organization``; that needs the warehouse, so it is not done here;
- ``applicant`` or ``developer`` (the petitioner, or their lawyer, engineer or architect);
- ``parent`` ("as a parent", "my kids go to"); nothing about the child or the school is kept;
- ``veteran`` ("I'm a veteran", "I served in the Army"; owner, 2026-12-12);
- ``other``: the speaker named a sensitive capacity (clergy, patient, disability, immigration status). No detail is
  kept, and it is dropped when the speaker also named any other capacity.

Never inferred: only first-person statements in turns whose Pass 1 role is ``public`` count, never tone, topic or what
other people say. No verbatim text is written: each row keeps the evidence ``turn_id`` and the rule that matched, so
nothing sensitive said beside the capacity ("disabled veteran") travels with it.

Usage::

    python -m llm.mentions.capacity --video-id j4_vXWmIF2o
    python -m llm.mentions.capacity --dir data/cache/gemini_audio
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

DEFAULT_DIR = Path("data/cache/gemini_audio")
VERSION = "capacity-v2"
PUBLIC_ROLE = "public"

CAPACITIES = (
    "resident",
    "neighbor",
    "business_owner",
    "nonprofit",
    "advocacy_group",
    "applicant",
    "developer",
    "parent",
    "veteran",
    "other",
)

_I = r"(?:i\s*'?\s*a?m|i\s+am)"  # "I'm", "Im", "I am"
_ARTICLE = r"(?:a|an|the)"
_MILITARY = r"(?:army|navy|marines?|marine\s+corps|air\s+force|coast\s+guard|national\s+guard|military|armed\s+forces)"

# (rule id, capacity, pattern). Order matters only for readability: every rule is tried on every public turn.
_RULES: tuple[tuple[str, str, re.Pattern[str]], ...] = tuple(
    (rule, cap, re.compile(rx, re.IGNORECASE))
    for rule, cap, rx in (
        # neighbor before resident: living next to the site is the stronger statement
        (
            "self:lives_next_to",
            "neighbor",
            (
                r"\bi\s+(?:live|reside|own\s+(?:a\s+)?(?:home|house|property))\s+"
                r"(?:right\s+|directly\s+)?(?:next\s+(?:door\s+)?to|across\s+(?:the\s+street\s+)?from|adjacent\s+to|behind|"
                r"near|beside|around\s+the\s+corner\s+from)\b"
            ),
        ),
        (
            "self:neighbor",
            "neighbor",
            rf"\b{_I}\s+(?:a\s+)?(?:next[-\s]door\s+)?neighbou?r\b",
        ),
        (
            "self:homeowner",
            "resident",
            rf"\b{_I}\s+(?:a\s+|also\s+a\s+)?(?:home\s*owner|property\s+owner|resident)\b",
        ),
        (
            "self:lives_in",
            "resident",
            r"\bi\s+(?:live|reside|have\s+lived|'ve\s+lived|ve\s+lived)\s+(?:on|in|at|off)\b",
        ),
        (
            "self:business_owner",
            "business_owner",
            rf"\b{_I}\s+(?:a\s+|also\s+a\s+|the\s+)?(?:small[-\s])?business\s+owner\b",
        ),
        (
            "and:business_owner",
            "business_owner",
            r"\band\s+(?:a\s+)?(?:small[-\s])?business\s+owner\b",
        ),
        (
            "self:owns_business",
            "business_owner",
            (
                r"\bi\s+(?:own|run|operate)\s+(?:a|the|my|two|three|several)\s+(?:small\s+|local\s+|family\s+)?"
                r"(?:business(?:es)?|company|companies|shop|store|restaurant|bar|cafe|farm|salon|firm|practice|clinic|"
                r"hotel|motel|gas\s+station|dealership|marina)\b"
            ),
        ),
        (
            "self:owner_of",
            "business_owner",
            rf"\b{_I}\s+(?:the\s+)?(?:co-?)?owner\s+of\s+(?!the\s+(?:property|land|home|house)\b)",
        ),
        (
            "self:my_business",
            "business_owner",
            r"\bmy\s+(?:small\s+|family\s+)?business\b",
        ),
        (
            "self:applicant",
            "applicant",
            rf"\b{_I}\s+(?:the\s+|one\s+of\s+the\s+)?(?:applicant|petitioner)s?\b",
        ),
        (
            "rep:applicant",
            "applicant",
            (
                r"\b(?:on\s+behalf\s+of|representing|i\s+represent|here\s+for|(?:attorney|counsel|engineer|architect|"
                r"agent|consultant)\s+for)\s+(?:the\s+)?(?:applicant|petitioner|property\s+owner|owner)s?\b"
            ),
        ),
        (
            "rep:applicant_appositive",
            "applicant",
            r"\b(?:attorney|counsel|lawyer|engineer|architect|agent|consultant|representing|on\s+behalf\s+of)\b.{1,80},\s*the\s+(?:applicant|petitioner)\b",
        ),
        (
            "self:developer",
            "developer",
            (
                rf"\b{_I}\s+(?:the\s+|a\s+)?(?:developer|builder)\b|\b(?:on\s+behalf\s+of|representing|i\s+represent)\s+"
                r"(?:the\s+)?developer\b|\b(?:engineer|architect|attorney)\s+for\s+the\s+(?:developer|project)\b"
            ),
        ),
        (
            "self:parent",
            "parent",
            rf"\b(?:as\s+(?:a\s+)?(?:parent|mother|father|mom|dad)|{_I}\s+(?:a\s+)?(?:parent|mother|father|mom|dad)\s+of)\b",
        ),
        (
            "self:my_kids",
            "parent",
            r"\bmy\s+(?:kids|children|son|daughter|child)\s+(?:go|goes|attend|attends|are\s+in|is\s+in)\b",
        ),
        (
            "self:veteran",
            "veteran",
            rf"\b(?:{_I}\s+(?:a\s+|an\s+)?(?:\w+\s+){{0,2}}veteran\b|as\s+a\s+(?:\w+\s+)?veteran\b)",
        ),
        (
            "self:served",
            "veteran",
            rf"\bi\s+(?:served|was)\s+in\s+the\s+{_MILITARY}\b|\bi\s+served\s+(?:\w+\s+){{0,3}}in\s+(?:the\s+)?{_MILITARY}\b",
        ),
    )
)

# A named group the speaker says they speak for. The name is the capitalised run after the phrase.
_NAME = r"(?P<name>(?:[A-Z][\w'&.-]*|of|for|the|and|&)(?:\s+(?:[A-Z0-9][\w'&.-]*|of|for|the|and|&))*)"
_OWNER_OF_NAMED_RE = re.compile(
    r"\b(?:(?i:(?:i\s*'?\s*a?m|i\s+am)\s+(?:the\s+|a\s+)?(?:co-?)?owner\s+of|i\s+(?:own|run|operate))\s+"
    r"(?:(?i:the|our)\s+)?)" + _NAME
)
_GROUP_RE = re.compile(
    r"\b(?:(?i:on\s+behalf\s+of|speaking\s+for|i\s+represent|representing|"
    r"i\s*'?\s*a?m\s+(?:here\s+)?with|i\s+am\s+(?:here\s+)?with|i\s+work\s+(?:for|with)|"
    r"i\s*'?\s*a?m\s+(?:the\s+|a\s+)?(?:co-?owner|owner|ceo|cfo|coo|chief\s+executive|partner|managing\s+partner|"
    r"general\s+manager|manager|president|vice\s+president|director|executive\s+director|chair|chairman|"
    r"chairwoman|chairperson|founder|co-founder|organizer|coordinator|member|board\s+member|treasurer|secretary|"
    r"attorney|counsel|lawyer|engineer|architect|consultant|spokesperson|spokesman|spokeswoman|representative|"
    r"agent|broker|developer)\s+(?:of|for|with|at)))"
    r"\s+(?:(?i:the|our)\s+)?" + _NAME
)
# What "on behalf of" may be followed by that is not a group.
_NOT_GROUP = frozenset(
    [
        "i",
        "my",
        "myself",
        "me",
        "us",
        "we",
        "our",
        "everyone",
        "everybody",
        "all",
        "this",
        "that",
        "them",
        "him",
        "her",
    ]
)
_NOT_GROUP_WORDS = frozenset(
    [
        "applicant",
        "petitioner",
        "owner",
        "owners",
        "developer",
        "city",
        "county",
        "council",
    ]
)
_GENERIC_OWNED_WORDS = frozenset(
    [
        "property",
        "land",
        "home",
        "homes",
        "house",
        "houses",
        "business",
        "businesses",
        "company",
        "companies",
        "shop",
        "store",
        "restaurant",
        "bar",
        "cafe",
        "farm",
        "salon",
        "firm",
        "practice",
        "clinic",
        "hotel",
        "motel",
        "lot",
        "parcel",
        "building",
        "unit",
        "condo",
        "apartment",
        "car",
        "truck",
        "vehicle",
        "two",
        "three",
        "several",
        "both",
        "multiple",
        "many",
        "some",
        "one",
        "it",
        "here",
        "there",
    ]
)
_TRIM_TAIL = frozenset(["of", "for", "the", "and", "&", "i", "we", "they", "he", "she", "it", "my", "our"])

# Sensitive self-statements: recorded only as ``other``, with no detail (AGENTS.md "Privacy and data ethics").
_SENSITIVE_RE = re.compile(
    rf"\b{_I}\s+(?:a\s+|an\s+|the\s+)?(?:\w+\s+)?(?:pastor|minister|reverend|priest|rabbi|imam|deacon|patient|"
    r"cancer\s+survivor|disabled|handicapped|immigrant|refugee|undocumented)\b|\bas\s+a\s+(?:pastor|minister|priest|"
    r"rabbi|imam|patient|person\s+with\s+(?:a\s+)?disability)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Capacity:
    """One capacity a turn states; ``org_name`` only for a named group."""

    capacity: str
    rule: str
    org_name: str | None = None


def _is_unsafe(text: str) -> bool:
    """Exclude unsafe/explicit third-party text (#4997). Fails closed if safety module is unavailable."""
    try:
        from api.content_safety import is_unsafe_speech

        return bool(is_unsafe_speech(text))
    except ImportError:
        return True


def _clean_group(name: str) -> str | None:
    if "[" in name or "]" in name:
        return None
    words = name.split()
    while words and words[-1].lower() in _TRIM_TAIL:
        words.pop()
    words = [w.rstrip(".,;:") for w in words]
    words = [w for w in words if w]
    if not words or words[0].lower() in _NOT_GROUP:
        return None
    if not words[0][:1].isupper():
        return None
    if len(words) == 1 and (
        len(words[0]) < 3
        or words[0].lower() in _NOT_GROUP_WORDS
        or words[0].lower() in _GENERIC_OWNED_WORDS
    ):
        return None
    if words[0].lower() in _NOT_GROUP_WORDS:
        return None
    cleaned = " ".join(words)
    if _is_unsafe(cleaned):
        return None
    return cleaned


def capacities_in_text(text: str) -> list[Capacity]:
    """Every capacity one public turn states about its speaker. ``other`` only when nothing else is stated."""
    found: list[Capacity] = []
    seen: set[tuple[str, str | None]] = set()

    def add(c: Capacity) -> None:
        key = (c.capacity, c.org_name)
        if key not in seen:
            seen.add(key)
            found.append(c)

    for rule, cap, rx in _RULES:
        if rx.search(text):
            add(Capacity(cap, rule))
    claimed = {c.capacity for c in found}
    owned_names: set[str] = set()
    for m in _OWNER_OF_NAMED_RE.finditer(text):
        name = _clean_group(m.group("name"))
        if not name:
            continue
        owned_names.add(name.lower())
        add(Capacity("business_owner", "self:owner_of_named", name))
    for m in _GROUP_RE.finditer(text):
        name = _clean_group(m.group("name"))
        if not name:
            continue
        if name.lower() in owned_names:
            continue
        if claimed & {"applicant", "developer"} and name.lower() in _NOT_GROUP_WORDS:
            continue
        if "developer" in claimed and "applicant" not in claimed:
            add(Capacity("developer", "rep:developer_org", name))
        elif "applicant" in claimed:
            add(Capacity("applicant", "rep:applicant_org", name))
        else:
            add(Capacity("advocacy_group", "rep:group", name))
    if not found and _SENSITIVE_RE.search(text):
        add(Capacity("other", "self:sensitive"))
    return found


def speaker_capacities(turns: Iterable[Any]) -> list[dict[str, Any]]:
    """Capacity rows for the public speakers in numbered turns (``turn_id``, ``t0_sec``, ``speaker``, ``role``, ``text``).

    One row per speaker label and capacity (and group name), at the first turn that states it. ``other`` is dropped
    for a speaker who also stated any other capacity."""
    rows: dict[tuple[str, str, str | None], dict[str, Any]] = {}
    for t in turns:
        if (t.role or "").strip().lower() != PUBLIC_ROLE:
            continue
        for c in capacities_in_text(t.text):
            key = (t.speaker, c.capacity, c.org_name)
            if key in rows:
                continue
            rows[key] = {
                "speaker_label": t.speaker,
                "speaker_capacity": c.capacity,
                "speaker_org_name": c.org_name,
                "evidence_turn_id": t.turn_id,
                "start_seconds": t.t0_sec,
                "rule": c.rule,
            }
    named = {k[0] for k in rows if k[1] != "other"}
    return [r for k, r in rows.items() if not (k[1] == "other" and k[0] in named)]


def capacity_transcript(video_id: str, transcript: Path) -> dict[str, Any]:
    """The capacity.json document for one stored transcript."""
    from llm.claude.meeting_pass2 import number_turns
    from llm.gemini.audio_extract import parse_turns

    turns = number_turns(parse_turns(transcript.read_text(encoding="utf-8")))
    return {
        "video_id": video_id,
        "transcript_id": transcript.stem,
        "version": VERSION,
        "extracted_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "turn_count": len(turns),
        "capacities": speaker_capacities(turns),
    }


def run(folders: Sequence[Path]) -> int:
    from llm.mentions.extract import latest_transcript

    done = 0
    for folder in folders:
        transcript = latest_transcript(folder)
        if transcript is None:
            logger.warning("{}: no stored transcript, skipped", folder.name)
            continue
        doc = capacity_transcript(folder.name, transcript)
        (folder / "capacity.json").write_text(
            json.dumps(doc, indent=1), encoding="utf-8"
        )
        logger.info(
            "{}: {:,} speaker capacities in {:,} turns",
            folder.name,
            len(doc["capacities"]),
            doc["turn_count"],
        )
        done += 1
    return done


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Record what each public speaker says they are, from their own words (#3390)"
    )
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--video-id", help="one meeting folder under --root")
    g.add_argument("--dir", type=Path, help="every meeting folder under this directory")
    ap.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_DIR,
        help="where meeting folders live (default %(default)s)",
    )
    a = ap.parse_args(argv)
    folders = (
        [a.root / a.video_id]
        if a.video_id
        else sorted(p for p in a.dir.iterdir() if p.is_dir())
    )
    n = run(folders)
    logger.success("Wrote capacity.json for {:,} meetings", n)
    return 0 if n else 1


if __name__ == "__main__":
    raise SystemExit(main())
