"""One place's week for the weekly email, read from the served editions (#3577).

The same served fields the web place paper (#3555, ``web_app/src/components/PlacePaper.tsx``) shows, from the serving
database's ``weekly_edition`` and ``weekly_edition_item`` (``EDITIONS_DATABASE_URL``):

* the headline: the top decision's title, as its own page shows it; else the plain meeting count;
* up to 3 each of Decisions made, Meetings held and Coming up (the edition's next week, only items not yet past), each
  linked to its record.

Every title goes through the same privacy filter as the site (``core_lib.privacy.served``, #5551): a private name is
"First L.", a home address is "a home in northeast Springfield near Main St" (#5560), and the place's officials keep their
names. An email can't be taken back.

No summaries (decision summaries are model-written), no topic passages (transcript text), no speaker names, no trend
words. A line without a title or without an http(s) link is left out, never filled in (CLAUDE.md, No Fabricated Data).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from loguru import logger

from core_lib.privacy import is_school_board
from core_lib.privacy.home_area import Home, address_in_words, load_homes, without_names
from core_lib.privacy.served import (
    NO_OFFICIALS,
    Officials,
    load_officials,
    redact_headline,
)

MAX_LINES = 3

EDITIONS_SQL = (
    "SELECT jurisdiction_id, display_name, edition_kind, meeting_count, decision_count "
    "FROM weekly_edition WHERE jurisdiction_id = ANY($1::text[]) AND week_start = $2"
)


def _lines_sql(*, decision_count: bool = True, sentence: bool = True, context: bool = True) -> str:
    """The editions' lines, without what an older serving database lacks: the item table's ``decision_count``, the
    decisions (``sentence``), or what tells the filter whose officials to keep and that a school board is one
    (``context``: the place's state and type, the body's name). The titles are always filtered."""
    count = "i.decision_count, " if decision_count else ""
    said = "d.event_decision_id, d.decision_statement, " if sentence else ""
    whose = "i.body_name, j.state_code, j.jurisdiction_type, " if context else ""
    place = "state_code, jurisdiction_type, " if context else ""
    decisions = (
        "LEFT JOIN event_decision d ON i.source_kind = 'decision' AND d.event_decision_id = i.source_id "
        if sentence
        else ""
    )
    return (
        "SELECT i.jurisdiction_id, i.section, i.rank_in_section, i.title, i.source_url, i.start_seconds, i.occurred_on, "
        f"{count}{said}{whose}j.name AS jurisdiction_name, "
        "concat_ws(', ', coalesce(j.display_name, j.name), j.state_name) AS from_name "
        "FROM weekly_edition_item i "
        f"LEFT JOIN (SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, {place}display_name, name, state_name "
        "           FROM jurisdictions ORDER BY jurisdiction_id) j ON j.jurisdiction_id = i.from_jurisdiction_id "
        f"{decisions}"
        "WHERE i.jurisdiction_id = ANY($1::text[]) AND i.week_start = $2 "
        "AND i.section IN ('decisions', 'meetings', 'next_week') "
        "AND i.title IS NOT NULL AND btrim(i.title) <> '' "
        "ORDER BY i.jurisdiction_id, i.section, i.rank_in_section"
    )


LINES_SQL = _lines_sql()
LINES_FALLBACK_SQL = (
    _lines_sql(decision_count=False),
    _lines_sql(sentence=False),
    _lines_sql(decision_count=False, sentence=False),
    _lines_sql(sentence=False, context=False),
    _lines_sql(decision_count=False, sentence=False, context=False),
)
"""What ``_fetch_lines`` tries next, in order: each keeps all that the one after it has to give up."""

NAMES_SQL = (
    "SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, "
    "concat_ws(', ', coalesce(display_name, name), state_name) AS display_name "
    "FROM jurisdictions WHERE jurisdiction_id = ANY($1::text[]) ORDER BY jurisdiction_id"
)
"""A followed place with no edition that week still needs its name for the quiet line."""

NICKNAMES_SQL = (
    "SELECT jurisdiction_id, nickname FROM place_nickname "
    "WHERE jurisdiction_id = ANY($1::text[]) AND nickname IS NOT NULL AND btrim(nickname) <> ''"
)
"""Approved Wikidata nicknames for the weekly email masthead (#4399), same column the place pages use (#4212)."""

NO_HOMES: Mapping[str, Home] = {}

_YOUTUBE = re.compile(r"youtube\.com/watch|youtu\.be/")


@dataclass(frozen=True)
class Line:
    """One linked line: its title after the site's privacy filter, the link, its date, and (in a county roll-up) its government."""

    title: str
    url: str
    occurred_on: date | None = None
    government: str | None = None


@dataclass(frozen=True)
class PlaceWeek:
    jurisdiction_id: str
    name: str
    meeting_count: int = 0
    decision_count: int = 0
    decisions: tuple[Line, ...] = ()
    meetings: tuple[Line, ...] = ()
    coming_up: tuple[Line, ...] = ()
    nickname: str | None = None  # approved Wikidata nickname; "Around …" under the title (#4399)

    @property
    def has_news(self) -> bool:
        """A meeting, a decision or a coming-up item that week (design, Decision 9)."""
        return (
            self.meeting_count > 0
            or self.decision_count > 0
            or bool(self.decisions or self.meetings or self.coming_up)
        )

    @property
    def headline(self) -> str:
        """The top decision's title, as its own page shows it; else the plain meeting count (as the place paper)."""
        if self.decisions:
            return self.decisions[0].title
        if self.meeting_count > 0:
            n = self.meeting_count
            return f"{n:,} {'meeting' if n == 1 else 'meetings'} recorded"
        return "No meetings recorded this week"


def line_url(source_url: str | None, start_seconds: int | None) -> str | None:
    """The record's link, at the moment in a YouTube recording when known (``lineHref`` on the web); None unless
    it is an http(s) link, so an email never carries another kind of link."""
    url = (source_url or "").strip()
    if not url.startswith(("https://", "http://")) or any(c in url for c in ' \r\n<>"'):
        return None
    if start_seconds is None or start_seconds <= 0 or not _YOUTUBE.search(url):
        return url
    return f"{url}{'&' if '?' in url else '?'}t={start_seconds}"


def _one_line(text: str | None) -> str:
    """Whitespace (newlines included) collapsed to single spaces: names and titles go in headers and one-line labels."""
    return " ".join((text or "").split())


def _field(row: Any, key: str) -> Any:
    """``row[key]``, or None when an older serving database's row hasn't got it."""
    return row[key] if key in row.keys() else None  # noqa: SIM118 (asyncpg Record)


def _served_title(row: Any, officials: Officials, homes: Mapping[str, Home] = NO_HOMES) -> str:
    """The line's title after the site's privacy filter (#5551). Beside the area of a home nobody private is named (#5560)."""
    place = _field(row, "jurisdiction_name") or str(row["from_name"] or "").split(",")[0].strip() or None
    school = is_school_board(place, _field(row, "body_name"), _field(row, "jurisdiction_type"))
    title = redact_headline(
        row["title"], _field(row, "decision_statement"), _field(row, "state_code"), place, school, officials=officials
    )
    home = homes.get(_field(row, "event_decision_id") or "")
    title = title or ""
    return _one_line(address_in_words(without_names(title) if home and home.area else title, home))


def _line(
    row: Any, rollup: bool, officials: Officials = NO_OFFICIALS, homes: Mapping[str, Home] = NO_HOMES
) -> Line | None:
    url = line_url(row["source_url"], row["start_seconds"])
    title = _served_title(row, officials, homes)
    if url is None or not title:
        return None
    government = None
    if rollup and row["from_name"]:
        government = str(row["from_name"]).split(",")[0].strip() or None
    return Line(
        title=title, url=url, occurred_on=row["occurred_on"], government=government
    )


def _pick(
    rows: list[Any],
    rollup: bool,
    officials: Officials,
    homes: Mapping[str, Home],
    keep: Callable[[Line], bool] = lambda _ln: True,
) -> tuple[Line, ...]:
    """Up to ``MAX_LINES`` linked lines of one section, in the edition's order."""
    built = [
        ln
        for ln in (
            _line(r, rollup, officials, homes) for r in sorted(rows, key=lambda r: r["rank_in_section"])
        )
        if ln
    ]
    return tuple([ln for ln in built if keep(ln)][:MAX_LINES])


def place_weeks(
    editions: Iterable[Any],
    lines: Iterable[Any],
    names: dict[str, str],
    *,
    today: date,
    nicknames: dict[str, str] | None = None,
    officials: Officials = NO_OFFICIALS,
    homes: Mapping[str, Home] = NO_HOMES,
) -> dict[str, PlaceWeek]:
    """Each place's week from the rows of ``EDITIONS_SQL`` and ``LINES_SQL``. ``officials`` keep their names in the titles;
    without them every name is shortened. Places with no edition that week get
    an empty (quiet) week when ``names`` has their name; a place with no name at all is left out."""
    nick = nicknames or {}
    by_place: dict[str, dict[str, list[Any]]] = {}
    for row in lines:
        by_place.setdefault(row["jurisdiction_id"], {}).setdefault(
            row["section"], []
        ).append(row)
    out: dict[str, PlaceWeek] = {}
    for e in editions:
        jid = e["jurisdiction_id"]
        rollup = e["edition_kind"] == "county_rollup"
        sections = by_place.get(jid, {})

        name = _one_line(e["display_name"] or names.get(jid) or "")
        if not name:
            continue
        decision_count = int(e["decision_count"] or 0)
        if decision_count == 0:
            # #5337: match ThisWeek.tsx countsLine when an append-only edition row missed newly analysed decisions.
            decision_count = sum(
                int((r["decision_count"] if "decision_count" in r.keys() else None) or 0)  # noqa: SIM118 (asyncpg Record)
                for r in sections.get("meetings", [])
            )
        out[jid] = PlaceWeek(
            jurisdiction_id=jid,
            name=name,
            meeting_count=int(e["meeting_count"] or 0),
            decision_count=decision_count,
            decisions=_pick(sections.get("decisions", []), rollup, officials, homes),
            meetings=_pick(sections.get("meetings", []), rollup, officials, homes),
            # The edition's next week is the week the email lands in; only items not yet past (as the place paper).
            coming_up=_pick(
                sections.get("next_week", []),
                rollup,
                officials,
                homes,
                lambda ln: ln.occurred_on is not None and ln.occurred_on >= today,
            ),
            nickname=_one_line(nick.get(jid)) or None,
        )
    for jid, name in names.items():
        if jid not in out and _one_line(name):
            out[jid] = PlaceWeek(
                jurisdiction_id=jid,
                name=_one_line(name),
                nickname=_one_line(nick.get(jid)) or None,
            )
    return out


async def _fetch_lines(conn: Any, jurisdiction_ids: list[str], week: date) -> list[Any]:
    """The editions' lines, with what the serving database has: an older one lacks a column or the decisions."""
    for sql in (LINES_SQL, *LINES_FALLBACK_SQL[:-1]):
        try:
            return list(await conn.fetch(sql, jurisdiction_ids, week))
        except Exception as e:  # noqa: BLE001 - matched by name: core-lib has no asyncpg import here
            if type(e).__name__ not in ("UndefinedColumnError", "UndefinedTableError"):
                raise
    return list(await conn.fetch(LINES_FALLBACK_SQL[-1], jurisdiction_ids, week))


async def load_place_weeks(
    conn: Any, jurisdiction_ids: list[str], week: date, *, today: date
) -> dict[str, PlaceWeek]:
    """Read each followed place's edition for ``week`` from the serving database (an asyncpg connection)."""
    if not jurisdiction_ids:
        return {}
    editions = await conn.fetch(EDITIONS_SQL, jurisdiction_ids, week)
    if editions:
        lines = await _fetch_lines(conn, jurisdiction_ids, week)
    else:
        lines = []
    officials = NO_OFFICIALS
    if lines:
        try:
            officials = await load_officials(conn)
        except Exception as e:  # noqa: BLE001 - more names are shortened, never fewer
            logger.warning("weekly email: officials not loaded ({}); every name in a title is shortened", e)
    homes: Mapping[str, Home] = NO_HOMES
    try:
        homes = await load_homes(conn, {i for r in lines if (i := _field(r, "event_decision_id"))})
    except Exception as e:  # noqa: BLE001 - the address is out either way; only the area's name is missing
        logger.warning("weekly email: home areas not read ({}); hidden addresses go without an area", type(e).__name__)
    names = {
        r["jurisdiction_id"]: r["display_name"] or ""
        for r in await conn.fetch(NAMES_SQL, jurisdiction_ids)
    }
    nicknames: dict[str, str] = {}
    try:
        nicknames = {
            r["jurisdiction_id"]: r["nickname"]
            for r in await conn.fetch(NICKNAMES_SQL, jurisdiction_ids)
        }
    except Exception:  # noqa: BLE001 — place_nickname may be missing on an older serving DB
        nicknames = {}
    return place_weeks(
        editions, lines, names, today=today, nicknames=nicknames, officials=officials, homes=homes
    )
