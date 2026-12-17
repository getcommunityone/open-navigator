"""Code checks on the answer (#4321): a reference is kept only when the transcript's own words carry it."""

# ruff: noqa: SIM905  (word lists read better as text)
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

from llm.mentions.referenced.lines import Line, generic, key
from llm.mentions.referenced.prompt import KINDS

ORG_TYPES = frozenset("company nonprofit government school worship community union".split())
ROLES = frozenset("applicant contractor partner funder recipient regulator opponent supporter subject mention".split())
TRUSTED = frozenset(("high", "medium"))
_LEADER_WORD = re.compile(
    r"(?i)\b(?:president|governor|senator|sen|congress\w*|representative|rep|assembly\w*|delegate|legislator|secretary|attorney general|"
    r"mayor|commissioner|supervisor|chair\w*|treasurer|justice|judge|ambassador|administrator|speaker|council\w*|director|controller|comptroller|"
    r"superintendent|sheriff|gov|vice|leader|executive|premier|chancellor)\b"
)
_LEADS = re.compile(
    r"(?i)\b(?:ceo|cfo|coo|chief|president|owner|founder|co-?owner|co-?founder|developer|director|partner|principal|manager|chair\w*|"
    r"executive|head|proprietor|superintendent|chancellor|publisher|operator)\b"
)


_CLERGY = re.compile(  # a faith is never tied to a person (AGENTS.md)
    r"(?i)\b(?:pastor|reverend|rev|rabbi|imam|priest|bishop|deacon|chaplain|minister|monk|nun|father|sister|elder|cantor|clergy)\b"
)


@dataclass(frozen=True)
class Reference:
    kind: str
    norm: str
    heard: str
    name: str
    type_code: str | None
    title: str | None
    organization: str | None
    role: str
    quote: str
    start: int
    sure: str


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", "").replace("’", ""))


def heard_in(heard: str, text: str) -> bool:
    """The heard words stand in the line, in order."""
    a, b = _words(heard), _words(text)
    return bool(a) and any(b[i : i + len(a)] == a for i in range(len(b) - len(a) + 1))


def follows(heard: str, name: str) -> bool:
    """Is the corrected name a fair reading of the heard words? Same letters, a shared word, or its initials."""
    a, b = _words(heard), _words(name)
    if not a or not b:
        return False
    if SequenceMatcher(None, "".join(a), "".join(b)).ratio() >= 0.6 or {w for w in a if len(w) > 2} & set(b):
        return True
    initials = ["".join(w[0] for w in b if w not in drop) for drop in ((), ("of", "the", "and", "for"), ("of", "the", "for"))]
    squeezed = "".join(a), "".join(w for w in a if w not in ("and", "n"))
    return any(s in i or i in s for s in squeezed for i in initials if len(i) > 1 and len(s) > 1)


def check(
    answer: Iterable[dict[str, Any]], lines: Iterable[Line], own_people: Iterable[str], own_place: str
) -> tuple[list[Reference], Counter]:
    """The references to keep, and a count of refusals by reason."""
    lines = list(lines)
    by_number = {line.number: line for line in lines}
    own_last = {w[-1] for w in map(_words, own_people) if w}
    place = key(own_place)
    refused: Counter = Counter()
    out: dict[tuple[str, str], Reference] = {}
    for row in answer:
        kind = KINDS.get(row.get("k"))
        name, heard = str(row.get("name") or "").strip(), str(row.get("heard") or row.get("name") or "").strip()
        digits = re.sub(r"\D", "", str(row.get("n") or ""))
        line = by_number.get(int(digits)) if digits else None
        title, org = str(row.get("title") or "").strip() or None, str(row.get("org") or "").strip() or None
        sure = row.get("sure") or "high"
        if line and not heard_in(heard, line.text):  # the right words, the wrong line number
            line = next((x for x in lines if heard_in(heard, x.text)), line)
        if kind == "organization" and line and heard_in(heard, line.text) and not follows(heard, name):
            name = heard  # keep what was said rather than a name the words don't support
        role = row.get("role") if row.get("role") in ROLES else "mention"
        if not kind or not name or not line:
            reason = "not readable"
        elif sure not in TRUSTED:
            reason = "not sure"
        elif not heard_in(heard, line.text):
            reason = "not in the line"
        elif not follows(heard, name):
            reason = "name does not follow from the words"
        elif generic(name):
            reason = "everyday words"
        elif kind == "organization" and row.get("type") not in ORG_TYPES:
            reason = "no type"
        elif kind == "organization" and place and re.fullmatch(
            rf"(?:(?:city|town|village|county|township|borough) of )?{re.escape(place)}(?: (?:city|town|county|village|township|borough))?"
            r"(?: (?:city |town |county )?(?:council|commission|board|planning \w+|\w+ department|\w+ committee|board of \w+))?",
            key(name),
        ):
            reason = "this place itself"
        elif kind != "organization" and len(_words(name)) < 2:
            reason = "surname only"
        elif kind != "organization" and _words(name)[-1] in own_last and (kind == "political_leader"):
            reason = "this place's own official"
        elif kind != "organization" and _CLERGY.search(f"{title} {heard}"):
            reason = "clergy"
        elif kind == "political_leader" and not (title and _LEADER_WORD.search(title)):
            reason = "no office"
        elif kind == "business_leader" and not (title and org and _LEADS.search(title)):
            reason = "leads nothing we can name"
        else:
            reason = None
        if reason:
            refused[reason] += 1
            continue
        ref = Reference(
            kind, key(name), heard, name, row.get("type") if kind == "organization" else None, title, org, role, line.text,
            line.start, sure,
        )  # fmt: skip
        out.setdefault((kind, ref.norm), ref)
    return list(out.values()), refused
