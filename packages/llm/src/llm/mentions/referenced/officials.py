"""Politicians checked against the public lists we already hold (#4321).

Software mishears names, and a wrong politician is worse than a missing one. A legislator, member of Congress or governor is
kept only when the list for that state has them, and takes the list's spelling. Pure functions, plus one reader."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

QUERY = """
select p.name, p.given_name, p.family_name, p.current_jurisdiction_id as place,
       p."current_role"->>'title' as title, p."current_role"->>'org_classification' as chamber,
       p."current_role"->>'division_id' as division
from opencivicdata_person p where p.current_jurisdiction_id is not null"""

TITLES = re.compile(
    r"(?i)^(?:(?:former|the|late|honorable|hon|then|uh|um|u\.?s\.?|united states|state|lieutenant|lt|vice|deputy|attorney general|governor|gov|"
    r"senator|sen|congress(?:man|woman|member|person)|representative|rep|assembly\s?(?:man|woman|member|person)|delegate|president|"
    r"secretary|treasurer|comptroller|mayor|supervisor|commissioner|chair\w*|judge|justice|dr|mr|mrs|ms|miss)\b[.,]?\s*)+"
)
_SENATE = re.compile(r"(?i)\bsen(?:ator)?\b")
_HOUSE = re.compile(r"(?i)\b(?:congress\w*|representative|rep|assembly\w*|delegate|state legislator)\b")
_FEDERAL = re.compile(r"(?i)\b(?:u\.?s\.?|united states|congress\w*)\b")
_GOVERNOR = re.compile(r"(?i)^(?:former |the )?gov(?:ernor)?\b")
_NICK = [
    set(x.split())
    for x in (
        "michael mike mick", "robert bob rob bobby", "william bill will billy", "james jim jimmy jamie", "richard rick dick rich",
        "thomas tom tommy", "joseph joe joey", "daniel dan danny", "david dave", "steven stephen steve", "christopher chris",
        "matthew matt", "anthony tony", "edward ed eddie ted", "charles charlie chuck", "kenneth ken kenny", "timothy tim",
        "gregory greg", "jeffrey jeff", "andrew andy drew", "samuel sam", "benjamin ben", "nicholas nick", "alexander alex",
        "patrick pat", "patricia pat patty", "elizabeth liz beth betsy", "katherine kathy kate katie catherine cathy",
        "deborah debbie deb debra", "susan sue suzanne", "jennifer jen jenny", "margaret maggie peggy", "ronald ron", "donald don",
        "lawrence larry", "gerald jerry", "raymond ray", "joshua josh", "zachary zach", "rebecca becky", "jacqueline jackie",
    )
]  # fmt: skip


@dataclass(frozen=True)
class Official:
    name: str
    first: str
    last: str
    state: str  # two letters
    chamber: str  # upper, lower, executive or "" for someone no longer in office
    federal: bool
    title: str


def _plain(text: str) -> str:
    return re.sub(r"[^a-z ]", "", re.sub(r"[’'\-]", "", text.lower())).strip()


def bare(name: str) -> str:
    """ "Assemblymember Al Muratsuchi" -> "Al Muratsuchi"."""
    return TITLES.sub("", name.strip()).strip(" ,.")


def from_rows(rows: Iterable[dict[str, Any]]) -> dict[str, list[Official]]:
    """The list by state. Members of Congress sit with the state they were elected in."""
    out: dict[str, list[Official]] = defaultdict(list)
    for r in rows:
        place, division = r.get("place") or "", r.get("division") or ""
        if "/place:" in place or "/county:" in place:
            continue
        federal = place.endswith("country:us/government")
        found = re.search(r"/(?:state|territory|district):([a-z]{2})", division or place) or re.search(
            r"/(?:state|territory|district):([a-z]{2})", place
        )
        words = [w for w in _plain(r["name"]).split() if w not in ("jr", "sr", "ii", "iii", "iv")]
        if len(words) < 2:
            continue
        last = _plain(r.get("family_name") or "") or words[-1]
        state = found[1].upper() if found else "US"
        out[state].append(
            Official(r["name"], words[0], last, state, r.get("chamber") or "", federal, r.get("title") or "")
        )
    return dict(out)


def _like(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def _first(a: str, b: str) -> bool:
    return a == b or any(a in n and b in n for n in _NICK) or _like(a, b) >= 0.75 or (min(len(a), len(b)) > 2 and (a.startswith(b) or b.startswith(a)))


def listed(title: str) -> bool:
    """Is this an office the lists cover in full?"""
    return bool(_SENATE.search(title) or _HOUSE.search(title) or _GOVERNOR.search(title))


def find(name: str, title: str, organization: str, people: Iterable[Official]) -> Official | None:
    """The one person on the state's list this must be, or None. A surname alone needs exactly one serving member."""
    said = f"{title} {organization}"
    if _GOVERNOR.search(title):
        pool = [p for p in people if p.title == "Governor" or not p.chamber]
    elif _SENATE.search(title):
        pool = [p for p in people if p.chamber in ("upper", "") or p.title == "Senator"]
    else:
        pool = [p for p in people if p.chamber in ("lower", "")]
    if _FEDERAL.search(said):
        pool = [p for p in pool if p.federal]
    elif re.search(r"(?i)\bstate (?:sen|rep|legis)|assembly|delegate", title):
        pool = [p for p in pool if not p.federal]
    words = [w for w in _plain(bare(name)).split() if w not in ("jr", "sr", "ii", "iii")]
    if not words:
        return None
    serving = [p for p in pool if p.chamber]
    if len(words) == 1:
        if re.search(r"(?i)\bformer\b", title):
            return None
        hits = {p.name: p for p in serving if p.last == words[0] or p.last.split()[-1] == words[0]}
        return next(iter(hits.values())) if len(hits) == 1 else None
    first, last = words[0], words[-1]
    best: list[tuple[float, Official]] = []
    for p in pool:
        close = max(_like(last, p.last.replace(" ", "")), _like("".join(words[1:]), p.last.replace(" ", "")))
        need = (0.6 if first == p.first and last[:1] == p.last[:1] else 0.75) if p.chamber else 0.9
        if close >= need and _first(first, p.first):
            best.append((close + (0.1 if p.chamber else 0) + (0.05 if first == p.first else 0), p))
    best.sort(key=lambda t: -t[0])
    if not best or (len(best) > 1 and best[0][0] - best[1][0] < 0.02 and best[0][1].name != best[1][1].name):
        return None
    return best[0][1]
