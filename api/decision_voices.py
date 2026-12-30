"""The people inside a decision's own record, as it is served (#5610).

A decision's ``human_element`` and ``competing_views`` name who spoke by a speaker id written from their name
("karen_whitfield_resident_tuscaloosa"), and tell residents' stories. The page shortened those ids itself, so the full names
still reached every reader's browser. ``hide_residents`` runs last, on the answer the site's own name filter has read:

- **Ids.** A resident's id keeps the first name and an initial (``redact_speaker_slug``). An official's stays. At a school
  board no resident is named at all. The other ids a reading writes from what an item is about ("lien_karen_whitfield") lose
  the same names.
- **Text.** It stays as the site's filter left it. One thing is added: where a resident's full name is still there, first and
  last name next to each other, it reads "[name]", the filter's own mask. A single word is never touched: it can be the
  town's name, a business's or somebody else's.
- **Sensitive details and children.** A story about health, age, faith and the like (``core_lib.privacy.sensitive``) loses its
  id, and the name in it reads "[name]". A child loses both everywhere.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import pairwise
from typing import Any

from core_lib.privacy.name_order import NOT_NAMES, first_and_last, leanings
from core_lib.privacy.names import (
    ENTITY_WORDS,
    NAME_MASK,
    OFFICE_TITLES,
    official_name_key,
)
from core_lib.privacy.sensitive import is_sensitive
from pydantic import BaseModel

from api.routes.decision_people import (
    LEAD_TITLES,
    MINOR_TOKENS,
    PRIVATE_ROLES,
    parse_slug,
    redact_speaker_slug,
)

ID_KEYS = frozenset({"person_id", "person_ids", "speaker_id", "speaker_ids", "held_by"})
BLOBS = ("human_element", "competing_views", "smart_brevity")
# Ids written from what an item is about. They can hold a resident's name too.
REF_KEYS = ("subject_id", "legislation_refs", "financial_item_refs", "place_refs")
TEXT_KEYS = ("headline", "decision_statement")


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


# How a text or an id may address somebody. "Bishop" and "Elder" are last names too, so they count only at the start.
_CALLED = _words("bishop brother coach deacon elder father pastor sister")
# Words in an id that may be a public job, a body's name, or a job in a company, a club or a congregation. The site's filter
# decides about the name in a text. A story about their health is still a private one.
_MAYBE_PUBLIC = _words(
    "administrator assistant attorney authority board commission committee coordinator council department director district "
    "employee engineer fire head manager marshall member office police president principal rep representative secretary "
    "sheriffs staff teacher treasurer ward"
)
# Words that say the person holds an office, does a public job or runs for a seat. Nothing in a text about them is hidden.
_PUBLIC_WORK = (
    OFFICE_TITLES
    | LEAD_TITLES
    | _words("candidate corporal firefighter incumbent inspector marshal moderator nominee planner")
) - _MAYBE_PUBLIC
_TITLES = OFFICE_TITLES | LEAD_TITLES | {"corporal", "firefighter", "inspector"}
_MEMBER_OF = frozenset({"council", "board", "commission", "committee", "assembly"})
_LAST_TWO_WORDS = re.compile(r"(?:([\w'’-]+)\s+)?([\w'’-]+)\.?\s+$")
# "Karen Whitfield Realty", "the Karen Whitfield Trail": a business, or a thing named after somebody.
_ENTITY_NEXT = re.compile(
    rf"(?:\s+(?:Jr|Sr)\b\.?)?\s+(?=[A-Z])(?i:{'|'.join(sorted(map(re.escape, ENTITY_WORDS)))}|pllc)\b"
)
# "at Grant Park": a place, although it could be a person's name.
_AT_A_PLACE = re.compile(r"\b(?:the|in|at|near|to|through|around|outside|inside|behind|along)\s+$", re.IGNORECASE)
# "Karen Whitfield Appointed to the Library Board": somebody who takes a public seat.
_TAKES_A_SEAT = re.compile(
    r"['’]?s?\s+(?:(?:is|was|has been)\s+)?(?:re-?)?(?:appointed|elected|sworn in|nominated)\b", re.IGNORECASE
)
_PUT_IN_A_SEAT = re.compile(r"\b(?:re-?)?(?:appoint|elect|nominat)(?:e|s|es|ed|ing)?\s+$", re.IGNORECASE)
# "john_smith_youth_pastor" works with children.
_WORKS_WITH_CHILDREN = _words(
    "advisor affairs agency and care coalition coordinator director family first justice leader "
    "leadership minister ministry pastor program services teacher united worker"
)
_CHILDS_AGE = re.compile(
    r"(?i:(?:\d|1[0-7])[- ]years?[- ]old|age[d]? (?:\d|1[0-7])(?!\d)|"
    r"(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|\d{1,2}th)[- ]grade(?:r| student))"
)
_NO_MARKS = str.maketrans("", "", "'’.")

Name = tuple[str, ...]  # first name, middle name if any, last name; lower case


@dataclass
class _Text:
    """One string of the record, and where it is written back."""

    holder: Any
    key: Any
    text: str
    story: int | None = None  # which story it belongs to
    plain: str = ""  # for the quick check, before any pattern

    def __post_init__(self) -> None:
        self.plain = self.text.translate(_NO_MARKS).lower()

    def write(self, text: str) -> None:
        if text != self.text:
            self.text = self.holder[self.key] = text


@dataclass
class _Person:
    """One private person the record's ids name."""

    name: Name
    slugs: set[str] = field(default_factory=set)
    child: bool = False
    works: bool = False  # an id gives them a public job
    maybe: bool = False  # or one that may be public
    official: bool = False  # a text gives them a public title
    thing: bool = False  # an organization or a place has the same name
    texts: list[_Text] = field(default_factory=list)  # the ones that may hold the name
    stories: set[int] = field(default_factory=set)  # theirs, about something sensitive


def _ids(x: Any) -> Iterator[str]:
    """Every speaker id inside a JSON value."""
    if isinstance(x, dict):
        for k, v in x.items():
            if k in ID_KEYS and isinstance(v, (str, list)):
                yield from (s for s in (v if isinstance(v, list) else [v]) if isinstance(s, str))
            yield from _ids(v)
    elif isinstance(x, list):
        for v in x:
            yield from _ids(v)


def _texts(
    holder: Any, keys: Iterable[Any], stories: list[dict[str, Any]], story: int | None = None
) -> Iterator[_Text]:
    """Every string but the ids, from ``holder[key]`` down. An object with one person's id is a story: it goes on ``stories``."""
    for key in keys:
        x = holder[key]
        if isinstance(x, str):
            yield _Text(holder, key, x, story)
        elif isinstance(x, list):
            yield from _texts(x, range(len(x)), stories, story)
        elif isinstance(x, dict):
            inner = story
            if any(isinstance(x.get(k), str) for k in ("person_id", "speaker_id")):
                stories.append(x)
                inner = len(stories) - 1
            yield from _texts(x, [k for k in x if k not in ID_KEYS and k != "held_by_organizations"], stories, inner)


def _tokens(slug: str) -> list[str]:
    return [t for t in slug.lower().split("_") if t and not t.isdigit()]


def _child_at(tokens: list[str]) -> int | None:
    """Where an id says its person is a child, or None."""
    for i, t in enumerate(tokens):
        if t in MINOR_TOKENS and not (i + 1 < len(tokens) and tokens[i + 1] in _WORKS_WITH_CHILDREN):
            return i
    return None


def _name(slug: str, place: str | None) -> Name:
    """The person's name as the id gives it, first name first; () when it holds no whole name."""
    tokens = _tokens(slug)
    if len(tokens) > 3 and tokens[0] in _CALLED:
        tokens = tokens[1:]
    child = _child_at(tokens)
    if child is not None:
        words = tokens[:child]
    else:
        p = parse_slug("_".join(tokens), place)
        words = list(p.name_tokens) if p else []
    words = [t for t in words if t not in NOT_NAMES]
    if len(words) == 3:
        first, second, third = (leanings().get(w, 0) for w in words)
        if first > 0 > second and third >= 0:
            words = words[:2]  # "karen_whitfield_library": the last word isn't a last name, and the one before it is
    if len(words) < 2 and child is None and len(tokens) > 2:
        # What follows the name can't be told from it ("karen_whitfield_5300_oak_ave"). Two words the list knows are enough.
        order = first_and_last(tokens[:2])
        if order and leanings().get(order[0], 0) > 0 > leanings().get(order[1], 0):
            return order
    if not 2 <= len(words) <= 3:
        return ()
    first, last = first_and_last(words) or (words[0], words[-1])
    middle = [w for w in words if w not in (first, last)]
    name = tuple(w.translate(_NO_MARKS) for w in (first, *middle, last))
    return name if len(name[0]) > 1 and len(name[-1]) > 1 else ()


def _spelled(word: str) -> str:
    """One word of a name as a text writes it, with a capital: "mclaughlin" finds "McLaughlin", "obrien" finds "O'Brien"."""
    return rf"(?=[A-Z])(?i:{re.escape(word[:1])}['’]?{re.escape(word[1:])})"


@lru_cache(maxsize=2048)
def _whole_name(name: Name, short: bool = False) -> re.Pattern[str]:
    """ "Karen Whitfield", "Karen Q. Whitfield" or "Whitfield, Karen"; the id's own middle name may stand between. With
    ``short``, also what the site's filter writes: "Karen W.", and "Karen S." for the headline "Karen Whitfield's Story"."""
    first, last = _spelled(name[0]), _spelled(name[-1])
    middle = "".join(rf"|{_spelled(m)}" for m in name[1:-1])
    between = rf"(?:[\s-]+(?:[A-Z]\b\.?{middle}))?"
    ways = [rf"{first}{between}[\s-]+{last}(?:-[A-Z]\w+)?", rf"{last},?\s+{first}{between}"]
    if short:
        ways += [rf"{first}{between}\s+[A-Z]\.", rf"{last},?\s+[A-Z]\."]
    return re.compile(rf"(?<![\w-])(?:{'|'.join(ways)})(?!\w)")


def _title_before(text: str, start: int) -> str | None:
    """The title right before ``start``: "commissioner", or "council member"; None when there isn't one."""
    m = _LAST_TWO_WORDS.search(text[max(0, start - 60) : start])
    if not m:
        return None
    two, one = (m.group(1) or "").lower(), m.group(2).lower()
    if one in ("member", "members") and two in _MEMBER_OF:
        return f"{two} member"
    return next((t for t in (one, one.removesuffix("s")) if t in _TITLES), None)


def _takes_a_seat(text: str, start: int, end: int) -> bool:
    return bool(_TAKES_A_SEAT.match(text, end) or _PUT_IN_A_SEAT.search(text[max(0, start - 20) : start]))


def _is_public(slug: str, name: Name, officials: frozenset[Any]) -> bool:
    """An official: the id gives an elected or appointed title, or the name is on the place's list of officials and the id
    doesn't say resident."""
    if redact_speaker_slug(slug) == slug:
        return True
    return bool(name) and _on_the_list(name, officials) and not PRIVATE_ROLES & set(_tokens(slug))


def _on_the_list(name: Name, officials: frozenset[Any]) -> bool:
    return bool(officials) and any(
        official_name_key(f"{a} {b}") in officials for a, b in ((name[0], name[-1]), (name[-1], name[0]))
    )


def _names_a_thing(name: Name, refs: Iterable[str]) -> bool:
    """Whether an organization or a place of the decision carries the name ("karen_whitfield_realty_llc")."""
    pair = "_".join(name)
    for ref in refs:
        low = ref.lower()
        if pair in low and (
            name[-1] in ENTITY_WORDS or set(low.split(pair, 1)[1].split("_")) & (ENTITY_WORDS | {"pllc"})
        ):
            return True
    return False


def _strings(x: Any) -> Iterator[str]:
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


def _organizations(x: Any) -> Iterator[tuple[dict[str, Any], list[Any]]]:
    """Every ``held_by_organizations`` list, with the object it is in."""
    if isinstance(x, list):
        for v in x:
            yield from _organizations(v)
    elif isinstance(x, dict):
        for k, v in x.items():
            if k == "held_by_organizations" and isinstance(v, list):
                yield x, v
            else:
                yield from _organizations(v)


def _write_ids(x: Any, served: dict[str, str | None]) -> None:
    """Every speaker id inside a JSON value, as ``served`` gives it, in place."""
    if isinstance(x, list):
        for v in x:
            _write_ids(v, served)
    elif isinstance(x, dict):
        for k, v in x.items():
            if k in ID_KEYS and isinstance(v, str):
                x[k] = served.get(v)
            elif k in ID_KEYS and isinstance(v, list):
                _write_ids(v, served)
                x[k] = [s for s in (served.get(s) if isinstance(s, str) else s for s in v) if s]
            else:
                _write_ids(v, served)


def _in_refs(name: Name, hide: bool) -> str:
    """What a resident's name reads as inside such an id: "karen_w", or "resident" when the name is hidden or its order unknown."""
    return "resident" if hide or not first_and_last(name) else f"{name[0]}_{name[-1][0]}"


def _shorten_refs(value: Any, names: dict[Name, str]) -> Any:
    """An id, or a list of them, with each of ``names`` as given ("lien_karen_whitfield" -> "lien_karen_w")."""
    if isinstance(value, list):
        return [_shorten_refs(v, names) for v in value]
    if not isinstance(value, str):
        return value
    low = value.lower()
    for name, new in names.items():
        if name[0] in low and name[-1] in low:
            first, last = re.escape(name[0]), re.escape(name[-1])
            either = rf"(?<![a-z])(?:{first}_(?:[a-z]+_)?{last}|{last}_{first})(?![a-z])"
            value = re.sub(either, new, value, flags=re.IGNORECASE)
    return value


def shorten_ref(
    value: str | None, slugs: Iterable[str], place: str | None, *, school_board: bool = False
) -> str | None:
    """One id written from what a decision is about, without the names of the residents in its speaker ids (``slugs``)."""
    if not value:
        return value
    names = [n for s in slugs if redact_speaker_slug(s) != s and (n := _name(s, place))]
    hidden = {n for s in slugs if _child_at(_tokens(s)) is not None and (n := _name(s, place))}
    return _shorten_refs(value, {n: _in_refs(n, school_board or n in hidden) for n in names})


def _people(
    slugs: Iterable[str], place: str | None, officials: frozenset[Any]
) -> tuple[dict[str, str | None], list[_Person]]:
    """What each id is served as, and the private people the ids name. Somebody any id calls an official isn't one of them."""
    served: dict[str, str | None] = {}
    people: dict[Name, _Person] = {}
    public: set[frozenset[str]] = set()
    for slug in dict.fromkeys(slugs):
        name = _name(slug, place)
        if _is_public(slug, name, officials):
            served[slug] = slug
            public.add(frozenset((name[0], name[-1])) if name else frozenset())
            continue
        served[slug] = redact_speaker_slug(slug)
        if name:
            person = people.setdefault((name[0], name[-1]), _Person(name))
            person.slugs.add(slug)
            tokens = _tokens(slug)
            person.child |= _child_at(tokens) is not None
            if not PRIVATE_ROLES & set(tokens):  # "resident_fire_district": a resident, and the place's name
                member = any(a in _MEMBER_OF and b == "member" for a, b in pairwise(tokens))
                person.works |= member or bool(_PUBLIC_WORK & set(tokens))
                person.maybe |= bool(_MAYBE_PUBLIC & set(tokens))
    return served, [
        p
        for p in people.values()
        if frozenset((p.name[0], p.name[-1])) not in public and not _on_the_list(p.name, officials)
    ]


def _is_a_child(name: Name, texts: list[_Text]) -> bool:
    """Whether a text gives the person a child's age or grade ("Maya L., an 8-year-old", "fourth-grader Maya L.")."""
    texts = [t for t in texts if _CHILDS_AGE.search(t.text)]
    if not texts:
        return False
    who, age = _whole_name(name, True).pattern, _CHILDS_AGE.pattern
    said = re.compile(
        rf"\b{age}\s+(?:(?:boy|girl|resident|student)\s+)?{who}|\b[Aa]s an? {age}(?: resident| student)?, {who}|"
        rf"{who},?\s+(?:who is\s+|is\s+)?(?:an?\s+)?{age}\b(?!['’]s| [A-Z]| (?:child|daughter|son|grand|teacher))"
    )
    return any(said.search(t.text) for t in texts)


def hide_residents(
    decision: dict[str, Any] | BaseModel,
    *,
    place: str | None,
    school_board: bool,
    officials: frozenset[Any] = frozenset(),
) -> Any:
    """Take the private residents out of a decision, in place, after the site's name filter has read it. ``officials`` are the
    name keys of the place's officials (``privacy_redaction.officials_for``). Returns ``decision``."""
    data = decision if isinstance(decision, dict) else vars(decision)
    slugs = [s for key in BLOBS for s in _ids(data.get(key))]
    if not slugs:
        return decision
    served, people = _people(slugs, place, officials)
    if school_board:
        served = {s: new if new == s else None for s, new in served.items()}
    stories: list[dict[str, Any]] = []
    texts = list(_texts(data, [k for k in (*TEXT_KEYS, *BLOBS) if data.get(k)], stories))
    organizations = list(_organizations(data.get("competing_views")))
    refs = [*(s for _, listed in organizations for s in _strings(listed)), *_strings(data.get("place_refs"))]

    by_slug = {s: person for person in people for s in person.slugs}
    for person in people:
        _read(person, [t for t in texts if person.name[0] in t.plain or person.name[-1] in t.plain], refs)
    for i, story in enumerate(stories):
        key = next(k for k in ("person_id", "speaker_id") if isinstance(story.get(k), str))
        person = by_slug.get(story[key])
        if served.get(story[key]) == story[key] or (person and (person.official or person.works)):
            continue
        if is_sensitive(*(t.text for t in texts if t.story == i)):
            story[key] = None
            if person:
                person.stories.add(i)
    for person in people:
        _mask(person)
        if person.child:
            served.update(dict.fromkeys(person.slugs))

    names = {p.name: _in_refs(p.name, school_board or p.child) for p in people}
    for key in BLOBS:
        _write_ids(data.get(key), served)
    for holder, listed in organizations:
        holder["held_by_organizations"] = [
            o for o in listed
            if not isinstance(o, str) or set(o.lower().split("_")) & ENTITY_WORDS or _shorten_refs(o, names) == o
        ]  # fmt: skip
    for key in REF_KEYS:
        if data.get(key):
            data[key] = _shorten_refs(data[key], names)
    return decision


def _read(person: _Person, texts: list[_Text], refs: list[str]) -> None:
    """What the texts that may hold a person's name say about them."""
    person.texts = texts
    first, last = person.name[0], person.name[-1]
    both = [t for t in texts if first in t.plain and last in t.plain]
    whole = _whole_name(person.name) if both else None
    found = [(t.text, *m.span()) for t in both for m in whole.finditer(t.text)] if whole else []
    titles = {title for text, start, _ in found if (title := _title_before(text, start))}
    # "Council Member Karen Whitfield": an official after all, whatever the id says. "President" can be a club's.
    person.official = bool(titles - _MAYBE_PUBLIC) or any(_takes_a_seat(*at) for at in found)
    person.maybe |= bool(titles)
    person.thing = _names_a_thing(person.name, refs) or (
        last in ENTITY_WORDS and any(_AT_A_PLACE.search(x[:i]) for x, i, _ in found)
    )
    person.child = not person.official and (person.child or _is_a_child(person.name, texts))


def _mask(person: _Person) -> None:
    """Put "[name]" where the texts still name a private person."""
    if person.official:
        return
    for t in person.texts:
        if person.child or t.story in person.stories or (person.stories and is_sensitive(t.text)):
            t.write(_whole_name(person.name, True).sub(NAME_MASK, t.text))
        elif (
            not (person.works or person.maybe or person.thing)
            and person.name[0] in t.plain
            and person.name[-1] in t.plain
        ):
            t.write(
                _whole_name(person.name).sub(
                    lambda m: m.group(0) if _ENTITY_NEXT.match(m.string, m.end()) else NAME_MASK, t.text
                )
            )
