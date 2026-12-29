"""One place's week for the weekly email, read from the served editions (#3577).

The same served fields the web place paper (#3555, ``web_app/src/components/PlacePaper.tsx``) shows, from the serving
database's ``weekly_edition`` and ``weekly_edition_item`` (``EDITIONS_DATABASE_URL``):

* the headline: the top decision's title, word for word; else the plain meeting count;
* up to 3 each of Decisions made, Meetings held and Coming up (the edition's next week, only items not yet past), each
  linked to its record.

No summaries (decision summaries are model-written), no topic passages (transcript text), no speaker names, no trend
words. A line without a title or without an http(s) link is left out, never filled in (CLAUDE.md, No Fabricated Data).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

MAX_LINES = 3

EDITIONS_SQL = (
    "SELECT jurisdiction_id, display_name, edition_kind, meeting_count, decision_count "
    "FROM weekly_edition WHERE jurisdiction_id = ANY($1::text[]) AND week_start = $2"
)

LINES_SQL = (
    "SELECT i.jurisdiction_id, i.section, i.rank_in_section, i.title, i.source_url, i.start_seconds, i.occurred_on, "
    "i.decision_count, "
    "concat_ws(', ', coalesce(j.display_name, j.name), j.state_name) AS from_name "
    "FROM weekly_edition_item i "
    "LEFT JOIN (SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, display_name, name, state_name "
    "           FROM jurisdictions ORDER BY jurisdiction_id) j ON j.jurisdiction_id = i.from_jurisdiction_id "
    "WHERE i.jurisdiction_id = ANY($1::text[]) AND i.week_start = $2 "
    "AND i.section IN ('decisions', 'meetings', 'next_week') "
    "AND i.title IS NOT NULL AND btrim(i.title) <> '' "
    "ORDER BY i.jurisdiction_id, i.section, i.rank_in_section"
)

LINES_NO_DECISION_COUNT_SQL = LINES_SQL.replace("i.decision_count, ", "")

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

_YOUTUBE = re.compile(r"youtube\.com/watch|youtu\.be/")


@dataclass(frozen=True)
class Line:
    """One linked line: its title as the record has it, the link, its date, and (in a county roll-up) its government."""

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
        """The top decision's title, word for word; else the plain meeting count (as the place paper)."""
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


def _line(row: Any, rollup: bool) -> Line | None:
    url = line_url(row["source_url"], row["start_seconds"])
    title = _one_line(row["title"])
    if url is None or not title:
        return None
    government = None
    if rollup and row["from_name"]:
        government = str(row["from_name"]).split(",")[0].strip() or None
    return Line(
        title=title, url=url, occurred_on=row["occurred_on"], government=government
    )


def _pick(
    rows: list[Any], rollup: bool, keep: Callable[[Line], bool] = lambda _ln: True
) -> tuple[Line, ...]:
    """Up to ``MAX_LINES`` linked lines of one section, in the edition's order."""
    built = [
        ln
        for ln in (
            _line(r, rollup) for r in sorted(rows, key=lambda r: r["rank_in_section"])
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
) -> dict[str, PlaceWeek]:
    """Each place's week from the rows of ``EDITIONS_SQL`` and ``LINES_SQL``. Places with no edition that week get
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
            decisions=_pick(sections.get("decisions", []), rollup),
            meetings=_pick(sections.get("meetings", []), rollup),
            # The edition's next week is the week the email lands in; only items not yet past (as the place paper).
            coming_up=_pick(
                sections.get("next_week", []),
                rollup,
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


async def load_place_weeks(
    conn: Any, jurisdiction_ids: list[str], week: date, *, today: date
) -> dict[str, PlaceWeek]:
    """Read each followed place's edition for ``week`` from the serving database (an asyncpg connection)."""
    if not jurisdiction_ids:
        return {}
    editions = await conn.fetch(EDITIONS_SQL, jurisdiction_ids, week)
    if editions:
        try:
            lines = await conn.fetch(LINES_SQL, jurisdiction_ids, week)
        except Exception as e:
            if type(e).__name__ != "UndefinedColumnError":
                raise
            lines = await conn.fetch(LINES_NO_DECISION_COUNT_SQL, jurisdiction_ids, week)
    else:
        lines = []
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
    return place_weeks(editions, lines, names, today=today, nicknames=nicknames)
