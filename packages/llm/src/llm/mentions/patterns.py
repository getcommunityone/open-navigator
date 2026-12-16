"""Rule patterns for mentions that need no list: roads and addresses, named features (parks, lakes ...), organizations
with a company suffix, hotel and retail brands, and "Project X" names (#3264). Pure functions; no I/O."""

from __future__ import annotations

import re
from dataclasses import dataclass

# Capitalised words that start a sentence or hold a spot in speech; never the start of a name.
LEAD_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "but",
        "or",
        "so",
        "um",
        "uh",
        "oh",
        "well",
        "now",
        "then",
        "also",
        "yes",
        "no",
        "okay",
        "ok",
        "thank",
        "thanks",
        "good",
        "we",
        "i",
        "you",
        "he",
        "she",
        "they",
        "it",
        "this",
        "that",
        "these",
        "those",
        "there",
        "here",
        "our",
        "your",
        "their",
        "his",
        "her",
        "my",
        "at",
        "in",
        "on",
        "of",
        "for",
        "to",
        "from",
        "with",
        "by",
        "as",
        "if",
        "when",
        "where",
        "what",
        "who",
        "whom",
        "why",
        "how",
        "all",
        "any",
        "each",
        "every",
        "some",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "first",
        "second",
        "third",
        "next",
        "last",
        "madam",
        "mr",
        "mrs",
        "ms",
        "dr",
        "mayor",
        "councilor",
        "councilman",
        "councilwoman",
        "commissioner",
        "councilmember",
        "councilperson",
        "president",
        "chair",
        "chairman",
        "chairwoman",
        "co-chairman",
        "vice",
        "sir",
        "please",
        "let",
        "motion",
        "item",
        "agenda",
        "ordinance",
        "resolution",
        "section",
    ]
)

_CAP = r"[A-Z][A-Za-z0-9'’\-]*"
_CAPS = rf"{_CAP}(?:\s+(?:of\s+|the\s+|de\s+|la\s+|and\s+)?{_CAP}){{0,4}}(?:\s+\d{{1,3}}\b)?"

ROAD_WORDS = (
    r"Road|Rd|Street|St|Avenue|Ave|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Highway|Hwy|Parkway|Pkwy|Pike|"
    r"Circle|Cir|Terrace|Place|Pl|Expressway|Freeway|Turnpike|Loop|Causeway"
)
FEATURE_WORDS = (
    r"Park|Lake|River|Creek|Mountain|Plaza|Square|Trail|Field|Fields|Stadium|Cemetery|Airport|Library|Hospital|"
    r"Mall|Landing|Greenway|Beach|Forest|Preserve|Reservoir|Dam|Falls|Hills|Heights|Village|Bayou|Bay|Springs|"
    r"Island|Marina|Bridge|Trail|Shores?|Retreat|Arena|Amphitheater|Amphitheatre|Fairgrounds|Campus|Community Center|Recreation Center|"
    r"Civic Center|Senior Center|Farmers Market|Courthouse|City Hall|Town Hall|Industrial Park|Business Park"
)
# "Council Retreat" is a meeting, "River Run Retreat" a development (#3357)
RETREAT_EVENT = frozenset(
    [
        "Council",
        "Board",
        "Commission",
        "Committee",
        "Staff",
        "Planning",
        "Strategic",
        "Strategy",
        "Annual",
        "Leadership",
    ]
    + [
        "City",
        "County",
        "Budget",
        "Team",
        "Department",
        "Spring",
        "Summer",
        "Fall",
        "Winter",
        "Weekend",
        "Goals",
    ]
    + ["Goal", "Training", "Executive"]
)
ORG_SUFFIX = (
    r"LLC|L\.L\.C\.|Inc\.?|Incorporated|Corp\.?|Corporation|Company|Co\.|LP|L\.P\.|LLP|Ltd\.?|Partners|Properties|"
    r"Holdings|Group|Associates|Development|Developers|Realty|Hotels?|Inn|Suites|Resorts?|Foundation|Authority|"
    r"University|College|Church|Bank|Energy|Power|Utilities|Electric|Capital|Ventures|Enterprises|Industries|"
    r"Technologies|Data Centers?|Cloud|Logistics|Construction|Engineering|Consulting"
)
# Hotel, lodging and chain names that come up in zoning and development items (feeds the place page, #3354).
BRANDS = (
    "Hampton Inn",
    "Holiday Inn",
    "Holiday Inn Express",
    "Courtyard by Marriott",
    "Marriott",
    "Hilton",
    "Hilton Garden Inn",
    "Hyatt",
    "Hyatt Place",
    "Best Western",
    "Comfort Inn",
    "Comfort Suites",
    "Fairfield Inn",
    "Residence Inn",
    "SpringHill Suites",
    "TownePlace Suites",
    "Home2 Suites",
    "Homewood Suites",
    "La Quinta",
    "Days Inn",
    "Super 8",
    "Motel 6",
    "Quality Inn",
    "Sleep Inn",
    "Candlewood Suites",
    "Embassy Suites",
    "Wyndham",
    "Radisson",
    "Sheraton",
    "Wingate",
    "Walmart",
    "Walgreens",
    "CVS",
    "Dollar General",
    "Dollar Tree",
    "Lowe's",
    "Home Depot",
    "Publix",
    "Kroger",
    "Costco",
    "Amazon",
    "Amazon Web Services",
    "AWS",
    "Google",
    "Microsoft",
    "Meta",
    "OpenAI",
    "Oracle",
    "CoreWeave",
    "xAI",
    "Anthropic",
    "Nvidia",
    "Equinix",
    "Digital Realty",
    "QTS",
    "Vantage Data Centers",
    "Applied Digital",
    "Crusoe",
    "Alabama Power",
    "Georgia Power",
    "Duke Energy",
    "Entergy",
    "TVA",
    "Tennessee Valley Authority",
    "Waffle House",
    "Starbucks",
    "McDonald's",
    "Chick-fil-A",
    "Tesla",
    "Mercedes-Benz",
    "Hyundai",
    "Honda",
    "Toyota",
    "Colossus",
    "DC Blocks",
    "Stargate",
    "Kentucky Fried Chicken",
    "KFC",
)

ROAD_RE = re.compile(
    rf"\b(?P<num>\d{{1,5}}\s+(?:[NSEW]\.?\s+)?)?(?P<name>{_CAP}(?:\s+{_CAP}){{0,3}})\s+(?P<kind>{ROAD_WORDS})\b\.?"
)
ROUTE_RE = re.compile(
    r"\b(?:(?:Interstate|Highway|Hwy\.?|U\.?S\.?|State Route|State Highway|County Road|County Rd\.?|Route|SR|CR|AL|"
    r"Alabama)\s*-?\s*\d{1,4}[A-Z]?|I-\d{1,3}|U\.?S\.?\s*\d{1,3})\b"
)
FEATURE_RE = re.compile(
    rf"\b(?P<name>{_CAP}(?:\s+{_CAP}){{0,3}})\s+(?P<kind>{FEATURE_WORDS})\b"
)
ORG_RE = re.compile(
    rf"\b(?P<name>{_CAP}(?:\s+{_CAP}){{0,4}})(?:,\s+(?=LLC|L\.L\.C|Inc|Corp|LP|L\.P|LLP|Ltd)|\s+)(?P<suffix>{ORG_SUFFIX})(?=\W|$)"
)
PROJECT_RE = re.compile(rf"\b(?:Project|Operation)\s+{_CAP}\b")
BRAND_RE = re.compile(
    r"\b(?:"
    + "|".join(re.escape(b) for b in sorted(BRANDS, key=len, reverse=True))
    + r")\b"
)
CAPS_RUN_RE = re.compile(rf"\b{_CAPS}\b")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str
    kind: str  # place | road_address | organization | project | official | person
    method: str  # gazetteer | pattern | ner
    matched_id: str | None = None
    matched_text: str | None = None
    score: float = 1.0
    priority: int = 5  # lower wins an overlap


def trim_lead(text: str, start: int) -> tuple[str, int]:
    """Drop leading sentence-start filler ("So", "The", "Um") from a capitalised run; return (text, new start)."""
    words = text.split(" ")
    while len(words) > 1 and words[0].lower().strip(",.") in LEAD_STOP:
        start += len(words[0]) + 1
        words = words[1:]
    return " ".join(words), start


def pattern_spans(text: str) -> list[Span]:
    """Road, address, feature, organization, project and brand spans found by rule in one turn's text."""
    out: list[Span] = []
    for m in ROUTE_RE.finditer(text):
        out.append(
            Span(m.start(), m.end(), m.group(0), "road_address", "pattern", priority=2)
        )
    for m in ROAD_RE.finditer(text):
        start = m.start("name")
        name, start = trim_lead(m.group("name"), start)
        words = name.split(" ")
        if not name or name.lower() in LEAD_STOP or (len(words) == 1 and len(name) < 3):
            continue
        num = m.group("num")
        s = m.start("num") if num else start
        out.append(
            Span(
                s,
                m.end(),
                text[s : m.end()].rstrip("."),
                "road_address",
                "pattern",
                priority=2,
            )
        )
    for m in FEATURE_RE.finditer(text):
        name, start = trim_lead(m.group("name"), m.start("name"))
        if name.lower() in LEAD_STOP:
            continue
        if m.group("kind") == "Retreat" and name.split()[-1] in RETREAT_EVENT:
            continue
        out.append(
            Span(start, m.end(), text[start : m.end()], "place", "pattern", priority=3)
        )
    for m in ORG_RE.finditer(text):
        name, start = trim_lead(m.group("name"), m.start("name"))
        if name.lower() in LEAD_STOP:
            continue
        out.append(
            Span(
                start,
                m.end(),
                text[start : m.end()].rstrip(","),
                "organization",
                "pattern",
                priority=3,
            )
        )
    for m in PROJECT_RE.finditer(text):
        out.append(
            Span(m.start(), m.end(), m.group(0), "project", "pattern", priority=1)
        )
    for m in BRAND_RE.finditer(text):
        out.append(
            Span(
                m.start(),
                m.end(),
                m.group(0),
                "organization",
                "gazetteer",
                matched_text=m.group(0),
                priority=2,
            )
        )
    return out
