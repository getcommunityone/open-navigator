"""From lettered voices to names (#5903): the free rules of #2968, then the owner's display rule (2026-12-31).

* An official or staff member is shown in full with their title, only when the name matches the meeting's own agenda.
* Everyone else is "First L.". A surname alone, a school body, a student or a voice nothing points to gets no name.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from llm.openpublica.speaker_names import people
from llm.openpublica.speaker_names.choose import Name, choose
from llm.openpublica.speaker_names.rules import (
    RULE_VERSION,
    Lists,
    Meeting,
    person_words,
    place_key,
    read_place,
)
from llm.openpublica.speaker_names.run import compact_turns
from llm.openpublica.turns import short_name
from llm.platform_speakers.agenda_officials import Official

NAMING_VERSION = f"platform_v1+{RULE_VERSION}"


@dataclass(frozen=True)
class VoiceName:
    """One named voice. ``official`` is the agenda's entry it matched, or None for everyone else."""

    speaker_label: str
    first: str | None
    last: str | None
    role: str
    basis: str
    word_count: int
    official: Official | None

    @property
    def display(self) -> str | None:
        """What may be shown: the agenda's full name for an official, "First L." for anyone else, or nothing."""
        if self.official:
            return self.official.full_name
        return short_name(f"{self.first} {self.last}") if self.first and self.last else None


def letters(cues: Sequence[dict[str, Any]]) -> dict[str, int]:
    """The transcript's voice labels ("A", "B", … "AA") as numbers, in their own order."""
    seen = {str(c["speaker"]) for c in cues if c.get("speaker") not in (None, "")}
    return {label: i for i, label in enumerate(sorted(seen, key=lambda s: (len(s), s)))}


def turns_of(cues: Sequence[dict[str, Any]]) -> list[list[Any]]:
    """The cues as the rules read them: ``[start, voice number, words, text]``."""
    number = letters(cues)
    return compact_turns([
        {
            "speaker": number.get(str(c.get("speaker"))),
            "start": c.get("start") or 0,
            "end": (c.get("start") or 0) + (c.get("duration") or 0),
            "text": c.get("text") or "",
        }
        for c in cues
    ])


def match_official(name: Name, officials: Sequence[Official]) -> Official | None:
    """The one person on the agenda this voice is, else None.

    With a first name, both must fit. A surname alone counts only for a voice that acts as an official or staff, and
    only when one person on the agenda has it. A transcript spells by ear, so a surname that sounds the same fits when
    none is spelled the same."""
    if not name.last:
        return None
    surname = {o: person_words(o.full_name)[-1].lower() for o in officials}
    hits = [o for o, last in surname.items() if last == name.last.lower()]
    hits = hits or [o for o, last in surname.items() if people.same(last, name.last.lower())]
    acts_as_official = name.role.split(":")[0] in ("official", "staff")
    first = (name.first or "").lower()
    fits = [o for o in hits if first and _same_first(first, person_words(o.full_name)[0].lower())]
    if fits or not acts_as_official:
        return fits[0] if len(fits) == 1 else None
    # "Mayor Pro Tem Ann Leeds. Holt." can give Holt the first name of the member called just before: then only the
    # surname counts. Any other first name is another person.
    borrowed = any(first == person_words(o.full_name)[0].lower() for o in officials)
    return hits[0] if len(hits) == 1 and (not first or borrowed) else None


def _same_first(a: str, b: str) -> bool:
    """The same first name or its short form. Sounding a little alike is not enough: Elton is not Yolanda."""
    return a == b or (people.fsame(a, b) and (len(a) == 1 or len(b) == 1 or people.spelled_alike(a, b)
                                              or bool(people.NICK.get(a, set()) & people.NICK.get(b, set()))))


def with_agendas(lists: Lists, meetings: Sequence[Meeting], officials: dict[str, list[Official]]) -> Lists:
    """The lists plus everyone any of this place's agendas names, for the rules to recognise."""
    m = meetings[0]
    key = place_key(m.place, m.place_type, m.state_code)
    known = {(tuple(p), t) for p, t in lists.roster.get(key, [])}
    known |= {(tuple(person_words(o.full_name)), ("council member" if o.is_elected else o.title.lower()))
              for people_ in officials.values() for o in people_}
    lists.roster[key] = sorted(((list(p), t) for p, t in known if len(p) > 1), key=str)
    return lists


def name_place(
    meetings: Sequence[Meeting], labels: dict[str, dict[str, int]], officials: dict[str, list[Official]], lists: Lists
) -> tuple[dict[str, list[VoiceName]], dict[str, int]]:
    """``{meeting id: named voices}`` for one place, all its meetings read together, and the refusals by reason."""
    out: dict[str, list[VoiceName]] = {}
    refused: dict[str, int] = {}
    if not meetings:
        return out, refused
    lists = with_agendas(lists, meetings, officials)
    for v in read_place(list(meetings), lists):
        m = v.meeting
        out[m.meeting_id] = []
        if m.is_school:  # nobody in a school body's meeting is named
            continue
        names, no = choose(m.turns, v.words, v.rules, [], v.minors, lists.pairs(m), lists.firsts)
        for reason, n in no.items():
            refused[reason] = refused.get(reason, 0) + n
        label = {n: s for s, n in labels[m.meeting_id].items()}
        for s, n in sorted(names.items()):
            role = n.role.split(":")[0]
            out[m.meeting_id].append(
                VoiceName(label[s], n.first, n.last, role, n.basis, v.words[s],
                          match_official(n, officials.get(m.meeting_id, [])))
            )
    return out, refused
