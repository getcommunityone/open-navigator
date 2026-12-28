"""Places a meeting mentions (#5463), and the rule that a private home keeps only its census tract.

``privatize`` runs on the model's reply before anything is saved: a home is turned into a tract in memory and its
address is dropped. ``check`` then keeps a place only when the transcript's own words carry it. Pure functions."""

# ruff: noqa: SIM905  (word lists read better as text)
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from llm.mentions.referenced.check import Reference, heard_in, is_own
from llm.mentions.referenced.lines import Line, generic, key

PLACE_TYPES = frozenset("address business public_building park school road intersection neighborhood development other".split())
# Only these are one spot on the ground. A road, a neighborhood or a whole town has no one tract.
POINT_TYPES = frozenset("address business public_building park school intersection development".split())
_NOT_HOMES = frozenset("business public_building park school".split())

SUFFIX = (
    r"(?:street|st|road|rd|avenue|ave|drive|dr|lane|ln|court|ct|way|boulevard|blvd|circle|cir|place|pl|highway|hwy|parkway|"
    r"pkwy|trail|terrace|loop|pike)\b\.?"
)
_NUMBER_WORD = (
    r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|"
    r"nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|oh)"
)
ADDRESS_RE = re.compile(
    rf"(?i)\b(?:\d{{1,6}}[a-z]?|{_NUMBER_WORD}(?:[\s-]+{_NUMBER_WORD})*)\s+(?:(?:[nsew]\.?|north|south|east|west)\s+)?"
    rf"(?:[\w'’.]+\s+){{0,3}}?{SUFFIX}"
)
_NUMBERED = re.compile(r"^\s*\d{1,6}[a-z]?\s+[A-Za-z]")
_PLAIN = frozenset("the a an of at on in and or north south east west county road street house home property lot".split())


def has_house_number(text: str | None) -> bool:
    return bool(text) and bool(_NUMBERED.match(text) or ADDRESS_RE.search(text))


def mask(text: str) -> str:
    return ADDRESS_RE.sub("[address]", text)


def _street_words(address: str) -> set[str]:
    """The words that name the street: "412 Zzyzx Street" -> {"zzyzx"}, plus the house number."""
    words = re.findall(r"[a-z0-9]+", address.lower())
    skip = _PLAIN | frozenset(re.findall(r"[a-z]+", SUFFIX))
    return {w for w in words if w not in skip and (len(w) > 2 or w.isdigit()) and not re.fullmatch(_NUMBER_WORD, w)}


def reveals(text: str | None, addresses: Iterable[str]) -> bool:
    """Could this text give one of the addresses away?"""
    if not text:
        return False
    if ADDRESS_RE.search(text):
        return True
    said = set(re.findall(r"[a-z0-9]+", text.lower()))
    return any(said & _street_words(a) for a in addresses)


def is_private(row: dict[str, Any]) -> bool:
    """A home, or anything with a house number that isn't plainly a business or a public place. When unsure, private."""
    if row.get("home"):
        return True
    return row.get("type") not in _NOT_HOMES and any(has_house_number(str(row.get(k) or "")) for k in ("heard", "name"))


def _line_of(row: dict[str, Any], lines: list[Line], heard: str) -> Line | None:
    digits = re.sub(r"\D", "", str(row.get("n") or ""))
    line = next((x for x in lines if digits and x.number == int(digits)), None)
    if line is None or not heard_in(heard, line.text):
        line = next((x for x in lines if heard_in(heard, x.text)), None)
    return line


def clean_fields(row: dict[str, Any]) -> dict[str, Any]:
    """``d`` is only ever a number and ``item`` carries no address: the model sometimes writes one into either."""
    out = dict(row)
    if "d" in out:
        d = str(out["d"]).strip()
        out["d"] = d if d.isdigit() else None
    if out.get("item"):
        out["item"] = mask(str(out["item"]))
    return out


def privatize(
    answer: Iterable[dict[str, Any]], lines: Iterable[Line], tract_of: Callable[[list[str]], list[str | None]]
) -> list[dict[str, Any]]:
    """The reply with every private address gone. A home becomes ``{"k": "home", "n", "tract", "type", "d", "item", "q"}``,
    and ``{"k": "hidden", "lines"}`` names the lines no quote or clip may use."""
    lines, answer = list(lines), [clean_fields(r) for r in answer]
    homes, others = [], []
    for row in answer:
        if row.get("k") == "place" and is_private(row):
            heard = str(row.get("heard") or row.get("name") or "").strip()
            line = _line_of(row, lines, heard) if heard else None
            homes.append((row, heard, line))
        else:
            others.append(row)
    addresses = [heard for _, heard, _ in homes if heard]
    if not addresses:
        return [r for r in others if not _text_reveals(r, ())]
    found = [(row, heard, line) for row, heard, line in homes if line is not None]
    tracts = tract_of([heard for _, heard, _ in found]) if found else []
    safe = [r for r in others if not _text_reveals(r, addresses)]
    for (row, _, line), tract in zip(found, tracts, strict=True):
        item = str(row.get("item") or "")
        quote = mask(line.text)
        safe.append({
            "k": "home", "n": line.number, "tract": tract, "type": row.get("type"), "d": row.get("d"),
            "item": None if reveals(item, addresses) else item or None, "_part": row.get("_part", 0),
            "q": None if reveals(quote, addresses) else quote,
        })  # fmt: skip
    hidden = sorted(x.number for x in lines if reveals(x.text, addresses))
    if hidden:
        safe.append({"k": "hidden", "lines": hidden})
    return safe


def _text_reveals(row: dict[str, Any], addresses: Iterable[str]) -> bool:
    """A row that itself names a home's street, or an address on a row that isn't a business or public place."""
    words = set().union(*(_street_words(a) for a in addresses)) if addresses else set()
    text = " ".join(str(row.get(k) or "") for k in ("heard", "name", "item", "title", "org"))
    if words & set(re.findall(r"[a-z0-9]+", text.lower())):
        return True
    return row.get("type") not in _NOT_HOMES and has_house_number(str(row.get("heard") or ""))


@dataclass(frozen=True)
class Place:
    norm: str
    name: str | None
    heard: str | None
    type_code: str
    is_private_home: bool
    tract_geoid: str | None
    item_label: str | None
    event_decision_id: str | None
    quote: str | None
    start: int | None
    geocode_query: str | None


_VAGUE = re.compile(
    r"(?i)^(?:(?:the|this|that|our|a|an|my|your)\s+)?(?:property|site|building|area|location|parcel|lot|house|home|downtown|"
    r"neighborhood|road|street|park|school|city|county|town|room|chambers?|office)s?$"
)


def _decision(row: dict[str, Any], decisions: list[tuple[str, str]]) -> str | None:
    n = re.sub(r"\D", "", str(row.get("d") or ""))
    return decisions[int(n) - 1][0] if n and 0 < int(n) <= len(decisions) else None


def check(
    answer: Iterable[dict[str, Any]], lines: Iterable[Line], own_place: str, decisions: Iterable[tuple[str, str]]
) -> tuple[list[Place], Counter]:
    """The places to keep from a reply already through ``privatize``, and a count of refusals by reason."""
    answer, lines, decisions = list(answer), list(lines), list(decisions)
    by_number = {x.number: x for x in lines}
    hidden = {n for row in answer if row.get("k") == "hidden" for n in row["lines"]}
    out: dict[str, Place] = {}
    refused: Counter = Counter()
    for row in answer:
        if row.get("k") == "home":
            line = by_number.get(row["n"])
            out.setdefault(f"home:{row['n']}", Place(
                f"home:{row['n']}", None, None, "home", True, row.get("tract"), row.get("item"), _decision(row, decisions),
                row.get("q"), line.start if line and row.get("q") else None, None,
            ))  # fmt: skip
            continue
        if row.get("k") != "place":
            continue
        heard = str(row.get("heard") or row.get("name") or "").strip()
        line = _line_of(row, lines, heard) if heard else None
        type_code = row.get("type")
        if line is None:
            refused["place not in the line"] += 1
        elif type_code not in PLACE_TYPES:
            refused["place with no type"] += 1
        elif generic(heard) or _VAGUE.match(heard) or is_own(heard, key(own_place)):
            refused["place too vague"] += 1
        else:
            shown = line.number not in hidden
            quote = mask(line.text) if type_code not in _NOT_HOMES else line.text
            out.setdefault(key(heard), Place(
                key(heard), heard, heard, type_code, False, None, str(row.get("item") or "") or None,
                _decision(row, decisions), quote if shown else None, line.start if shown else None,
                heard if type_code in POINT_TYPES else None,
            ))  # fmt: skip
    return list(out.values()), refused


def officials_named(lines: Iterable[Line], names: Iterable[str]) -> list[Reference]:
    """This place's own officials, only where the full name is said (#5463). Free: no model."""
    lines, out = list(lines), []
    for name in dict.fromkeys(names):
        if len(name.split()) < 2:
            continue
        line = next((x for x in lines if heard_in(name, x.text)), None)
        if line:
            out.append(Reference("official", key(name), name, name, None, None, None, "mention", line.text, line.start, "known"))
    return out
