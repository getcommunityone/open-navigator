"""Find every government's Municode Meetings portal by its address (#4433).

Municode Meetings serves each government at ``<place>-<st>.municodemeetings.com``. There is no public list of
portals: the bare domain redirects to CivicPlus, certificate logs show one wildcard certificate, and
``meetings.municode.com`` answers with a bot check, so we never read it (AGENTS.md). The survey guesses a portal
only when the government's own website fails, and it checks the guess by the page naming the place, which a
Municode portal page never does (it shows a logo). Kingsport, TN was missed that way.

So this sweep guesses each government's portal address from its name and state and checks each guess like this:

1. **TLS handshake only.** Municode's server presents a certificate only for a portal that exists; a made-up name
   fails the handshake in about 0.15 s and no web request is sent. One handshake at a time, ``--gap`` seconds apart
   (0.4 s by default), because every portal is on one server.
2. **The home page, through robots.txt.** For a name that passes, the portal's robots.txt and home page are read
   with :class:`~scrapers.platforms.http.PoliteClient`, as ``open-navigator``, at the portal's Crawl-delay. A 403,
   429 or bot check stops the sweep.
3. **It's this government's.** The page is a Municode meetings list; the portal's client code in its file links
   (``KINGSPRTTN``), when there is one, starts like the place's name and ends with its state; and no other
   government in the state has the same name. A first-word guess (``calumet-il`` for Calumet City) also needs the
   client code. A portal two governments could own is written to the report for a person, never to a place.

A found portal is written to ``bronze.bronze_jurisdiction_meeting_source`` as ``municode_meetings`` with
``found_on = 'municode_sweep'``, so ``python -m scrapers.platforms.run --known-sources --platform municode_meetings``
reads its meetings. Every place checked goes to ``data/cache/municode_sweep/checked.jsonl``; a re-run skips those
(``--recheck`` to try them again).

Order is best first (AGENTS.md, Big jobs): counties and cities by population, largest first, then towns.

Usage::

    python -m scrapers.discovery.municode_sweep --limit 50              # dry run: check 50 places, write nothing
    python -m scrapers.discovery.municode_sweep --state TN --apply      # one state
    python -m scrapers.discovery.municode_sweep --apply                 # every place, resumable
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import ssl
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.platforms import municode
from scrapers.platforms.http import Blocked, PlatformFetchError, PoliteClient

TABLE = "bronze.bronze_jurisdiction_meeting_source"
FOUND_ON = "municode_sweep"
DEFAULT_GAP_S = 0.4
HANDSHAKE_TIMEOUT_S = 10.0
# Vendors whose portal a government already has: a government on one of these does not use Municode Meetings too.
OTHER_VENDORS = (
    "legistar", "granicus", "civicclerk", "iqm2", "primegov", "escribe", "civicweb", "novusagenda", "boarddocs",
    "suiteone", "swagit", "civicplus_agenda_center", "municode_meetings",
)
_PREFIX = re.compile(r"^(city|town|village|borough|township|county) of\s+", re.IGNORECASE)
_SUFFIX = re.compile(r"\s+(city|town|village|borough|township)$", re.IGNORECASE)
_COUNTY_SUFFIX = re.compile(r"\s+(county|parish|borough|census area|municipality)$", re.IGNORECASE)


def cache_dir() -> Path:
    root = Path(os.getenv("OPEN_NAVIGATOR_ROOT") or Path(__file__).resolve().parents[5])
    return root / "data" / "cache" / "municode_sweep"


@dataclass
class Place:
    jurisdiction_id: str
    name: str
    state_code: str
    jurisdiction_type: str  # city | town | county (public.jurisdictions)
    geoid: str | None = None
    population: int | None = None

    @property
    def is_county(self) -> bool:
        return self.jurisdiction_type == "county"


@dataclass
class Guess:
    host: str
    kind: str  # exact | first_word


@dataclass
class Outcome:
    jurisdiction_id: str
    result: str  # found | none | ambiguous | rejected | error | blocked
    host: str | None = None
    client_code: str | None = None
    tried: list[str] = field(default_factory=list)
    detail: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "jurisdiction_id": self.jurisdiction_id, "result": self.result, "host": self.host,
            "client_code": self.client_code, "tried": self.tried, "detail": self.detail,
            "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }


def _alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def core_name(place: Place) -> str:
    """The place's own name: no "City of", no "County" (``Huerfano County`` -> ``Huerfano``)."""
    name = _PREFIX.sub("", (place.name or "").strip())
    if place.is_county:
        return _COUNTY_SUFFIX.sub("", name).strip()
    return name.strip()


def base_name(place: Place) -> str:
    return _alnum(core_name(place))


def guesses(place: Place) -> list[Guess]:
    """Portal addresses to try, most likely first. Patterns seen on the 70 portals we already knew (#4433):
    ``kingsport-tn``, ``wallercounty-tx``, ``bladensburgtown-md``, ``calumet-il`` (Calumet City)."""
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    names: list[tuple[str, str]] = []
    if place.is_county:
        names += [(f"{base}county", "exact"), (f"{base}co", "exact")]
    else:
        names.append((base, "exact"))
        plain = _alnum(_SUFFIX.sub("", core_name(place)))
        if plain and plain != base:
            names.append((plain, "exact"))  # "Calumet City" -> calumet is still the place's own name
        names.append((f"{base}town" if place.jurisdiction_type == "town" else f"{base}city", "exact"))
        words = core_name(place).lower().split()
        first = _alnum(words[0]) if words else ""
        if len(words) > 1 and len(first) >= 4 and first not in {n for n, _ in names}:
            names.append((first, "first_word"))
    seen: set[str] = set()
    out: list[Guess] = []
    for n, kind in names:
        host = f"{n}-{st}{municode.PORTAL_SUFFIX}"
        if host not in seen:
            seen.add(host)
            out.append(Guess(host, kind))
    return out


def name_counts(places: Sequence[Place]) -> Counter:
    """How many governments in each state share each name, counties apart from cities and towns."""
    counts: Counter = Counter()
    for p in places:
        counts[(p.state_code, p.is_county, base_name(p))] += 1
        if not p.is_county:
            words = core_name(p).lower().split()
            if words:
                counts[(p.state_code, False, "first:" + _alnum(words[0]))] += 1
    return counts


def code_fits(code: str | None, place: Place) -> bool:
    """A portal's client code (``KINGSPRTTN``) ends with the place's state, and the rest is the place's name with
    letters left out: every letter of ``KINGSPRT`` appears in order in ``kingsport`` (not in ``kingston``), and the
    first three are the name's first three."""
    if not code:
        return False
    st = place.state_code.upper()
    base = base_name(place).upper()
    county = base + "COUNTY" if place.is_county else base
    if not code.endswith(st) or len(base) < 3 or not code.startswith(base[:3]):
        return False
    letters = iter(county)
    return all(ch in letters for ch in code[: -len(st)])


def judge(place: Place, guess: Guess, html: str, counts: Counter) -> tuple[str, str | None, str]:
    """(result, client code, why) for a guess whose portal answered."""
    if not municode.is_meeting_list(html):
        return "rejected", None, "not a Municode meetings list"
    code = municode.client_code(html)
    if code and not code_fits(code, place):
        return "rejected", code, f"client code {code} is not {place.name}, {place.state_code}"
    shared = counts[(place.state_code, place.is_county, base_name(place))] > 1
    if guess.kind == "first_word":
        words = core_name(place).lower().split()
        shared = shared or counts[(place.state_code, False, "first:" + _alnum(words[0]))] > 1 or \
            counts[(place.state_code, False, _alnum(words[0]))] > 0
        if not code:
            return "rejected", None, "first-word guess with no client code to check"
    if shared:
        return "ambiguous", code, f"another government in {place.state_code} has this name"
    return "found", code, "address, page and client code agree"


async def handshake(host: str, timeout: float = HANDSHAKE_TIMEOUT_S) -> bool:
    """Whether ``host`` presents a valid certificate on port 443. No HTTP request is sent."""
    ctx = ssl.create_default_context()
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, 443, ssl=ctx, server_hostname=host), timeout)
    except (TimeoutError, ssl.SSLError, ssl.CertificateError, OSError):
        return False
    writer.close()
    try:
        await writer.wait_closed()
    except (ssl.SSLError, OSError):
        pass
    return True


class Pacer:
    """At least ``gap`` seconds between the starts of two handshakes to Municode's one server."""

    def __init__(self, gap: float) -> None:
        self.gap = gap
        self._last = 0.0

    async def wait(self) -> None:
        delay = self.gap - (time.monotonic() - self._last)
        if delay > 0:
            await asyncio.sleep(delay)
        self._last = time.monotonic()


async def check_place(place: Place, http: PoliteClient, pacer: Pacer, counts: Counter) -> Outcome:
    out = Outcome(place.jurisdiction_id, "none")
    for g in guesses(place):
        await pacer.wait()
        out.tried.append(g.host)
        if not await handshake(g.host):
            continue
        try:
            html = (await http.get(municode.portal_root(g.host))).text
        except Blocked as exc:
            return Outcome(place.jurisdiction_id, "blocked", g.host, tried=out.tried, detail=str(exc)[:300])
        except PlatformFetchError as exc:
            out.result, out.host, out.detail = "error", g.host, str(exc)[:300]
            continue
        result, code, why = judge(place, g, html, counts)
        logger.info("{} ({}): {} {} ({})", place.name, place.state_code, g.host, result, why)
        if result in ("found", "ambiguous"):
            return Outcome(place.jurisdiction_id, result, g.host, code, out.tried, why)
        out.result, out.host, out.client_code, out.detail = result, g.host, code, why
    return out


# ---------------------------------------------------------------------------------------------------- warehouse


def load_places(cur: Any, states: Sequence[str] = ()) -> tuple[list[Place], list[Place]]:
    """(every government city, town and county; those to check, best first)."""
    cur.execute(
        "SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, name, state_code, jurisdiction_type, geoid, population "
        "FROM public.jurisdictions WHERE jurisdiction_type IN ('city', 'town', 'county') AND is_government "
        "AND state_code IS NOT NULL ORDER BY jurisdiction_id"
    )
    every = [Place(r[0], r[1], r[2], r[3], r[4], r[5]) for r in cur.fetchall()]
    cur.execute(f"SELECT DISTINCT jurisdiction_id FROM {TABLE} WHERE platform = ANY(%s)", (list(OTHER_VENDORS),))
    has_vendor = {r[0] for r in cur.fetchall()}
    wanted = {s.upper() for s in states}
    todo = [p for p in every if p.jurisdiction_id not in has_vendor and (not wanted or p.state_code in wanted)]
    # Best first: counties and cities by population, then towns (no population on record), then by name.
    todo.sort(key=lambda p: (p.jurisdiction_type == "town", -(p.population or 0), p.state_code, p.name))
    return every, todo


def write_found(conn: Any, place: Place, outcome: Outcome, has_video: bool) -> None:
    """Record the portal for the place. Insert or update only: rows the survey wrote are left as they are."""
    url = municode.portal_root(outcome.host or "")
    with conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO {TABLE} (jurisdiction_id, geoid, state_code, jurisdiction_type, platform, url, media, "
            "found_on, surveyed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now()) "
            "ON CONFLICT (jurisdiction_id, platform, url) DO UPDATE SET media = EXCLUDED.media, "
            "found_on = EXCLUDED.found_on, surveyed_at = EXCLUDED.surveyed_at",
            (place.jurisdiction_id, place.geoid, place.state_code,
             "county" if place.is_county else "municipality", municode.PLATFORM, url,
             "both" if has_video else "documents", FOUND_ON),
        )
    conn.commit()


def checked_ids(path: Path) -> set[str]:
    if not path.exists():
        return set()
    ids: set[str] = set()
    for line in path.read_text().splitlines():
        try:
            ids.add(json.loads(line)["jurisdiction_id"])
        except (ValueError, KeyError):
            continue
    return ids


async def sweep(args: argparse.Namespace, conn: Any) -> dict[str, Any]:
    with conn.cursor() as cur:
        every, todo = load_places(cur, args.state or ())
    counts = name_counts(every)
    log_path = Path(args.out_dir) / "checked.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    done = set() if args.recheck else checked_ids(log_path)
    todo = [p for p in todo if p.jurisdiction_id not in done]
    if args.limit:
        todo = todo[: args.limit]
    handshakes = sum(len(guesses(p)) for p in todo)
    logger.info("{:,} places to check, {:,} handshakes at most, about {:.1f} hours at {}s apart",
                len(todo), handshakes, handshakes * (args.gap + 0.15) / 3600, args.gap)
    tally: Counter = Counter()
    found: list[dict[str, Any]] = []
    pacer = Pacer(args.gap)
    started = time.monotonic()
    async with PoliteClient(min_interval_s=1.0) as http:
        with log_path.open("a") as log:
            for i, place in enumerate(todo, 1):
                outcome = await check_place(place, http, pacer, counts)
                tally[outcome.result] += 1
                if outcome.result != "blocked":
                    log.write(json.dumps(outcome.as_json()) + "\n")
                    log.flush()
                if outcome.result in ("found", "ambiguous"):
                    found.append({**outcome.as_json(), "name": place.name, "state_code": place.state_code})
                if outcome.result == "found" and args.apply:
                    write_found(conn, place, outcome, has_video=False)
                if outcome.result == "blocked":
                    logger.warning("Municode answered with a block ({}); stopping the sweep", outcome.detail)
                    break
                if i % 250 == 0:
                    rate = i / max(time.monotonic() - started, 1) * 3600
                    logger.info("[{:,}/{:,}] {} — {:,.0f} places an hour", i, len(todo), dict(tally), rate)
    summary = {
        "checked": sum(tally.values()), "by_result": dict(tally), "found": found, "apply": bool(args.apply),
        "hours": round((time.monotonic() - started) / 3600, 2), "requests_after_handshake": http.requests,
    }
    report = Path(args.out_dir) / f"sweep-{datetime.now():%Y%m%d-%H%M%S}.json"
    report.write_text(json.dumps(summary, indent=2))
    logger.success("{} — report {}", dict(tally), report)
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--state", action="append", help="only this state (repeatable)")
    p.add_argument("--limit", type=int, default=0, help="check at most this many places")
    p.add_argument("--gap", type=float, default=DEFAULT_GAP_S, help="seconds between handshakes")
    p.add_argument("--recheck", action="store_true", help="check places already in checked.jsonl again")
    p.add_argument("--apply", action="store_true", help="write found portals to the local warehouse")
    p.add_argument("--out-dir", default=str(cache_dir()))
    p.add_argument("--dsn", help="warehouse DSN (default: the local warehouse, never Neon)")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    from scrapers.discovery.survey_meeting_sources import warehouse_dsn

    args = build_parser().parse_args(argv)
    conn = psycopg2.connect(args.dsn or warehouse_dsn())
    try:
        asyncio.run(sweep(args, conn))
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
