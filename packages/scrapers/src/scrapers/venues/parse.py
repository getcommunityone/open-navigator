"""Read a venue calendar page (#3380): schema.org Event JSON-LD, else an ICS feed, else the listing markup."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scrapers.venues.dates import parse_time, resolve_yearless_date


@dataclass
class ParsedEvent:
    title: str
    date_text: str
    event_date: date | None
    date_inferred: bool
    subtitle: str | None = None
    gates_text: str | None = None
    show_text: str | None = None
    gates_time: time | None = None
    start_time: time | None = None
    ticket_url: str | None = None
    source_url: str | None = None
    source_event_key: str = ""


def _key(title: str, date_text: str, url: str | None) -> str:
    slug = (url or "").rstrip("/").rsplit("/", 1)[-1]
    return slug or re.sub(r"\W+", "-", f"{title}-{date_text}".lower()).strip("-")


def _walk(node):
    if isinstance(node, list):
        for x in node:
            yield from _walk(x)
    elif isinstance(node, dict):
        yield node
        for v in node.values():
            if isinstance(v, (list, dict)):
                yield from _walk(v)


def parse_jsonld_events(html: str, base_url: str) -> list[ParsedEvent]:
    """schema.org Event (and subtypes such as MusicEvent) with a start date. A Venue block alone yields nothing."""
    out: list[ParsedEvent] = []
    for tag in BeautifulSoup(html, "html.parser").find_all(
        "script", type="application/ld+json"
    ):
        try:
            data = json.loads(tag.string or "")
        except ValueError:
            continue
        for node in _walk(data):
            types = node.get("@type")
            types = types if isinstance(types, list) else [types]
            if not any(
                isinstance(t, str) and t.endswith("Event") for t in types
            ) or not node.get("startDate"):
                continue
            start = str(node["startDate"])
            has_time = "T" in start
            try:
                dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            except ValueError:
                continue
            offers = node.get("offers")
            offers = offers[0] if isinstance(offers, list) and offers else offers
            ticket = offers.get("url") if isinstance(offers, dict) else None
            url = urljoin(base_url, node["url"]) if node.get("url") else None
            title = str(node.get("name") or "").strip()
            out.append(
                ParsedEvent(
                    title=title,
                    date_text=start,
                    event_date=dt.date(),
                    date_inferred=False,
                    start_time=dt.time() if has_time else None,
                    ticket_url=ticket,
                    source_url=url,
                    source_event_key=_key(title, start, url),
                )
            )
    return out


def parse_ics(text: str, base_url: str) -> list[ParsedEvent]:
    """Minimal VEVENT reader (folded lines, DTSTART date or date-time, SUMMARY, URL)."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    out: list[ParsedEvent] = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.DOTALL):
        props = {}
        for line in block.splitlines():
            if ":" in line:
                name, _, val = line.partition(":")
                props.setdefault(name.split(";")[0].upper(), val.strip())
        raw = props.get("DTSTART", "")
        m = re.match(r"(\d{4})(\d{2})(\d{2})(?:T(\d{2})(\d{2}))?", raw)
        if not m or not props.get("SUMMARY"):
            continue
        d = date(int(m[1]), int(m[2]), int(m[3]))
        t = time(int(m[4]), int(m[5])) if m[4] else None
        url = urljoin(base_url, props["URL"]) if props.get("URL") else None
        title = props["SUMMARY"].replace("\\,", ",")
        out.append(
            ParsedEvent(
                title=title,
                date_text=raw,
                event_date=d,
                date_inferred=False,
                start_time=t,
                source_url=url,
                source_event_key=_key(title, raw, url or props.get("UID")),
            )
        )
    return out


def find_ics_link(html: str, base_url: str) -> str | None:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["link", "a"], href=True):
        if tag["href"].split("?")[0].endswith(".ics") or "text/calendar" in (
            tag.get("type") or ""
        ):
            return urljoin(base_url, tag["href"])
    return None


def parse_show_rows(html: str, base_url: str, fetched_on: date) -> list[ParsedEvent]:
    """The ``<article class="show-row">`` listing (Mercedes-Benz Amphitheater): date without a year, Gates/Show times."""
    out: list[ParsedEvent] = []
    for art in BeautifulSoup(html, "html.parser").select("article.show-row"):
        h2 = art.find("h2")
        main = art.select_one("a.show-row-main")
        if not h2 or not main:
            continue
        spans = main.find_all("span")
        date_text = spans[0].get_text(" ", strip=True) if spans else ""
        sub = main.find("p")
        subtitle = sub.get_text(" ", strip=True) if sub else ""
        gates = show = None
        for s in art.select(".show-row-time span"):
            txt = re.sub(r"\s+", " ", s.get_text(" ", strip=True))
            if txt.lower().startswith("gates"):
                gates = txt
            elif txt.lower().startswith("show"):
                show = txt
        ticket = next(
            (a["href"] for a in art.find_all("a", href=True) if a is not main), None
        )
        resolved = resolve_yearless_date(date_text, fetched_on)
        url = urljoin(base_url, main["href"])
        title = h2.get_text(" ", strip=True)
        out.append(
            ParsedEvent(
                title=title,
                date_text=date_text,
                subtitle=subtitle or None,
                event_date=resolved[0] if resolved else None,
                date_inferred=bool(resolved),
                gates_text=gates,
                show_text=show,
                gates_time=parse_time(gates),
                start_time=parse_time(show),
                ticket_url=ticket,
                source_url=url,
                source_event_key=_key(title, date_text, url),
            )
        )
    return out
