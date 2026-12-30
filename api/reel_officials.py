"""Who took part in one meeting's decisions, for the picture of officials in the Topic map of Reels (#5623). Pure.

A decision's record names its speakers in slugs an AI wrote from captions ("ann_samples_council_president_springfield").
``api/reel_map_rules.py`` keeps the people recorded with an office and drops everyone else. This module decides what each
of them is called, over the whole meeting at once:

- **On the town's list:** the list's own spelling, as before.
- **Not on it:** the surname as heard (``heard=True``), and the page says the spelling may be wrong. A meeting's near
  spellings of one surname are one person ("Sampel" and "Sampels"), shown in the spelling most of its decisions have.
- **Nothing solid heard** (no name, a first name alone, a place, an ordinary word such as "pressure"): the office alone.
  Such a record can stand for several people, so the page lists it and never draws it as a person.

Two people are never made one on a guess: surnames with different first names stay apart ("N. Sample" and "D. Sample"), so
do different surnames that one decision lists side by side, and a bare surname that fits two people is the office alone.
"""

from __future__ import annotations

import difflib
import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, NamedTuple

from core_lib.privacy.given_names import given_names
from core_lib.privacy.ordinary_words import is_ordinary

from api.reel_map_rules import find_office, on_roster, speakers_of, word_set


class Official(NamedTuple):
    #: The person; None when only the office is certain.
    name: str | None
    role: str
    #: True when ``name`` is the surname as heard, not confirmed by the town's list.
    heard: bool = False


# fmt: off
#: Words around a name that are not it: forms of address, offices, bodies, departments and the reading's own fillers.
_NOT_A_NAME = word_set("""
    mr mrs ms miss dr rev reverend sir madam madame mister the and of at from by his her our
    unknown unidentified unnamed null none role person speaker male female man woman member members
    president vice chair chairman chairwoman chairperson chairs mayor councilmember councilman councilwoman councilor
    councillor alderman alderwoman commissioner commissioners supervisor supervisors selectman selectwoman trustee chief
    officer director manager administrator attorney clerk sheriff deputy interim acting pro tem temp liaison judge coach
    council board commission committee city town county village state district ward position seat select school public
    building health human services service finance planning water fire police safety zoning library housing parks works
    special beverage adjustment light department office staff task force highway engineer planner parliamentarian
    maam god self awesome echo compressional deafening ducking trifles cip cipc cityof
    one two three four five six seven eight nine ten
""")
_STATES = word_set("alabama florida georgia illinois massachusetts washington wisconsin al fl ga il ma wa wi")
#: First names people are called by, which a surname hardly ever is: "Council member Mike" says too little.
_ONLY_FIRST = word_set("""
    alan alison allison amy andrea andrew andy angela ann anna anne arlene barbara ben betty bill bob brandon brian caleb
    carl carol cathy charlie chris christine christopher cindy cynthia dan daniel dave david deb debbie deborah dennis diane
    dick don donna doug ed edward elizabeth emily eric frank fred gary george greg heather henry ingrid jack jacob jake james jane
    janet jason jay jean jeff jennifer jeremiah jeremy jerry jessica jim jimmy joan joe john johnny jon jonathan joseph josh
    joshua judy julie karen kate katherine kathy keith ken kenneth kevin kim kirk larry laura laurie linda lisa liz lori
    louie lydia lyn lynn margaret maria mark martha mary matt matthew megan melissa michael mickey michelle mike nancy nate nathan nicole
    nick pam pamela pat patricia patrick paul peggy peter phil philip rachel randy rebecca rhonda rich richard rick rob robbie
    robert robin rodney roger ron ronald rosie ruth ryan sally sam samuel sandra sandy sara sarah sean sharon sheila sonia sonja
    sonny sonya stefan stephan stephanie stephen steve steven sue susan tanya ted teresa terry tim timothy tina todd tom tony
    trina vanessa vicki walter wendy william zach
""")
#: Ordinary words that are common surnames too: "Council member Green".
_SURNAMES_TOO = word_set("""
    banks barber best bishop black brown bush church cook craft cross day field fields fish fisher forest fox green hall hill
    hope hunt judge king knight lane law laws levy little long love marsh mills moss page park parks pope power powers price
    rice rose small snow stone street swift wall ward waters weaver wells west white wood woods young
""")
#: The heads of a council are members of it: "Council president Sample" and "Council member Sample" are one person.
_BODY = {
    "Council member": "council", "Council president": "council", "Deputy mayor": "council", "Vice mayor": "council",
    "Mayor pro tem": "council", "Mayor": "council", "Select board member": "board", "Commissioner": "board",
    "Supervisor": "board", "Chair": "board", "Vice chair": "board",
}
#: The office shown for someone recorded under several: the one said most, and on a tie not the plain member's.
_PLAIN = frozenset({"Council member", "Select board member", "Commissioner", "Supervisor"})
# fmt: on
#: Offices that private groups and workplaces have too. The surname is shown only when the record says which public body.
_NEEDS_A_BODY = {
    "Chair": frozenset(
        {"board", "commission", "commissioners", "committee", "council", "authority"}
    ),
    "Vice chair": frozenset(
        {"board", "commission", "commissioners", "committee", "council", "authority"}
    ),
    "Supervisor": frozenset({"board", "county", "supervisors"}),
}
_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv"})
_SAME_SURNAME = 0.8
_SAME_FIRST_NAME = 0.7
#: From this many names, nearly all with an s at the end, the s is the captions' ("Sampel's" heard as "Sampels").
_POSSESSIVE_FROM = 5
_POSSESSIVE_SHARE = 0.85


class _Heard(NamedTuple):
    first: str | None
    #: The surname, or None when the words can't be relied on; ``words`` may still fit someone heard clearly elsewhere.
    last: str | None
    words: tuple[str, ...]


@dataclass
class _Person:
    first: str | None
    last: str
    group: str
    roster: str | None = None
    spellings: Counter[str] = field(default_factory=Counter)
    firsts: Counter[str] = field(default_factory=Counter)
    offices: Counter[str] = field(default_factory=Counter)
    decisions: set[int] = field(default_factory=set)


def _bare(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word  # fmt: skip


def _same_surname(a: str, b: str) -> bool:
    if _bare(a) == _bare(b):
        return True
    if min(len(a), len(b)) < 4 or a[0] != b[0]:
        return False
    return difflib.SequenceMatcher(None, _bare(a), _bare(b)).ratio() >= _SAME_SURNAME


def _firsts_clash(a: str | None, b: str | None) -> bool:
    if not a or not b or a[0] == b[0] and (len(a) == 1 or len(b) == 1):
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() < _SAME_FIRST_NAME


def _words(tokens: Sequence[str], places: Collection[str]) -> list[str]:
    """The words of ``tokens`` that can be a name. "o", "leary" is one word."""
    out: list[str] = []
    for i, t in enumerate(tokens):
        if i and tokens[i - 1] == "o" and t.isalpha():
            out.append(f"o{t}")
        elif t.isalpha() and t not in _NOT_A_NAME and t not in _SUFFIXES and t not in places:  # fmt: skip
            out.append(t)
    # Letters with no vowel are initials ("cj"). An initial between two names says nothing; before a surname it is a first name.
    out = [t for t in out if len(t) == 1 or t == "ng" or re.search(r"[aeiouy]", t)]
    return [t for i, t in enumerate(out) if len(t) > 1 or (i == 0 and len(out) > 1)]


def _name_part(slug: str, places: Collection[str]) -> list[str]:
    """The words of a slug where its name is: before the office, or after it when nothing is before."""
    words = [w for w in slug.lower().split("_") if w]
    at = find_office(slug)
    if at is None:
        return []
    before = _words(words[: at.start], places)
    if before:
        # "ann_sample_landmarks_committee_chair": the committee's own word is not the surname.
        of_a_committee = {"committee", "commission"} & set(words[: at.start])
        return before[:2] if of_a_committee else before
    after = words[at.end :]
    # What comes before "city council", or after "city of", is the place: "mayor_springfield_city_council".
    for i, w in enumerate(after):
        if w in ("city", "town", "county", "village"):
            if after[i + 1 : i + 2] == ["of"] or i == 0:
                after = after[:i]
            else:
                after = after[: i - 1]
            break
    return _words(after, places)


def _places(slugs: Iterable[str], town: str | None) -> frozenset[str]:
    """The town's own words, and what the meeting's records write after "<name> <office>", which is where they were."""
    out = set(re.findall(r"[a-z]+", (town or "").lower()))
    for slug in slugs:
        words = [w for w in slug.lower().split("_") if w]
        at = find_office(slug)
        if at and _words(words[: at.start], out):
            out.update(words[at.end :])
        named = [w for w in words if w.isalpha()]
        if at is None and named[:2] == ["unknown", "unknown"]:
            out.add(named[-1])
        for a, b in pairwise(words):
            # "city_of_springfield", "council_member_2_springfield"
            if a == "of" or a.isdigit():
                out.add(b)
            elif b in _STATES:
                out.add(a)
    return frozenset(out | _STATES)


def _read(words: Sequence[str], clear: Collection[str], titled: bool) -> _Heard | None:
    """First name and surname. ``clear`` holds the surnames heard on their own, which settle "Sample Ann"."""
    if not words or len(words) > 3:
        return None
    first, last = (words[0], words[-1]) if len(words) > 1 else (None, words[0])
    if first and last not in clear and (
        first in clear or (last in _ONLY_FIRST and first not in given_names())
    ):  # fmt: skip
        first, last = last, first
    a_word = is_ordinary(last) or is_ordinary(_bare(last))
    solid = (
        len(last) > 1
        and last not in _ONLY_FIRST
        and (
            not a_word
            or last in _SURNAMES_TOO
            or _bare(last) in _SURNAMES_TOO
            or (titled and len(words) == 1 and last != "president")
        )
    )
    return _Heard(first, last if solid else None, tuple(words))


def _display(surname: str) -> str:
    if surname.startswith("mc") and len(surname) > 4:
        return f"Mc{surname[2:].capitalize()}"
    return surname.capitalize()


def _find(people: Sequence[_Person], heard: _Heard, group: str, decision: int) -> list[_Person]:  # fmt: skip
    """Everyone already found that this name fits."""
    same_group = [p for p in people if p.group == group]
    if heard.last:
        return [
            p for p in same_group
            if _same_surname(p.last, heard.last)
            and not any(_firsts_clash(heard.first, f) for f in p.firsts)
            # Two spellings side by side on one decision are two people, unless only an s sets them apart.
            and (decision not in p.decisions or _bare(heard.last) in {_bare(s) for s in p.spellings})
        ]  # fmt: skip
    joined = "".join(heard.words)
    return [
        p for p in same_group
        if decision not in p.decisions
        and (
            _same_surname(p.last, joined)
            or _same_surname(p.last, heard.words[-1])
            or (len(heard.words) == 1 and heard.words[0] in p.firsts)
        )
    ]  # fmt: skip


def officials_in_meeting(
    records: Sequence[tuple[Any, Any]],
    town: str | None,
    roster: Iterable[Mapping[str, Any]],
) -> list[list[Official]]:
    """The officials of each decision in ``records`` (competing_views, speaker_ids), each once, the named ones first. One
    person has the same name and office on every decision of the meeting."""
    roster = list(roster)
    slugs = [list(dict.fromkeys(speakers_of(views, ids))) for views, ids in records]
    places = _places((s for part in slugs for s in part), town)
    parts = {s: _name_part(s, places) for part in slugs for s in part}
    parts = _without_possessives(parts)
    clear = Counter(w[0] for w in parts.values() if len(w) == 1 and w[0] not in _ONLY_FIRST)  # fmt: skip

    # (decision, office, the roster's name, what was heard), the clearest names first so the rest can join them.
    seen: list[tuple[int, str, str | None, _Heard | None]] = []
    for i, part in enumerate(slugs):
        for slug in part:
            at = find_office(slug)
            if at is None:
                continue
            titled = bool({"mr", "mrs", "ms"} & set(slug.lower().split("_")))
            confirmed = on_roster(slug, at.family, town, roster)
            heard = _read(parts[slug], clear, titled)
            body = _NEEDS_A_BODY.get(at.label)
            if heard and body and not body & set(slug.lower().split("_")):
                heard = heard._replace(last=None)
            seen.append((i, at.label, confirmed, heard))
    often = Counter(h.last for _, _, _, h in seen if h and h.last)
    seen.sort(key=lambda s: (
        s[2] is None, not (s[3] and s[3].last), not (s[3] and s[3].first),
        -often[s[3].last] if s[3] and s[3].last else 0, s[3].words if s[3] else (), s[0], s[1],
    ))  # fmt: skip

    people: list[_Person] = []
    found: list[tuple[int, str, _Person | None]] = []
    for i, office, confirmed, heard in seen:
        group = _BODY.get(office, office)
        person: _Person | None = None
        if confirmed:
            words = [w for w in re.findall(r"[^\W\d_]+", confirmed.lower()) if w not in _SUFFIXES]  # fmt: skip
            person = next((p for p in people if p.roster == confirmed and p.group == group), None)  # fmt: skip
            if person is None:
                person = _Person(words[0], words[-1], group, confirmed)
                person.firsts[words[0]] += 1
                people.append(person)
        elif heard:
            fits = _find(people, heard, group, i)
            exact = [
                p for p in fits if heard.last and _bare(p.last) == _bare(heard.last)
            ]
            fits = exact or fits
            if len(fits) == 1 or (len(fits) > 1 and heard.last and not exact):
                person = fits[0]
            elif not fits and heard.last:
                person = _Person(heard.first, heard.last, group)
                people.append(person)
        if person:
            person.decisions.add(i)
            person.offices[office] += 1
            if heard and heard.last:
                person.spellings[heard.last] += 1
                if heard.first and not person.roster:
                    person.firsts[heard.first] += 1
        found.append((i, office, person))

    named = {id(p): _official(p, people) for p in people}
    out: list[dict[Official, None]] = [{} for _ in records]
    for i, office, person in found:
        out[i][named[id(person)] if person else Official(None, office)] = None
    return [sorted(part, key=lambda o: (o.name is None, o.role, o.name or "")) for part in out]  # fmt: skip


def _without_possessives(parts: Mapping[str, list[str]]) -> dict[str, list[str]]:
    """When nearly every name of a meeting ends in s, the captions wrote "Sampel's" as "Sampels": the s goes."""
    lasts = {w[-1] for w in parts.values() if w}
    ending = [w for w in lasts if w.endswith("s")]
    if len(ending) < _POSSESSIVE_FROM or len(ending) < _POSSESSIVE_SHARE * len(lasts):
        return dict(parts)
    return {s: [*w[:-1], w[-1][:-1] if len(w[-1]) > 3 and w[-1].endswith("s") else w[-1]] if w else w for s, w in parts.items()}  # fmt: skip


def _official(person: _Person, people: Sequence[_Person]) -> Official:
    offices = person.offices
    role = min(offices, key=lambda o: (-offices[o], o in _PLAIN, o))
    if person.roster:
        return Official(person.roster, role)
    spelling = min(person.spellings, key=lambda s: (-person.spellings[s], s.endswith("s"), s))  # fmt: skip
    name = _display(spelling)
    others = [p for p in people if p is not person and not p.roster and _bare(p.last) == _bare(person.last)]  # fmt: skip
    if others and person.firsts:
        name = f"{person.firsts.most_common(1)[0][0][0].upper()}. {name}"
    return Official(name, role, heard=True)
