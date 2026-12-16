"""Ordinances and resolutions listed on a government's own page, read by rules in code (#3054).

``parse_legislation_page(html, source_url)`` returns one ``LegislationAction`` per item on a list page: its type
(``ordinance`` | ``resolution``), number, title, date, status and document URL. Every value is copied from the page;
nothing is inferred or written by a model (owner, 2026-12-10: no paid model per page). It reads the common layouts:
HTML table rows, list items, and document links whose text names the item ("Ordinance No. 2026-14 - Rezoning ...").
A page with none of these gives an empty list, and the caller counts it as unread.

Rows feed ``bronze.bronze_legislation_page_action`` (PK ``jurisdiction_id``, ``action_type``, ``number``,
``source_url``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

_NUMBER = r"(?P<number>[A-Z]{0,3}-?\d{1,4}(?:[-–/.]\d{1,5}){0,2}[A-Z]?)"
ITEM_RE = re.compile(
    r"\b(?P<kind>Ordinance|Ord\.|Resolution|Res\.)\s*(?:No\.?|Number|#)?\s*" + _NUMBER + r"(?![\w/])",
    re.IGNORECASE,
)
_MONTHS = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|"
    r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
DATE_RE = re.compile(
    rf"\b(?:(?P<mdy>\d{{1,2}}/\d{{1,2}}/\d{{4}})|(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})|"
    rf"(?P<long>(?:{_MONTHS})\.?\s+\d{{1,2}},?\s+\d{{4}}))\b",
    re.IGNORECASE,
)
STATUS_RE = re.compile(
    r"\b(adopted|approved|passed|enacted|introduced|first reading|second reading|pending|tabled|failed|denied|"
    r"withdrawn|vetoed|repealed)\b",
    re.IGNORECASE,
)
_STATUS_NORMAL = {
    "adopted": "adopted",
    "approved": "adopted",
    "passed": "adopted",
    "enacted": "adopted",
    "introduced": "introduced",
    "first reading": "introduced",
    "second reading": "introduced",
    "pending": "introduced",
    "tabled": "tabled",
    "failed": "failed",
    "denied": "failed",
    "withdrawn": "withdrawn",
    "vetoed": "vetoed",
    "repealed": "repealed",
}
_DOC_EXT = re.compile(r"\.(?:pdf|docx?)(?:$|\?)", re.IGNORECASE)
MAX_TITLE = 300


@dataclass(frozen=True)
class LegislationAction:
    source_url: str
    action_type: str  # ordinance | resolution
    number: str
    title: str | None
    action_date: date | None
    status: str | None
    document_url: str | None


_MONTH_NUM = {m: i for i, m in enumerate(
    ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1
)}


def parse_date(text: str) -> date | None:
    m = DATE_RE.search(text or "")
    if not m:
        return None
    try:
        if m.group("mdy"):
            mon, day, year = (int(x) for x in m.group("mdy").split("/"))
            return date(year, mon, day)
        if m.group("iso"):
            return date.fromisoformat(m.group("iso"))
        raw = re.sub(r"\s+", " ", m.group("long").replace(",", "").replace(".", "")).strip()
        mon_name, day, year = raw.split(" ")
        return date(int(year), _MONTH_NUM[mon_name[:3].lower()], int(day))
    except (ValueError, KeyError):
        return None


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _title(text: str, item: re.Match[str]) -> str | None:
    rest = text[item.end() :]
    rest = DATE_RE.sub(" ", rest)
    rest = re.sub(r"^\W+", "", rest)
    rest = STATUS_RE.sub(" ", rest) if len(rest) < 40 else rest
    rest = re.sub(r"\(\s*\)|\[\s*\]", " ", rest)
    rest = _clean(re.sub(r"\s*[|•]\s*", " ", rest)).strip(" -–:;,")
    if not rest or len(rest) < 4:
        return None
    return rest[:MAX_TITLE]


def _document_url(node: Tag, base: str) -> str | None:
    links = [a for a in node.find_all("a", href=True) if not str(a["href"]).startswith(("mailto:", "tel:", "#"))]
    if node.name == "a" and node.get("href"):
        links.insert(0, node)
    if not links:
        return None
    docs = [a for a in links if _DOC_EXT.search(str(a["href"]))]
    return urljoin(base, str((docs or links)[0]["href"]))


def _cell_title(cells: list[str]) -> str | None:
    """The longest table cell that is more than a number, a date, a status or a link label."""
    best = ""
    for cell in cells:
        c = _clean(cell)
        bare = STATUS_RE.sub("", DATE_RE.sub("", ITEM_RE.sub("", c))).strip(" -–:;,|")
        if len(bare) < 12 or bare.lower() in {"pdf", "view", "download", "document"}:
            continue
        if len(c) > len(best):
            best = c
    return best[:MAX_TITLE] or None


def _action(
    text: str, node: Tag, source_url: str, cells: list[str] | None = None
) -> LegislationAction | None:
    text = _clean(text)
    item = ITEM_RE.search(text)
    if not item:
        return None
    kind = item.group("kind").lower()
    status = STATUS_RE.search(text)
    return LegislationAction(
        source_url=source_url,
        action_type="ordinance" if kind.startswith("ord") else "resolution",
        number=item.group("number").replace("–", "-"),
        title=_cell_title(cells) if cells else _title(text, item),
        action_date=parse_date(text),
        status=_STATUS_NORMAL[status.group(1).lower()] if status else None,
        document_url=_document_url(node, source_url),
    )


def _table_rows(soup: BeautifulSoup) -> list[tuple[str, Tag, list[str] | None]]:
    out: list[tuple[str, Tag, list[str] | None]] = []
    for tr in soup.find_all("tr"):
        cells = tr.find_all(["td", "th"])
        if not cells or all(c.name == "th" for c in cells):
            continue
        texts = [c.get_text(" ", strip=True) for c in cells]
        out.append((" | ".join(texts), tr, texts))
    return out


def parse_legislation_page(html: str, source_url: str) -> list[LegislationAction]:
    """One action per ordinance or resolution listed on the page, first appearance wins, page order kept."""
    soup = BeautifulSoup(html or "", "html.parser")
    for junk in soup(["script", "style", "nav", "header", "footer"]):
        junk.decompose()
    candidates = _table_rows(soup)
    candidates += [(li.get_text(" ", strip=True), li, None) for li in soup.find_all("li") if not li.find("li")]
    in_rows = {id(c[1]) for c in candidates}
    for a in soup.find_all("a", href=True):
        if not any(id(p) in in_rows for p in a.parents):
            candidates.append((a.get_text(" ", strip=True), a, None))

    candidates.sort(key=lambda c: (c[1].sourceline or 0, c[1].sourcepos or 0))
    seen: set[tuple[str, str]] = set()
    out: list[LegislationAction] = []
    for text, node, cells in candidates:
        act = _action(text, node, source_url, cells)
        if act is None:
            continue
        key = (act.action_type, act.number.lower())
        if key in seen:
            continue
        seen.add(key)
        out.append(act)
    return out
