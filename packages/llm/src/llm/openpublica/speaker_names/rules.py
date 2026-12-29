"""The free step (#2968): a name, how sure it is, and a role for each voice, from the text and the place's own lists."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from llm.openpublica.speaker_names import clues, people
from llm.openpublica.speaker_names.choose import MIN_WORDS, TRUSTED_TIERS

RULE_VERSION = "speaker_rules_v1"
MIN_TURNS = 40  # a shorter meeting isn't worth a model call
MAX_KNOWN_NAMES = 45
MAX_SUMMARY_NAMES = 30
SELF_KINDS = ("my_name", "i_am", "greet", "this_is")
_STAFF_TITLE = re.compile(
    r"attorney|manager|administrator|clerk|director|chief|sheriff|superintendent|engineer|planner|treasurer|captain"
    r"|lieutenant|sergeant|officer"
)
_PRIVATE_ROLE = re.compile(
    r"\b(resident|owner|president|pastor|consultant|architect|principal)\b",
    re.IGNORECASE,
)
_SCHOOL = re.compile(r"school|student|\bisd\b|education", re.IGNORECASE)
_PLACE_WORDS = re.compile(r"\b(city|town|village|township|borough|of|county|the)\b|[^a-z ]")


@dataclass
class Meeting:
    """One labelled meeting. ``turns``: ``[start, voice, words, text]``, or head and tail for a long turn."""

    meeting_id: str
    place_id: str
    place: str
    place_type: str
    state_code: str
    title: str
    body: str
    turns: list[list[Any]]

    @property
    def is_school(self) -> bool:
        """A school body's meeting: nobody in it is named."""
        return bool(_SCHOOL.search(f"{self.place} {self.place_type} {self.title} {self.body}"))


@dataclass
class Lists:
    """Names we already hold: officials by place, people in each meeting's summary, and Open Publica's own names."""

    roster: dict[tuple[str, bool, str], list[tuple[list[str], str]]] = field(default_factory=dict)
    summary: dict[str, list[list[str]]] = field(default_factory=dict)
    openpublica: dict[str, list[list[str]]] = field(default_factory=dict)
    firsts: dict[str, int] = field(default_factory=dict)
    surnames: dict[str, int] = field(default_factory=dict)

    def for_place(self, m: Meeting) -> list[tuple[list[str], str]]:
        return self.roster.get(place_key(m.place, m.place_type, m.state_code), [])

    def pairs(self, m: Meeting) -> list[tuple[str, str]]:
        """Every (first, last) a list gives for this meeting or place."""
        named = self.summary.get(m.meeting_id, []) + self.openpublica.get(m.meeting_id, [])
        return [(p[0], p[-1]) for p in named + [p for p, _ in self.for_place(m)] if len(p) > 1]


@dataclass
class Voices:
    """What the rules know about one meeting."""

    meeting: Meeting
    words: dict[int, int]
    rules: dict[int, dict[str, Any]]
    minors: set[int]
    ask: list[int]
    known: list[str]
    summary_names: list[str]


def place_key(place: str | None, place_type: str | None, state_code: str | None) -> tuple[str, bool, str]:
    return (
        _PLACE_WORDS.sub("", (place or "").lower()).strip(),
        "county" in (place_type or place or "").lower(),
        state_code or "",
    )


def person_words(name: str | None) -> list[str]:
    """ "Dr. Anna B. Torvald, Jr. (Chair)" -> ["Anna", "B", "Torvald"]."""
    plain = re.sub(
        r"\b(Jr|Sr|II|III|IV|Dr|Mr|Mrs|Ms)\b\.?",
        "",
        re.sub(r"\(.*?\)|,.*", "", name or ""),
    )
    return [re.sub(r"[^\w'\-]|[\d_]", "", w) for w in plain.split() if re.sub(r"[\W\d_]", "", w)]


def build_lists(
    officials: Iterable[tuple[str, str, str, str]],
    summary_people: Iterable[tuple[str, str]],
    openpublica_people: Iterable[tuple[str, str]],
) -> Lists:
    """``officials``: (name, title, jurisdiction, state code); the other two: (meeting id, name)."""
    out = Lists()
    last: Counter[str] = Counter()
    first: Counter[str] = Counter()
    for name, title, place, state in officials:
        p = person_words(name)
        if len(p) >= 2:
            out.roster.setdefault(place_key(place, None, state), []).append((p, (title or "").lower()))
            last[p[-1].lower()] += 1
            first[p[0].lower()] += 1
    for meeting_id, name in summary_people:
        p = person_words(name)
        if 2 <= len(p) <= 4 and clues.ok(p):
            out.summary.setdefault(meeting_id, []).append(p)
            last[p[-1].lower()] += 1
            first[p[0].lower()] += 1
    for meeting_id, name in openpublica_people:
        p = person_words(name)
        if len(p) > 1:
            out.openpublica.setdefault(meeting_id, []).append(p)
    not_names = {w.lower() for w in clues.BAD}
    out.firsts = {k: v for k, v in first.items() if v >= 4}
    out.surnames = {k: v for k, v in last.items() if v >= 3 and k not in not_names}
    people.COMMON.update(k for k, v in last.items() if v >= 25)
    return out


def tier(found: dict[str, Any]) -> str:
    """How sure a rule's name is: A and B are kept, C and D are left for the model."""
    why = found["why"]
    said = any(c[3] == "my_name" and c[4] >= 3 and len(c[1]) > 1 for c in why) or any(
        c[3] in ("i_am", "greet") and c[4] >= 1.8 and len(c[1]) > 1 for c in why
    )
    if said and found["share"] >= 0.5:
        return "A said it"
    if found["share"] >= 0.6 and found["score"] >= 1.6 and len({c[5] for c in why}) >= 2:
        return "A two clues"
    if found["share"] >= 0.6 and found["score"] >= 1.0:
        return "B one clue, known name" if found["src"] else "C one clue"
    return "D weak"


def role(found: dict[str, Any] | None, does: dict[str, Any], town: people.Town) -> str:
    """official, staff, public, minor or unknown, from what the voice does and how others address it."""
    if does["kid"]:
        return "minor"
    why = (found or {}).get("why", [])
    said = " ".join(c[7] for c in why if c[3] in SELF_KINDS and c[7])
    titles = Counter(c[2] for c in why if c[2])
    title = titles.most_common(1)[0][0] if titles else None
    is_member_title = bool(title and people.MEMT.search(title))
    c = town.find(found["l"].lower()) if found and found["l"] else None
    listed = bool(
        found
        and c
        and c["member"]
        and len(c["mtg"]) >= 2
        and (
            not found["f"]
            or (c["best"] and people.fsame(found["f"], c["best"]))
            or (not c["best"] and c["name"] == found["l"].lower())
        )
    )
    if found and "chair" in found["kinds"]:
        return "official"
    if does["res"] and not is_member_title:
        return "public"
    if is_member_title:
        return "official"
    if (title and _STAFF_TITLE.search(title)) or (clues.ROLE.search(said) and not _PRIVATE_ROLE.search(said)):
        return "staff"
    if listed:
        return "official"
    if any(c[3] == "my_name" for c in why):
        return "public"
    if does["chair"] >= 6 or does["mem"] >= 3 > does["clerk"]:
        return "official"
    if does["clerk"] >= 3 or does["pres"] >= 2 or title == "judge":
        return "staff"
    return "unknown"


def _read(m: Meeting) -> dict[str, Any]:
    words: Counter[int] = Counter()
    for t in m.turns:
        words[t[1]] += t[2]
    titled = clues.titled(m.turns)
    says = Counter((s, p[-1].lower()) for s, _, p in titled)
    return {"clues": clues.clues(m.turns), "words": dict(words), "titled": titled, "says": says,
            "does": clues.func(m.turns)}  # fmt: skip


def build_town(meetings: list[Meeting], read: dict[str, dict[str, Any]], lists: Lists) -> people.Town:
    """Who sits and works in this place, from every labelled meeting we hold for it and its officials list."""
    town = people.Town()
    for m in meetings:
        r = read[m.meeting_id]
        for _, title, p in r["titled"]:
            town.add(p, title, m.meeting_id, 1, "said")
        for c in r["clues"]:
            if c[3] in SELF_KINDS and len(c[1]) > 1:
                town.add(c[1], c[2], m.meeting_id, 2, "intro")
        for p in lists.summary.get(m.meeting_id, []):
            town.add(p, None, m.meeting_id, 2, "summary")
        for p in lists.openpublica.get(m.meeting_id, []):
            town.add(p, None, m.meeting_id, 2, "op")
    for p, title in lists.for_place(meetings[0]):
        town.add(
            p,
            "council member" if people.MEMT.search(title) else None,
            "roster",
            3,
            "roster",
        )
    town.build()
    return town


def _known_names(town: people.Town) -> list[str]:
    names = {
        f"{((c['best'] or '').title() + ' ' + c['name'].title()).strip()} ({c['title'].most_common(1)[0][0]})"
        for c in town.cl
        if c["member"] and c["title"] and (len(c["mtg"]) >= 2 or "roster" in c["src"])
    }
    return sorted(names)[:MAX_KNOWN_NAMES]


def read_place(meetings: list[Meeting], lists: Lists) -> list[Voices]:
    """Every labelled meeting of one place, with the rules' names and the voices left to ask about."""
    if not meetings:
        return []
    read = {m.meeting_id: _read(m) for m in meetings}
    town = build_town(meetings, read, lists)
    known = _known_names(town)
    out = []
    for m in meetings:
        r = read[m.meeting_id]
        summary = lists.summary.get(m.meeting_id, [])
        found = people.resolve(
            r["clues"],
            r["words"],
            town,
            summary,
            lists.firsts,
            lists.surnames,
            r["says"],
            func=r["does"],
            ti=r["titled"],
        )
        rules = {}
        for s, q in found.items():
            if not q["l"]:
                continue
            t = tier(q)
            trusted = t[0] in TRUSTED_TIERS
            rules[s] = {"f": q["f"], "l": q["l"], "tier": t, "role": role(q if trusted else None, r["does"][s], town),
                        "why": [(c[3], c[5], c[6]) for c in q["why"][:4]]}  # fmt: skip
        youth = clues.youth_meeting(m.title, m.body)
        minors = {s for s, d in r["does"].items() if d["kid"] or youth}
        ask = [
            s
            for s, n in sorted(r["words"].items())
            if n >= MIN_WORDS
            and s not in minors
            and not (s in rules and rules[s]["tier"][0] in TRUSTED_TIERS and rules[s]["f"])
        ]
        if len(m.turns) < MIN_TURNS or m.is_school:
            ask = []
        out.append(
            Voices(
                m,
                r["words"],
                rules,
                minors,
                ask,
                known,
                [" ".join(p) for p in summary][:MAX_SUMMARY_NAMES],
            )
        )
    return out


def by_place(meetings: Iterable[Meeting]) -> dict[str, list[Meeting]]:
    out: dict[str, list[Meeting]] = defaultdict(list)
    for m in meetings:
        out[m.place_id].append(m)
    return dict(out)
