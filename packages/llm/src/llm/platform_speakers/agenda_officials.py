"""Who sat and worked for a government on the day, from the list its own agenda prints on the first page (#5903).

Many agendas open with the council, manager, clerk and attorney, by full name and title::

    Mayor Pro Tem Ann Leeds          CITY CLERK
    Council District 5               Tom Reedy

The list is dated by its meeting, so a member who left last year is still named in last year's meetings and not in
today's. A name counts only next to a title, a vacant seat gives nobody, and fewer than three people is not a list.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MIN_PEOPLE = 3
MAX_HEAD_LINES = 90
#: Where the list is over and the business begins.
_END = re.compile(r"^(?:call to order|roll call|invocation|pledge|approval of|consent agenda|public comments?|\d+\.\s)", re.IGNORECASE)

_SEAT = r"(?:council |commission )?(?:district|ward|place|seat|post|position)[ #.]*(?:no\.? ?)?(?:\d{1,2}|[IVX]{1,4}|[A-H])|at[- ]large"
_ELECTED = (
    r"mayor pro[- ]?tem(?:pore)?|vice[- ]mayor|deputy mayor|mayor|council ?(?:member|man|woman|person)|council(?:l?or)"
    r"|council (?:president|chair)(?: pro[- ]?tem(?:pore)?)?|commissioner|commission chair(?:man|woman)?|(?:vice[- ])?chair(?:man|woman|person)?"
    r"|ald(?:er)(?:man|woman|person)|trustee|supervisor|select(?:man|woman|person)"
)
_STAFF = (
    r"(?:(?:deputy|assistant|interim|acting) )?(?:city|town|village|county|township|borough|municipal) "
    r"(?:manager|administrator|clerk|attorney|treasurer|solicitor|engineer|planner|secretary)"
)
_ELECTED_LINE = re.compile(rf"^(?:{_ELECTED})(?:[ ,\-]+(?:{_SEAT}))?$", re.IGNORECASE)
_SEAT_LINE = re.compile(rf"^(?:{_SEAT})$", re.IGNORECASE)
_STAFF_LINE = re.compile(rf"^(?:{_STAFF})$", re.IGNORECASE)
_TITLE_THEN_NAME = re.compile(rf"^({_ELECTED}|{_STAFF})[ ,:\-]+(.+)$", re.IGNORECASE)
_NAME_THEN_TITLE = re.compile(rf"^(.+?)\s*(?:,|\s-|\u2013|\u2014)\s*((?:{_ELECTED}|{_STAFF})(?:[ ,\-]+(?:{_SEAT}))?)$", re.IGNORECASE)

_SUFFIX = re.compile(r"^(?:jr|sr|ii|iii|iv)\.?$", re.IGNORECASE)
_TOKEN = re.compile(r"^(?:[A-Z][A-Za-z\u00c0-\u024f'\u2019\-]*\.?|[\"\u201c(][A-Z][\w'. \-]*[\"\u201d)]|de|la|del|van|von|der|di)$")
_NOT_A_NAME = frozenset(
    ["agenda", "attorney", "avenue", "board", "boulevard", "building", "called", "center", "chair", "city", "clerk", "commission", "council", "county", "court", "department", "district", "drive", "floor", "government", "hall", "main", "manager", "mayor", "meeting", "member", "members", "minutes", "monday", "north", "notice", "office", "order", "park", "pledge", "public", "regular", "road", "room", "session", "south", "special", "staff", "state", "street", "suite", "the", "town", "township", "treasurer", "tuesday", "vacant", "village", "wednesday", "welcome", "thursday", "friday", "website", "west", "work", "east", "phone", "fax"]
)


@dataclass(frozen=True)
class Official:
    full_name: str
    title: str
    is_elected: bool


def person_name(text: str) -> str | None:
    """The name when ``text`` is one person's full name and nothing else, else None."""
    name = " ".join(text.split()).strip(" ,;")
    if not 5 <= len(name) <= 50 or re.search(r"[\d@:/|]", name):
        return None
    core = [t for t in name.replace(",", " ").split() if not _SUFFIX.match(t)]
    if not 2 <= len(core) <= 5 or not all(_TOKEN.match(t) for t in core):
        return None
    if any(t.strip(".,\"'").lower() in _NOT_A_NAME for t in core):
        return None
    return name if len(core[-1].strip(".")) >= 2 else None


def _title(text: str) -> str:
    small = {"at", "of", "and"}
    words = [w if re.fullmatch(r"[IVX]+", w) else w.lower() if w.lower() in small else w[:1].upper() + w[1:].lower() for w in text.split()]
    return " ".join(words)


def agenda_officials(text: str) -> list[Official]:
    """The people the agenda's first page lists with a title, in page order; nobody when it prints no such list."""
    lines = []
    for raw in (text or "").splitlines()[: MAX_HEAD_LINES * 3]:
        line = " ".join(raw.split())
        if not line:
            continue
        if _END.match(line) or len(lines) >= MAX_HEAD_LINES:
            break
        lines.append(line)

    found: dict[str, Official] = {}

    def add(name: str, title: str, *, elected: bool) -> None:
        found.setdefault(name.lower(), Official(name, _title(title), elected))

    i = 0
    while i < len(lines):
        line, following = lines[i], lines[i + 1] if i + 1 < len(lines) else ""
        both = _TITLE_THEN_NAME.match(line)
        name = person_name(both.group(2)) if both else None
        title = both.group(1) if both else ""
        if not name:
            both = _NAME_THEN_TITLE.match(line)
            name = person_name(both.group(1)) if both else None
            title = both.group(2) if both else ""
        if name:
            elected = bool(_ELECTED_LINE.match(title))
            if elected and _SEAT_LINE.match(following):
                title, i = f"{title}, {re.sub(r'^(council|commission) ', '', following, flags=re.IGNORECASE)}", i + 1
            add(name, title, elected=elected)
        elif _STAFF_LINE.match(line) or _ELECTED_LINE.match(line):  # the title, then the name under it
            under = person_name(following)
            if under:
                add(under, line, elected=not _STAFF_LINE.match(line))
                i += 1
        elif (over := person_name(line)) and (_ELECTED_LINE.match(following) or _STAFF_LINE.match(following)):
            # "Ann Leeds" over "Mayor at Large", unless that title belongs to the name under it.
            after = lines[i + 2] if i + 2 < len(lines) else ""
            if not (person_name(after) and i and (_STAFF_LINE.match(lines[i - 1]) or _ELECTED_LINE.match(lines[i - 1]))):
                add(over, following, elected=not _STAFF_LINE.match(following))
                i += 1
        i += 1
    people = list(found.values())
    return people if len(people) >= MIN_PEOPLE else []
