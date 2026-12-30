"""Per-record search meta and sitemaps for the detail pages (#2206).

A meeting, committee, decision or bill page used to send the site's default title in its first HTML response, so
Google saw about 137k pages with one title, and none of them was in a sitemap. This module gives each one:

- ``detail_meta(path)``: its own ``<title>``, description, canonical and fallback body text (``RouteMeta``), read from
  the ``public`` tables the page's own API reads. Cached, with a short timeout: a slow or down warehouse falls back
  to the default meta and never holds the page.
- ``sitemap_sections()`` / ``sitemap_chunk(kind, n)``: ``/sitemap-<kind>-<n>.xml`` files of at most 50,000 URLs with
  a real ``lastmod`` where the table has a date.

Every value comes from a warehouse row. A value that's missing is left out of the title, never filled in. The words of a
record go through the same privacy filter as the API's answers before a page is built from them (``private_row``, #5547):
a private name is "First L." and a home address "(address removed)" in the title, description and body text too. A record
that doesn't exist, and a meeting whose title marks a student event (AGENTS.md, "Minors and students"), gets
``noindex`` and stays out of the sitemap. Person pages are in no sitemap, and a person page is indexed only when the
person is a public official on the record, a row in ``public.person_government`` (``person_meta``, #2224); anyone else,
or a role that can't be read, gets ``noindex``: private residents are never indexed.
"""

from __future__ import annotations

import asyncio
import re
import time
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from urllib.parse import quote

from loguru import logger

from api.headline import HEADLINE_COLS, headline_join
from api.home_words import read_homes
from api.privacy_redaction import SNIPPET_FIELDS, ensure_officials, officials_loaded, redact_response
from api.routes.community_sites import ELIGIBLE_WHERE, eligibility
from api.seo import (
    DEFAULT_DESCRIPTION,
    DEFAULT_TITLE,
    SITE_NAME,
    SITEMAP_MAX_URLS,
    STATE_NAMES,
    Breadcrumb,
    RouteMeta,
    SitemapUrl,
    _attr,
    page_title,
    site_url,
)
from api.student_events import not_student_event
from core_lib.privacy.home_area import address_in_words, without_names
from core_lib.privacy.names import ADDRESS_MASK

DETAIL_TIMEOUT_S = 1.5
DETAIL_TTL_S = 3600.0
DETAIL_CACHE_MAX = 4096
# After this many failed lookups in a row, skip the warehouse for DETAIL_RETRY_S, so pages never queue behind a dead
# connection. One slow query alone doesn't pause the others.
DETAIL_FAILS_BEFORE_PAUSE = 3
DETAIL_RETRY_S = 30.0
# A missing record is remembered for less time than a found one, so a newly loaded record shows up soon.
DETAIL_MISSING_TTL_S = 600.0
SITEMAP_TTL_S = 3600.0
SITEMAP_TIMEOUT_S = 20.0
DESCRIPTION_MAX = 160
MAX_LIST_ITEMS = 8

# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def as_date(v: Any) -> date | None:
    """A ``date`` from a date, datetime or ``YYYY-MM-DD…`` string; None for anything else."""
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v.strip())
        if m:
            try:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                return None
    return None


def human_date(v: Any) -> str | None:
    """``"Oct 13, 2026"``, or None when there's no real date."""
    d = as_date(v)
    return f"{_MONTHS[d.month - 1]} {d.day}, {d.year}" if d else None


def clean(text: Any) -> str:
    """One line of plain text: markdown marks and runs of whitespace removed."""
    if not isinstance(text, str):
        return ""
    t = re.sub(r"[*`#]+", "", text)
    t = re.sub(
        r"(?m)^\s*>\s?", "", t
    )  # blockquote marks only; a ">" inside a sentence stays
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def clip(text: str, limit: int = DESCRIPTION_MAX) -> str:
    """``text`` cut at a word boundary to at most ``limit`` characters, with an ellipsis when cut."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:.—-")
    return f"{cut}…"


def place_label(row: Mapping[str, Any], full_state: bool = False) -> str:
    """``"Tuscaloosa, AL"`` (or ``"Tuscaloosa, Alabama"``): the record's place and state, whichever are known."""
    place = clean(row.get("jurisdiction_name")) or clean(row.get("city"))
    code = (row.get("state_code") or "").strip().upper()
    state = clean(row.get("state")) or STATE_NAMES.get(code, "")
    st = (state or code) if full_state else (code or state)
    if place and st and st.lower() not in place.lower():
        return f"{place}, {st}"
    return place or st


def _join(*parts: str | None, sep: str = " — ") -> str:
    return sep.join(p for p in parts if p)


def _li_links(items: Sequence[tuple[str | None, str]]) -> str:
    out = []
    for href, label in items:
        if not label:
            continue
        out.append(
            f'<li><a href="{_attr(href)}">{_attr(label)}</a></li>'
            if href
            else f"<li>{_attr(label)}</li>"
        )
    return "".join(out)


def _section(title: str, items: Sequence[tuple[str | None, str]]) -> str:
    lis = _li_links(items)
    return f"<h2>{_attr(title)}</h2><ul>{lis}</ul>" if lis else ""


def _id_path(prefix: str, rid: Any) -> str:
    return f"/{prefix}/{quote(str(rid), safe='')}"


# ---------------------------------------------------------------------------
# Builders: one warehouse row in, one RouteMeta out (pure, tested without a database)
# ---------------------------------------------------------------------------


def not_found_meta(path: str) -> RouteMeta:
    return RouteMeta(
        page_title("Not found"), "", f"{site_url()}{path}", robots="noindex, follow"
    )


def meeting_event_jsonld(row: Mapping[str, Any], url: str) -> dict[str, Any] | None:
    """schema.org ``Event`` for a meeting page (#2217), built only from the warehouse row. A value the row lacks is left
    out; with no meeting date there is no ``startDate``, which an Event needs, so no block at all. A student event
    (``is_public_meeting`` false) gets none either. ``eventAttendanceMode`` is left out: no warehouse column says
    whether a meeting was held in person, online or both, and a recording doesn't tell."""
    start = as_date(row.get("meeting_date"))
    if start is None or not row.get("is_public_meeting", True):
        return None
    body = clean(row.get("body_name"))
    event: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": f"{body} meeting" if body else "Public meeting",
        "startDate": start.isoformat(),
        "url": url,
    }
    place = clean(row.get("jurisdiction_name")) or clean(row.get("city"))
    code = (row.get("state_code") or "").strip().upper()
    state = clean(row.get("state")) or STATE_NAMES.get(code, "")
    if place or code or state:
        address: dict[str, Any] = {"@type": "PostalAddress"}
        if place:
            address["addressLocality"] = place
        if code or state:
            address["addressRegion"] = code or state
        address["addressCountry"] = "US"
        event["location"] = {
            "@type": "Place",
            "name": place_label(row, full_state=True),
            "address": address,
        }
    if body:
        organizer: dict[str, Any] = {"@type": "GovernmentOrganization", "name": body}
        body_id = row.get("governing_body_id")
        if body_id:
            organizer["url"] = f"{site_url()}{_id_path('bodies', body_id)}"
        event["organizer"] = organizer
    return event


def meeting_meta(row: Mapping[str, Any]) -> RouteMeta:
    base = site_url()
    path = _id_path("meetings", row["event_meeting_id"])
    body = clean(row.get("body_name"))
    where = place_label(row)
    when = human_date(row.get("meeting_date"))
    name = f"{body} meeting" if body else "Meeting"
    tail = _join(where, when, sep=" · ")
    title = page_title(_join(name, tail))
    summary = (
        clean(row.get("headline_summary"))
        or clean(row.get("meeting_summary"))
        or clean(row.get("agenda_summary"))
    )
    headline = clean(row.get("headline_title"))
    decisions = [clean(h) for h in (row.get("decision_headlines") or []) if clean(h)][
        :MAX_LIST_ITEMS
    ]
    if summary:
        description = clip(summary)
    elif decisions:
        description = clip(
            f"{_join(name, where, sep=', ')} decided: " + "; ".join(decisions) + "."
        )
    else:
        description = clip(
            _join(
                f"{name} in {where}" if where else name,
                f"on {when}" if when else None,
                sep=" ",
            )
            + "."
        )
    extra = ""
    if headline:
        extra += f"<p><strong>{_attr(headline)}</strong></p>"
    if summary and clip(summary) != summary:
        extra += f"<p>{_attr(summary)}</p>"
    extra += _section("Decisions", [(None, d) for d in decisions])
    body_id = row.get("governing_body_id")
    links: list[tuple[str | None, str]] = []
    if body_id and body:
        links.append((_id_path("bodies", body_id), f"{body}: all meetings"))
    extra += _section("More from this place", links)
    crumbs = [Breadcrumb(SITE_NAME, f"{base}/")]
    if body_id and body:
        crumbs.append(
            Breadcrumb(
                _join(body, where, sep=", "), f"{base}{_id_path('bodies', body_id)}"
            )
        )
    crumbs.append(Breadcrumb(_join(name, when, sep=", "), f"{base}{path}"))
    robots = (
        "index, follow" if row.get("is_public_meeting", True) else "noindex, follow"
    )
    event = meeting_event_jsonld(row, f"{base}{path}")
    return RouteMeta(
        title,
        description,
        f"{base}{path}",
        robots=robots,
        breadcrumbs=crumbs,
        body_html_extra=extra,
        jsonld=[event] if event else [],
    )


def body_meta(
    row: Mapping[str, Any], meetings: Sequence[Mapping[str, Any]] = ()
) -> RouteMeta:
    base = site_url()
    path = _id_path("bodies", row["governing_body_id"])
    body = clean(row.get("body_name")) or "Governing body"
    where = place_label(row, full_state=True)
    title = page_title(_join(body, where))
    n = int(row.get("meeting_count") or 0)
    first, last = (
        as_date(row.get("first_meeting_date")),
        as_date(row.get("last_meeting_date")),
    )
    facts = []
    if n:
        span = f" since {_MONTHS[first.month - 1]} {first.year}" if first else ""
        facts.append(f"{n:,} meeting{'s' if n != 1 else ''} on record{span}")
    if last:
        facts.append(f"most recent {human_date(last)}")
    lead = f"Meetings, members and decisions of the {body}" + (
        f" in {where}" if where else ""
    )
    description = clip(lead + (": " + ", ".join(facts) if facts else "") + ".")
    items = []
    for m in list(meetings)[:MAX_LIST_ITEMS]:
        label = _join(
            clean(m.get("meeting_title")) or f"{body} meeting",
            human_date(m.get("meeting_date")),
            sep=", ",
        )
        mid = m.get("event_meeting_id")
        items.append((_id_path("meetings", mid) if mid else None, label))
    extra = _section("Recent meetings", items)
    crumbs = [
        Breadcrumb(SITE_NAME, f"{base}/"),
        Breadcrumb(_join(body, where, sep=", "), f"{base}{path}"),
    ]
    return RouteMeta(
        title, description, f"{base}{path}", breadcrumbs=crumbs, body_html_extra=extra
    )


def _meeting_link(row: Mapping[str, Any]) -> list[tuple[str | None, str]]:
    mid = row.get("event_meeting_id")
    label = _join(
        clean(row.get("meeting_name")) or "The meeting",
        human_date(row.get("meeting_date")),
        sep=", ",
    )
    return [(_id_path("meetings", mid), label)] if mid else []


def decision_meta(row: Mapping[str, Any]) -> RouteMeta:
    base = site_url()
    path = _id_path("decisions", row["event_decision_id"])
    headline = clean(row.get("headline")) or "Decision"
    where = place_label(row)
    title = page_title(_join(headline, where))
    statement = clean(row.get("decision_statement"))
    when = human_date(row.get("meeting_date"))
    description = (
        clip(statement)
        if statement
        else clip(_join(headline, where, when, sep=", ") + ".")
    )
    extra = ""
    if statement and clip(statement) != statement:
        extra += f"<p>{_attr(statement)}</p>"
    facts = (
        [(None, f"Outcome: {clean(row.get('outcome'))}")]
        if clean(row.get("outcome"))
        else []
    )
    if clean(row.get("primary_theme")):
        facts.append((None, f"Topic: {clean(row.get('primary_theme'))}"))
    extra += _section("About this decision", facts)
    extra += _section("Where it was decided", _meeting_link(row))
    crumbs = [Breadcrumb(SITE_NAME, f"{base}/"), Breadcrumb(headline, f"{base}{path}")]
    robots = (
        "noindex, follow" if row.get("is_public_meeting") is False else "index, follow"
    )
    return RouteMeta(
        title,
        description,
        f"{base}{path}",
        robots=robots,
        breadcrumbs=crumbs,
        body_html_extra=extra,
    )


def bill_meta(row: Mapping[str, Any]) -> RouteMeta:
    base = site_url()
    path = _id_path("bills", row["event_bill_id"])
    number, name = clean(row.get("official_number")), clean(row.get("title"))
    head = _join(number, name, sep=": ") or "Legislation"
    where = place_label(row)
    title = page_title(_join(head, where))
    when = human_date(row.get("meeting_date"))
    meeting = clean(row.get("meeting_name"))
    said = f"discussed at the {meeting}" if meeting else "discussed at a public meeting"
    description = clip(
        _join(
            head,
            _join(
                f"{said} in {where}" if where else said,
                f"on {when}" if when else None,
                sep=" ",
            ),
            sep=", ",
        )
        + "."
    )
    facts = (
        [(None, f"Status: {clean(row.get('status'))}")]
        if clean(row.get("status"))
        else []
    )
    if clean(row.get("leg_type")):
        facts.append((None, f"Type: {clean(row.get('leg_type'))}"))
    extra = _section("About this legislation", facts) + _section(
        "Where it came up", _meeting_link(row)
    )
    crumbs = [Breadcrumb(SITE_NAME, f"{base}/"), Breadcrumb(head, f"{base}{path}")]
    robots = (
        "noindex, follow" if row.get("is_public_meeting") is False else "index, follow"
    )
    return RouteMeta(
        title,
        description,
        f"{base}{path}",
        robots=robots,
        breadcrumbs=crumbs,
        body_html_extra=extra,
    )


def person_meta(path: str, official: Mapping[str, Any] | None) -> RouteMeta:
    """A person page's meta (#2224): ``index`` only for a public official on the record (``official`` is their
    ``person_government`` row); a private resident or an unknown person gets ``noindex``. The title stays the site
    default, as before."""
    robots = "index, follow" if official else "noindex, follow"
    return RouteMeta(
        DEFAULT_TITLE, DEFAULT_DESCRIPTION, f"{site_url()}{path}", robots=robots
    )


# ---------------------------------------------------------------------------
# Warehouse lookups (the same public tables the detail endpoints read)
# ---------------------------------------------------------------------------

_MEETING_DATE = (
    "CASE WHEN COALESCE(NULLIF(em.event_date, ''), NULLIF(em.meeting_date, '')) ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' "
    "THEN COALESCE(NULLIF(em.event_date, ''), NULLIF(em.meeting_date, '')) END"
)


def public_video_sql(video_expr: str) -> str:
    """SQL: true unless a recording with this ``video_id`` has a title that marks a student event (#2021). Matched on
    ``meeting_body.video_id``, which is indexed (``event_meeting_id`` there is not). A null video is public."""
    return (
        f"NOT EXISTS (SELECT 1 FROM meeting_body sx WHERE sx.video_id = {video_expr} "
        f"AND NOT ({not_student_event('sx', 'meeting_title')}))"
    )


_PUBLIC_MEETING = public_video_sql("em.video_id")
# For a decision or bill: false when the meeting it came from is a student event.
_PUBLIC_SOURCE = (
    "NOT EXISTS (SELECT 1 FROM event_meeting em JOIN meeting_body sx ON sx.video_id = em.video_id "
    "WHERE em.c1_event_id = {alias}.c1_event_id "
    f"AND NOT ({not_student_event('sx', 'meeting_title')}))"
)

MEETING_SQL = f"""
    SELECT em.event_meeting_id, em.body_name, em.jurisdiction_name, em.city, em.state, em.state_code,
           {_MEETING_DATE} AS meeting_date, em.meeting_summary, em.agenda_summary,
           {HEADLINE_COLS},
           (SELECT mb.governing_body_id FROM meeting_body mb
             WHERE mb.video_id = em.video_id AND mb.governing_body_id IS NOT NULL
             LIMIT 1) AS governing_body_id,
           (SELECT array_agg(ARRAY[h, s, i] ORDER BY h) FROM (
               SELECT d.headline AS h, COALESCE(string_agg(DISTINCT d.decision_statement, ' '), '') AS s,
                      CASE WHEN count(DISTINCT d.event_decision_id) = 1 THEN min(d.event_decision_id) ELSE '' END AS i
                 FROM event_decision d
                WHERE d.c1_event_id = em.c1_event_id AND d.headline IS NOT NULL
                GROUP BY d.headline
                LIMIT {MAX_LIST_ITEMS}) hs) AS decision_pairs,
           {_PUBLIC_MEETING} AS is_public_meeting
    FROM event_meeting em
    {headline_join("em.video_id")}
    WHERE em.event_meeting_id = $1
"""

BODY_SQL = """
    SELECT g.governing_body_id, g.body_name, g.meeting_count, g.first_meeting_date, g.last_meeting_date,
           j.name AS jurisdiction_name, j.state_code, j.state_name AS state
    FROM governing_body g
    JOIN jurisdictions j ON j.jurisdiction_id = g.jurisdiction_id
    WHERE g.governing_body_id = $1
"""

BODY_MEETINGS_SQL = f"""
    SELECT meeting_title, meeting_date, event_meeting_id
    FROM meeting_body
    WHERE governing_body_id = $1 AND {not_student_event("meeting_body", "meeting_title")}
    ORDER BY meeting_date DESC NULLS LAST, meeting_body_id
    LIMIT {MAX_LIST_ITEMS}
"""

DECISION_SQL = f"""
    SELECT d.event_decision_id, d.headline, d.decision_statement, d.outcome, d.primary_theme,
           d.jurisdiction_name, d.city, d.state, d.state_code,
           em.event_meeting_id, em.body_name AS meeting_name, {_MEETING_DATE} AS meeting_date,
           {_PUBLIC_MEETING} AS is_public_meeting
    FROM event_decision d
    LEFT JOIN event_meeting em ON em.c1_event_id = d.c1_event_id
    WHERE d.event_decision_id = $1
    LIMIT 1
"""

BILL_SQL = f"""
    SELECT b.event_bill_id, b.official_number, b.title, b.leg_type, b.status,
           b.jurisdiction_name, b.city, b.state, b.state_code,
           em.event_meeting_id, em.body_name AS meeting_name, {_MEETING_DATE} AS meeting_date,
           {_PUBLIC_MEETING} AS is_public_meeting
    FROM event_bill b
    LEFT JOIN event_meeting em ON em.c1_event_id = b.c1_event_id
    WHERE b.event_bill_id = $1
    LIMIT 1
"""

# A hosted community page (#2754, #3913) reads the place from public.jurisdictions, the same row and eligibility rule
# as GET /api/community-sites/{id}. The id here is the jurisdiction_id the sitemap lists.
COMMUNITY_SQL = """
    SELECT j.jurisdiction_id, j.name, j.display_name, j.state_code, j.state, j.jurisdiction_category,
           j.is_government, j.website_url, j.governing_basis
    FROM jurisdictions j
    WHERE j.jurisdiction_id = $1
    LIMIT 1
"""

# The person page's own lookup (api/routes/people.py): an elected or appointed official is a person_government row,
# keyed by the OCD membership id. On the public schema that's the only person table, so no row means not an official.
PERSON_ROLE_SQL = """
    SELECT o.person_id, o.title
    FROM person_government o
    WHERE o.person_id = $1
"""

_PERSON_ID = re.compile(r"/person/(.{1,300})", re.DOTALL)


def parse_person(path: str) -> str | None:
    """The person id of ``/person/<id>`` (the id may hold slashes: ``ocd-membership/<uuid>``); None otherwise."""
    m = _PERSON_ID.fullmatch(path)
    return m.group(1) if m else None


# (prefix, id pattern). Meeting ids are integers (``/api/meeting/{event_meeting_id}``); the rest are text keys.
_DETAIL_ROUTES = {
    "meetings": re.compile(r"[1-9][0-9]{0,17}"),
    "bodies": re.compile(r"[^/]{1,200}"),
    "decisions": re.compile(r"[^/]{1,200}"),
    "bills": re.compile(r"[^/]{1,200}"),
    "community": re.compile(r"[^/]{1,200}"),
}


def parse_detail(path: str) -> tuple[str, str] | None:
    """``("meetings", "123")`` for ``/meetings/123``; None for any path that isn't a detail page this module serves."""
    m = re.fullmatch(r"/([a-z]+)/([^/]+)", path)
    if not m or m.group(1) not in _DETAIL_ROUTES:
        return None
    kind, rid = m.group(1), m.group(2)
    return (kind, rid) if _DETAIL_ROUTES[kind].fullmatch(rid) else None


def is_detail_path(path: str) -> bool:
    """True for a page ``detail_meta`` reads its own record for (a meeting, committee, decision, bill, hosted community page or person)."""
    return parse_detail(path) is not None or parse_person(path) is not None


def community_meta(row: Mapping[str, Any]) -> RouteMeta:
    """A hosted community page's meta (#3913). It always says "a CommunityOne page about [place]" and never presents
    itself as the place's own or official site. A place that isn't eligible for a hosted page (it has a website, or it
    isn't a Census place or a real town or township government) gets ``noindex``, as it is in no sitemap either."""
    base = site_url()
    path = _id_path("community", row["jurisdiction_id"])
    name = clean(row.get("display_name")) or clean(row.get("name"))
    place = place_label(
        {"jurisdiction_name": name, "state_code": row.get("state_code"), "state": row.get("state")},
        full_state=True,
    )
    eligible, _ = eligibility(
        row.get("jurisdiction_category"),
        row.get("is_government"),
        row.get("website_url"),
        row.get("governing_basis"),
    )
    heading = f"A CommunityOne page about {place}" if place else "A CommunityOne community page"
    description = clip(
        f"{heading}: local government, meetings and officials, from public records. Not a government website."
    )
    crumbs = [Breadcrumb(SITE_NAME, f"{base}/"), Breadcrumb(heading, f"{base}{path}")]
    return RouteMeta(
        page_title(heading),
        description,
        f"{base}{path}",
        robots="index, follow" if eligible else "noindex, follow",
        breadcrumbs=crumbs,
    )


# The row fields a page's text is built from that hold a record's own words. A few legislation numbers are a street address.
PRIVATE_FIELDS = SNIPPET_FIELDS | {"outcome", "official_number"}
# A committee's name and a meeting's title. A few are really a video's title, with a resident's name in it.
LABEL_FIELDS = ("body_name", "meeting_name", "meeting_title")


async def private_row(row: Mapping[str, Any]) -> dict[str, Any]:
    """``row`` with its record's words as the API serves them (#5547): private names shortened, home addresses removed and
    said in words (#5560), with the officials of the row's own place kept.

    The words are filtered as one object, so an address one of them hides goes from all of them (#5543): a meeting's
    summary and each of its ``decision_pairs`` (headline, sentence and decision id), which become its ``decision_headlines``.

    A committee's name or a meeting's title that the filter would change is left out, and the page says "Governing body" or
    "Meeting" with the date instead. It is a label, not a sentence: with words taken out it would only read wrong."""
    out = dict(row)
    pairs = out.pop("decision_pairs", None) or []
    has_pairs = "decision_pairs" in row
    words = {k: out[k] for k in (*PRIVATE_FIELDS, *LABEL_FIELDS) if isinstance(out.get(k), str)}
    decision = {"": str(out.get("event_decision_id") or "")}  # whose home each text may name; "" is the row's own
    for n, (headline, sentence, *decision_id) in enumerate(pairs):
        words[f"headline {n}"], words[f"sentence {n}"] = headline, sentence
        decision[f"headline {n}"] = decision_id[0] if decision_id else ""
    place = {k: out.get(k) for k in ("state_code", "jurisdiction_type", "meeting_title")}
    place["body_name"] = out.get("body_name") or out.get("meeting_name")  # a school board's: every private name goes
    place["jurisdiction_name"] = out.get("jurisdiction_name") or out.get("city")
    # deep_fields: every string under "words" is filtered, whatever its key, and compared with the others.
    served = (await redact_response({**place, "words": words}, frozenset(), deep_fields=frozenset({"words"})))["words"]
    for k in LABEL_FIELDS:
        if k in served and served[k] != row[k]:
            served[k] = None
    hidden = {k: decision.get(k, decision[""]) for k, v in served.items() if v and ADDRESS_MASK in v}
    homes = (await read_homes(ids) if (ids := {i for i in hidden.values() if i}) else {}) or {}
    for k, v in served.items():
        home = homes.get(decision.get(k.replace("sentence", "headline"), decision[""]))
        if v and k not in LABEL_FIELDS:  # where one text gives the area, no text of that decision names a private person
            served[k] = address_in_words(without_names(v) if home and home.area else v, home)
    out.update({k: v for k, v in served.items() if k in row})
    if has_pairs:
        out["decision_headlines"] = [served[f"headline {n}"] for n in range(len(pairs))]
    return out


_officials_load: asyncio.Task[None] | None = None


async def _officials_ready() -> bool:
    """Whether the load of the officials the filter keeps is over. Only the first load takes time (later ones run in the background),
    and it can outlast a page's short wait: that page keeps the default text and the load goes on for the next one."""
    global _officials_load
    if _officials_load is None or _officials_load.done() or _officials_load.get_loop() is not asyncio.get_running_loop():
        _officials_load = asyncio.create_task(ensure_officials())
    try:
        await asyncio.wait_for(asyncio.shield(_officials_load), timeout=DETAIL_TIMEOUT_S)
    except TimeoutError:
        return False
    return True


async def _fetch_detail(kind: str, rid: str, path: str) -> RouteMeta:
    from api.routes.search_postgres import get_db_pool

    pool = await get_db_pool()
    async with pool.acquire() as conn:
        if kind == "person":
            return person_meta(path, await conn.fetchrow(PERSON_ROLE_SQL, rid))
        if kind == "meetings":
            row = await conn.fetchrow(MEETING_SQL, int(rid))
            return meeting_meta(await private_row(row)) if row else not_found_meta(path)
        if kind == "bodies":
            row = await conn.fetchrow(BODY_SQL, rid)
            if not row:
                return not_found_meta(path)
            place = {k: row[k] for k in ("state_code", "jurisdiction_name", "body_name")}
            meetings = [await private_row({**place, **dict(r)}) for r in await conn.fetch(BODY_MEETINGS_SQL, rid)]
            return body_meta(await private_row(row), meetings)
        if kind == "community":
            row = await conn.fetchrow(COMMUNITY_SQL, rid)
            return community_meta(dict(row)) if row else not_found_meta(path)
        if kind == "decisions":
            row = await conn.fetchrow(DECISION_SQL, rid)
            return decision_meta(await private_row(row)) if row else not_found_meta(path)
        row = await conn.fetchrow(BILL_SQL, rid)
        return bill_meta(await private_row(row)) if row else not_found_meta(path)


_detail_cache: OrderedDict[str, tuple[float, RouteMeta]] = OrderedDict()
_detail_state: dict[str, float] = {"retry_at": 0.0, "fails": 0}


async def detail_meta(path: str) -> RouteMeta | None:
    """This detail page's own meta, or None when the path isn't a detail page or the warehouse didn't answer in time
    (the caller then keeps the default meta). Answers are cached for an hour (a missing record for ten minutes);
    several failures in a row pause lookups briefly."""
    parsed = parse_detail(path)
    if parsed is None:
        person_id = parse_person(path)
        if person_id is None:
            return None
        parsed = ("person", person_id)
    now = time.monotonic()
    hit = _detail_cache.get(path)
    ttl = (
        DETAIL_MISSING_TTL_S
        if hit and hit[1].title == page_title("Not found")
        else DETAIL_TTL_S
    )
    if hit and now - hit[0] < ttl:
        _detail_cache.move_to_end(path)
        return hit[1]
    if now < _detail_state["retry_at"]:
        return None
    filtered = parsed[0] in ("meetings", "bodies", "decisions", "bills")
    if filtered and not await _officials_ready():
        return None  # the list is still loading: the warehouse hasn't failed, so nothing is paused
    try:
        meta = await asyncio.wait_for(
            _fetch_detail(*parsed, path), timeout=DETAIL_TIMEOUT_S
        )
    except Exception as exc:  # noqa: BLE001 - a page never fails for its meta
        logger.warning(
            "SEO: detail meta unavailable for {} ({}); serving the default", path, exc
        )
        _detail_state["fails"] += 1
        if _detail_state["fails"] >= DETAIL_FAILS_BEFORE_PAUSE:
            _detail_state["retry_at"] = time.monotonic() + DETAIL_RETRY_S
            _detail_state["fails"] = 0
        return None
    _detail_state["fails"] = 0
    if filtered and not officials_loaded():
        meta.provisional = True  # the load failed: the next visit builds the page again
        return meta
    _detail_cache[path] = (time.monotonic(), meta)
    while len(_detail_cache) > DETAIL_CACHE_MAX:
        _detail_cache.popitem(last=False)
    return meta


# ---------------------------------------------------------------------------
# Detail sitemaps: /sitemap-<kind>-<n>.xml
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SitemapKind:
    kind: str
    prefix: str  # the app's route prefix
    base_sql: str  # one row per listed page: (id, lastmod)


SITEMAP_KINDS: dict[str, SitemapKind] = {
    "meetings": SitemapKind(
        "meetings",
        "meetings",
        f"SELECT em.event_meeting_id AS id, {_MEETING_DATE} AS lastmod FROM event_meeting em WHERE {_PUBLIC_MEETING}",
    ),
    "bodies": SitemapKind(
        "bodies",
        "bodies",
        "SELECT governing_body_id AS id, last_meeting_date AS lastmod FROM governing_body WHERE meeting_count > 0",
    ),
    "decisions": SitemapKind(
        "decisions",
        "decisions",
        "SELECT d.event_decision_id AS id, d.extracted_at AS lastmod FROM event_decision d "
        f"WHERE {_PUBLIC_SOURCE.format(alias='d')}",
    ),
    "bills": SitemapKind(
        "bills",
        "bills",
        "SELECT b.event_bill_id AS id, b.extracted_at AS lastmod FROM event_bill b "
        f"WHERE {_PUBLIC_SOURCE.format(alias='b')}",
    ),
    # Hosted community pages (#3913): only places GET /api/community-sites/{id} answers as eligible. No lastmod: the
    # page is assembled from several tables and jurisdictions has no reliable change date.
    "community": SitemapKind(
        "community",
        "community",
        f"SELECT j.jurisdiction_id AS id, NULL::date AS lastmod FROM jurisdictions j WHERE {ELIGIBLE_WHERE}",
    ),
}


def starts_sql(k: SitemapKind) -> str:
    """The first id of each 50,000-row file, in id order: one sort an hour instead of a deep OFFSET per file."""
    return (
        f"SELECT id FROM (SELECT id, row_number() OVER (ORDER BY id) AS rn FROM ({k.base_sql}) b) x "
        f"WHERE (rn - 1) % {SITEMAP_MAX_URLS} = 0 ORDER BY id"
    )


def chunk_sql(k: SitemapKind, last: bool) -> str:
    """One file's rows: ids from its start ($1) up to the next file's start ($2), unless it's the last file."""
    upper = "" if last else " AND id < $2"
    return f"SELECT id, lastmod FROM ({k.base_sql}) b WHERE id >= $1{upper} ORDER BY id LIMIT {SITEMAP_MAX_URLS}"


_sitemap_cache: dict[Any, tuple[float, Any]] = {}
# One lock per key, so requests that miss at the same moment run the query once and the rest wait for it (#3541).
_sitemap_locks: dict[Any, asyncio.Lock] = {}


def sitemap_file_path(kind: str, n: int) -> str:
    return f"/sitemap-{kind}-{n}.xml"


def chunk_urls(kind: str, rows: Sequence[Mapping[str, Any]]) -> list[SitemapUrl]:
    base = site_url()
    prefix = SITEMAP_KINDS[kind].prefix
    return [
        SitemapUrl(f"{base}{_id_path(prefix, r['id'])}", as_date(r.get("lastmod")))
        for r in rows
        if r.get("id")
    ]


def _fresh(key: Any) -> tuple[float, Any] | None:
    hit = _sitemap_cache.get(key)
    return hit if hit and time.monotonic() - hit[0] < SITEMAP_TTL_S else None


async def _cached(key: Any, make: Any) -> Any:
    """``make()``'s value for ``key``, kept for ``SITEMAP_TTL_S``. A miss refills under the key's lock, so concurrent
    misses run ``make()`` once; a failed refill stores nothing and the next waiter tries again."""
    if hit := _fresh(key):
        return hit[1]
    async with _sitemap_locks.setdefault(key, asyncio.Lock()):
        if hit := _fresh(key):  # another request filled it while this one waited
            return hit[1]
        value = await asyncio.wait_for(make(), timeout=SITEMAP_TIMEOUT_S)
        _sitemap_cache[key] = (time.monotonic(), value)
        return value


async def _chunk_starts() -> dict[str, list[Any]]:
    """Each kind's file start ids, cached for an hour. A kind whose table can't be read right now is left out."""
    from api.routes.search_postgres import get_db_pool

    async def load() -> dict[str, list[Any]]:
        pool = await get_db_pool()
        out: dict[str, list[Any]] = {}
        async with pool.acquire() as conn:
            for k in SITEMAP_KINDS.values():
                try:
                    out[k.kind] = [r["id"] for r in await conn.fetch(starts_sql(k))]
                except Exception as exc:  # noqa: BLE001 - one missing table doesn't drop the others
                    logger.warning(
                        "SEO: can't list {} for the sitemap: {}", k.kind, exc
                    )
        return out

    return await _cached("starts", load)


async def sitemap_sections() -> tuple[list[str], bool]:
    """The detail sitemap paths for the index (``/sitemap-meetings-1.xml`` …), and whether every kind was read. A table
    that can't be read right now is left out of the index rather than guessed at, and the answer is marked incomplete
    so the caller doesn't let a proxy keep it long (#3541)."""
    try:
        starts = await _chunk_starts()
    except Exception as exc:  # noqa: BLE001
        logger.warning("SEO: detail sitemaps unavailable ({})", exc)
        return [], False
    sections = [
        sitemap_file_path(k, n)
        for k in SITEMAP_KINDS
        if k in starts
        for n in range(1, len(starts[k]) + 1)
    ]
    return sections, all(k in starts for k in SITEMAP_KINDS)


async def sitemap_chunk(kind: str, n: int) -> list[SitemapUrl] | None:
    """The URLs of ``/sitemap-<kind>-<n>.xml``; None for a kind or page that doesn't exist."""
    k = SITEMAP_KINDS.get(kind)
    if k is None or n < 1:
        return None
    starts = (await _chunk_starts()).get(kind)
    if starts is None:
        raise ConnectionError(f"{kind} can't be listed right now")
    if n > len(starts):
        return None
    from api.routes.search_postgres import get_db_pool

    last = n == len(starts)
    args = (starts[n - 1],) if last else (starts[n - 1], starts[n])

    async def page() -> list[dict[str, Any]]:
        pool = await get_db_pool()
        async with pool.acquire() as conn:
            return [dict(r) for r in await conn.fetch(chunk_sql(k, last), *args)]

    rows = await _cached((kind, n), page)
    return chunk_urls(kind, rows)
