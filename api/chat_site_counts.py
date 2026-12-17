"""Chat questions about how much the site holds (#4283): "how many videos are on this site?".

The chat's normal path reads at most five meetings, so it can't count anything. These questions are answered from the
warehouse's own totals, with no model call. A question with anything else in it ("how many meetings discussed
fluoride?") isn't one of these and goes to the model, which is told it can't give a total.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Literal

from loguru import logger

from api.routes.search_postgres import (
    _STATE_CODES,
    STATE_NAME_TO_CODE,
    _match_trailing_state,
    resolve_county_city_names,
)

Kind = Literal["recordings", "summaries", "decisions", "governments"]

_COUNT = re.compile(r"\b(?:how many|(?:total )?number of|(?:total )?count of|how much)\b", re.IGNORECASE)
_NOUNS: dict[str, Kind] = {
    "summary": "summaries", "summaries": "summaries",
    "decision": "decisions", "decisions": "decisions",
    **dict.fromkeys(
        ("video", "videos", "recording", "recordings", "transcript", "transcripts", "meeting", "meetings"), "recordings"
    ),
    **dict.fromkeys(("government", "governments", "places", "towns", "cities", "counties", "communities"), "governments"),
}  # fmt: skip
# Words that add nothing to the question. "today" and "this week" aren't here: they ask for something we'd answer wrongly.
_FILLER = frozenset(
    """how many much total number count of the a an is are was were there do does did you we i have has hold got keep
    in on at for from to with and or your our this that it its site website app page database open navigator communityone
    community one here all overall altogether entire whole so far now currently available exist exists can see find watch
    read search show list tell me please what what's local public government's recorded ai written cover covered covers
    covering include included across country nationwide national united states state us usa city town county""".split()
)  # fmt: skip
_CACHE_SECONDS = 3600.0
_CACHE_MAX = 500
_cache: dict[tuple[Any, ...], tuple[float, dict[str, int]]] = {}

#: Shown instead of a number when the totals can't be read.
CANT_COUNT = "I can't read our totals right now, so I can't give you a number. Please try again later."


def clear_site_count_cache() -> None:
    """Test helper."""
    _cache.clear()


@dataclass(frozen=True)
class CountQuestion:
    kind: Kind
    #: The state named in the question, if any.
    state_code: str | None
    #: What is left of the question: a place name, or a topic (then it isn't a question about the site).
    rest: str


@dataclass(frozen=True)
class Scope:
    state_code: str | None = None
    city: str | None = None
    county_fips: str | None = None


def parse_count_question(question: str) -> CountQuestion | None:
    """The thing counted, the state named and the words left over; None when the question doesn't ask for a count."""
    if not _COUNT.search(question or ""):
        return None
    tokens = re.findall(r"[A-Za-z][A-Za-z'.-]*|\d+", question.rstrip(" .?!"))
    state, used = _match_trailing_state(tokens)
    # A two-letter code counts only in capitals after a name: "for me" and "in" are words, not Maine and Indiana.
    if state and used == 1 and len(tokens[-1]) == 2 and (tokens[-1] != tokens[-1].upper() or tokens[-1] == "US"):
        state, used = None, 0
    if used:
        tokens = tokens[:-used]
    if state is None:  # "how many Alabama meetings are there"
        low = " ".join(tokens).lower()
        for name in sorted(STATE_NAME_TO_CODE, key=len, reverse=True):
            m = re.search(rf"\b{re.escape(name.lower())}\b", low)
            if m:
                state = STATE_NAME_TO_CODE[name]
                tokens = (low[: m.start()] + low[m.end() :]).split()
                break
    kinds = [_NOUNS[t.lower()] for t in tokens if t.lower() in _NOUNS]
    if not kinds:
        return None
    # "How many meetings have a summary?" counts summaries; "how many towns do you have videos for?" counts towns.
    kind: Kind = next((k for k in ("summaries", "decisions", "governments") if k in kinds), "recordings")
    rest = [t for t in tokens if t.lower() not in _NOUNS and t.lower() not in _FILLER]
    return CountQuestion(kind=kind, state_code=state if state in _STATE_CODES else None, rest=" ".join(rest))


_PLACE_SQL = (
    "SELECT state_code, min(jurisdiction_name) AS name FROM recorded_meeting_year "
    "WHERE lower(jurisdiction_name) = lower($1) AND ($2::text IS NULL OR state_code = $2) GROUP BY 1 ORDER BY 1"
)


def _where(scope: Scope, county_names: list[str] | None) -> tuple[str, list[Any]]:
    where, params = ["TRUE"], []
    if scope.state_code:
        params.append(scope.state_code)
        where.append(f"state_code = ${len(params)}")
    if scope.county_fips:
        params.append([n.lower() for n in county_names or []])
        where.append(f"lower(jurisdiction_name) = ANY(${len(params)}::text[])")
    elif scope.city:
        params.append(scope.city)
        where.append(f"lower(jurisdiction_name) = lower(${len(params)})")
    return " AND ".join(where), params


async def _totals(conn: Any, kind: Kind, scope: Scope) -> dict[str, int]:
    key = (kind, scope.state_code, (scope.city or "").lower(), scope.county_fips)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _CACHE_SECONDS:
        return hit[1]
    if kind in ("recordings", "governments") and scope.county_fips:
        row = await conn.fetchrow(
            "SELECT coalesce(sum(meetings), 0)::int AS meetings, coalesce(sum(governments), 0)::int AS governments, "
            "1 AS states, false AS includes_dc FROM recorded_meeting_county WHERE county_geoid = $1",
            scope.county_fips,
        )
        out = dict(row)
    else:
        names = await resolve_county_city_names(scope.county_fips) if scope.county_fips else None
        where, params = _where(scope, names)
        if kind in ("recordings", "governments"):
            # The denominator every "share of meetings" on the site uses, so the chat and the pages agree.
            row = await conn.fetchrow(
                "SELECT coalesce(sum(recorded_meetings), 0)::int AS meetings, "
                "count(DISTINCT jurisdiction_id)::int AS governments, count(DISTINCT state_code)::int AS states, "
                f"coalesce(bool_or(state_code = 'DC'), false) AS includes_dc FROM recorded_meeting_year WHERE {where}",
                *params,
            )
            out = dict(row)
        elif kind == "summaries":
            ours = await conn.fetchval(f"SELECT count(meeting_summary)::int FROM event_meeting WHERE {where}", *params)
            theirs = await conn.fetchval(f"SELECT count(summary)::int FROM meeting_openpublica WHERE {where}", *params)
            out = {"ours": int(ours), "openpublica": int(theirs)}
        else:
            out = {"decisions": int(await conn.fetchval(f"SELECT count(*)::int FROM event_decision WHERE {where}", *params))}
    if len(_cache) >= _CACHE_MAX:
        _cache.clear()
    _cache[key] = (time.monotonic(), out)
    return out


def _n(count: int, one: str, many: str) -> str:
    return f"**{count:,} {one if count == 1 else many}**"


def scope_name(scope: Scope, county: str | None = None) -> str | None:
    """The place the numbers are for, as a reader would say it; None for the whole country."""
    names = {code: name for name, code in STATE_NAME_TO_CODE.items()}
    state = names.get(scope.state_code or "")
    place = (county or "this county") if scope.county_fips else scope.city
    return ", ".join(p for p in (place, state) if p) or None


def count_answer(kind: Kind, t: dict[str, int], where: str | None) -> str:
    """One or two plain sentences. Every number comes from ``t``."""
    at = f" for {where}" if where else ""
    if kind in ("recordings", "governments"):
        if not t["meetings"]:
            return f"We hold no recorded meetings{at} yet."
        if kind == "governments" and where:
            return f"We hold recorded meetings from at least {_n(t['governments'], 'local government', 'local governments')} in {where}."
        text = f"We hold {_n(t['meetings'], 'recorded meeting', 'recorded meetings')}{at}, each with a transcript"
        if where is None:
            states = f"{t['states'] - 1} states and DC" if t["includes_dc"] else f"{t['states']} states"
            text += f", from at least {t['governments']:,} local governments in {states}"
        return text + "."
    if kind == "summaries":
        if not t["ours"] and not t["openpublica"]:
            return f"We hold no meeting summaries{at} yet."
        return (
            f"{_n(t['ours'], 'meeting has', 'meetings have')} our own AI summary{at}, and "
            f"{_n(t['openpublica'], 'has', 'have')} one from Open Publica. Some meetings have both."
        )
    if not t["decisions"]:
        return f"We hold no decisions{at} yet."
    return f"We hold {_n(t['decisions'], 'decision', 'decisions')}{at}, taken from the meetings our AI has read."


async def answer_site_count(question: str, scope: Scope, pool: Any) -> str | None:
    """The answer to a question about how much we hold, or None when the question is about something else."""
    q = parse_count_question(question)
    if q is None:
        return None
    if q.state_code:  # the question's own state wins over the page's filter
        scope = Scope(state_code=q.state_code)
    try:
        async with pool.acquire() as conn:
            if q.rest:
                found = await conn.fetch(_PLACE_SQL, q.rest, q.state_code or scope.state_code)
                if not found:
                    return None  # a topic, not a place
                if len(found) > 1:
                    return f"We record more than one place called {found[0]['name']}. Add the state and ask again."
                scope = Scope(state_code=found[0]["state_code"], city=found[0]["name"])
            county = None
            if scope.county_fips:
                county = await conn.fetchval("SELECT county FROM recorded_meeting_county WHERE county_geoid = $1", scope.county_fips)
            return count_answer(q.kind, await _totals(conn, q.kind, scope), scope_name(scope, county))
    except Exception as exc:  # noqa: BLE001 - a missing table or a timeout: say so, never guess
        logger.warning("chat site count failed ({})", type(exc).__name__)
        return CANT_COUNT
