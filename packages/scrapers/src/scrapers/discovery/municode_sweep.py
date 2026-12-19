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
3. **It's this government's.** The page is a Municode meetings list, and the address was built from the place's own
   name and state. When another government in the state shares the name, the one with a population on record owns
   the bare-name portal; otherwise it goes to the report for a person, never to a place. A first-word guess
   (``calumet-il`` for Calumet City) also needs the portal's client code (``KINGSPRTTN``) to fit the whole name.

A found portal is written to ``bronze.bronze_jurisdiction_meeting_source`` as ``municode_meetings`` with
``found_on = 'municode_sweep'``, so ``python -m scrapers.platforms.run --known-sources --platform municode_meetings``
reads its meetings. Every place settled in a run with ``--apply`` goes to ``data/cache/municode_sweep/checked.jsonl``
and a re-run skips it (``--recheck`` to try again). A dry run, or a place that got no answer, is not recorded, and 10
places in a row with no answer stop the sweep.

Order is best first (AGENTS.md, Big jobs): counties and cities by population, largest first, then towns.
On 2026-12-17 that was 35,445 places and 108,500 guesses, about 17 hours.

Usage::

    python -m scrapers.discovery.municode_sweep --limit 50              # dry run: check 50 places, write nothing
    python -m scrapers.discovery.municode_sweep --state TN --apply      # one state
    python -m scrapers.discovery.municode_sweep --apply                 # every place, resumable
    python -m scrapers.discovery.municode_sweep --apply --include-other-vendors   # and places on other vendors
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import ssl
import time
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from scrapers.discovery.meeting_source_fingerprints import challenge_reason
from scrapers.platforms import municode
from scrapers.platforms.http import (
    ROBOT_NAME,
    USER_AGENT,
    Blocked,
    PlatformFetchError,
    PoliteClient,
    robots_crawl_delay,
)

TABLE = "bronze.bronze_jurisdiction_meeting_source"
FOUND_ON = "municode_sweep"
DEFAULT_GAP_S = 0.4
HANDSHAKE_TIMEOUT_S = 10.0
# Places in a row with no answer (timeouts, refused or reset connections) before the sweep stops: the network is down
# or the server is refusing us, and AGENTS.md says a refusal means stop.
MAX_ERRORS_IN_A_ROW = 10
# Portals in a row that answered 403, 429 or a bot check before the sweep stops. One portal refusing stops only that
# portal; a run of them means Municode is refusing us (#4506).
MAX_BLOCKS_IN_A_ROW = 3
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
    website_url: str | None = None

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
    # "Indianapolis city (balance)": the Census name of a consolidated city-county.
    name = _PREFIX.sub("", re.sub(r"\s*\([^)]*\)", "", place.name or "").strip())
    # The Census writes its descriptor in lower case ("Indianapolis city"); a real name is capitalised ("Calumet City").
    name = re.sub(r"\s+(city|town|village|borough)$", "", name)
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
            # "Calumet City" -> calumet-il. It can be another place's name too (a town called Calumet), so it is
            # judged like a first word: the client code must fit and no rival may share it.
            names.append((plain, "first_word"))
        # Both endings for every city and town: our city/town label doesn't follow each state's legal class
        # (Bladensburg, Maryland is a town, labelled a city, at bladensburgtown-md).
        typed = ["town", "city"] if place.jurisdiction_type == "town" else ["city", "town"]
        names += [(base + t, "exact") for t in typed if not base.endswith(t)]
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


def name_index(places: Sequence[Place]) -> dict[tuple[str, bool, str], list[Place]]:
    """The governments in each state that share each name, counties apart from cities and towns. First words are
    indexed too, under ``first:<word>``."""
    index: dict[tuple[str, bool, str], list[Place]] = defaultdict(list)
    for p in places:
        index[(p.state_code, p.is_county, base_name(p))].append(p)
        if not p.is_county:
            words = core_name(p).lower().split()
            if words:
                index[(p.state_code, False, "first:" + _alnum(words[0]))].append(p)
    return index


def code_fits(code: str | None, place: Place) -> bool:
    """A portal's client code is the place's name with letters left out, often cut to 10 letters, often with the
    state on the end: every letter of ``KINGSPRT`` appears in order in ``kingsport`` (not in ``kingston``), and the
    first letters agree. Seen on known portals: ``KINGSPRTTN``, ``BRTNVLLETX``, ``CRESTHILL``, ``WALTONCO``. Some
    codes are nicknames (``HVLNC`` for Hendersonville, ``HBOROUGHNJ`` for Highlands) or carry the wrong state
    (``FRSTBRGMA`` for Frostburg, Maryland), so a code that doesn't fit is no proof the portal isn't the place's."""
    if not code:
        return False
    base = base_name(place).upper()
    if len(base) < 3 or code[0] != base[0]:
        return False
    st = place.state_code.upper()
    body = code[: -len(st)] if code.endswith(st) and len(code) > len(st) + 2 else code
    name = base + "COUNTY" if place.is_county else base
    name = re.sub(r"^MOUNT", "MT", re.sub(r"^SAINT", "ST", re.sub(r"^FORT", "FT", name)))
    letters = iter(name)
    return all(ch in letters for ch in body)


def _owner(place: Place, rivals: list[Place]) -> bool:
    """Of governments sharing a name in a state, the one with a population on record (the city, in states where a
    town of the same name surrounds it, such as Wisconsin) owns the bare-name portal."""
    others = [r for r in rivals if r.jurisdiction_id != place.jurisdiction_id]
    return bool(place.population) and not any(r.population for r in others)


def judge(
    place: Place, guess: Guess, html: str, index: dict[tuple[str, bool, str], list[Place]],
) -> tuple[str, str | None, str]:
    """(result, client code, why) for a guess whose portal answered.

    An exact guess is built from the place's own name and state, so a portal answering there is the place's unless
    another government in the state has the same name. A first-word guess (``calumet-il``) also needs a client code
    that fits the place's whole name.
    """
    if not municode.is_meeting_list(html):
        return "rejected", None, "not a Municode meetings list"
    code = municode.client_code(html)
    fits = code_fits(code, place)
    note = f"client code {code} fits" if fits else (f"client code {code} doesn't fit" if code else "no client code")
    host_name = guess.host.split(".")[0].rsplit("-", 1)[0]
    if guess.kind == "first_word":
        if not fits:
            return "rejected", code, f"first-word guess; {note}"
        rivals = index.get((place.state_code, False, "first:" + host_name), []) + \
            index.get((place.state_code, False, host_name), [])
    elif host_name.endswith(("county", "co", "town", "city")) and host_name != base_name(place):
        # A typed name (wallercounty, bladensburgtown) only competes with the same name and type.
        rivals = [r for r in index.get((place.state_code, place.is_county, base_name(place)), [])
                  if r.jurisdiction_type == place.jurisdiction_type]
    else:
        rivals = index.get((place.state_code, place.is_county, base_name(place)), [])
    others = {r.jurisdiction_id for r in rivals} - {place.jurisdiction_id}
    if others and not _owner(place, rivals):
        return "ambiguous", code, f"{len(others)} other government(s) in {place.state_code} share this name; {note}"
    return "found", code, f"address and page agree; {note}"


async def handshake(host: str, timeout: float = HANDSHAKE_TIMEOUT_S) -> bool | None:
    """Whether ``host`` presents a valid certificate on port 443. No HTTP request is sent.

    ``False`` only when the server answers and turns the name down (a certificate error: no such portal).
    ``None`` when we can't tell: a timeout, a refused or reset connection, a DNS failure. A run of those means the
    network or the server is in trouble, and the place is not recorded as checked.
    """
    ctx = ssl.create_default_context()
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(host, 443, ssl=ctx, server_hostname=host), timeout)
    except (ssl.SSLError, ssl.CertificateError):
        return False
    except (TimeoutError, OSError):
        return None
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


def _no_redirect_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=30.0, headers={"User-Agent": USER_AGENT}, follow_redirects=False)


async def portal_home(http: PoliteClient, host: str) -> tuple[str, str | None]:
    """(kind, html or detail) for a portal whose name passed the handshake (#4506).

    robots.txt first, through ``http``; then, after the portal's Crawl-delay, the home page without following
    redirects. A retired portal redirects to the government's own site (Sandpoint, Idaho: sandpointidaho.gov), and
    that site's answer, a 403 included, is not Municode's: the portal is reported ``retired`` and the target is never
    fetched. Kinds: ``ok`` (html), ``retired`` (target), ``blocked`` / ``error`` (detail).
    """
    root = municode.portal_root(host)
    try:
        if not await http.allowed(root):
            return "error", "robots.txt disallows the home page"
        delay = robots_crawl_delay(await http.robots(root), ROBOT_NAME)
    except PlatformFetchError as exc:
        return "error", str(exc)[:300]
    await asyncio.sleep(max(http.min_interval_s, delay))
    try:
        async with _no_redirect_client() as client:
            resp = await client.get(root)
    except httpx.HTTPError as exc:
        return "error", f"{root}: {exc!r}"[:300]
    if resp.is_redirect:
        target = str(resp.url.join(resp.headers.get("location", "")))
        if (httpx.URL(target).host or "").lower() != host.lower():
            return "retired", target
        try:
            return "ok", (await http.get(target)).text
        except Blocked as exc:
            return "blocked", str(exc)[:300]
        except PlatformFetchError as exc:
            return "error", str(exc)[:300]
    body = resp.text if "html" in resp.headers.get("content-type", "") else ""
    reason = challenge_reason(body, resp.status_code)
    if reason or resp.status_code in (403, 429):
        return "blocked", f"{root}: {reason or resp.status_code}"
    if resp.status_code >= 400:
        return "error", f"{root}: HTTP {resp.status_code}"
    return "ok", resp.text


async def check_place(
    place: Place, http: PoliteClient, pacer: Pacer, index: dict[tuple[str, bool, str], list[Place]],
) -> Outcome:
    out = Outcome(place.jurisdiction_id, "none")
    for g in guesses(place):
        await pacer.wait()
        out.tried.append(g.host)
        answered = await handshake(g.host)
        if answered is None:
            return Outcome(place.jurisdiction_id, "error", g.host, tried=out.tried, detail="no answer to the handshake")
        if not answered:
            continue
        kind, text = await portal_home(http, g.host)
        if kind in ("blocked", "error"):
            return Outcome(place.jurisdiction_id, kind, g.host, tried=out.tried, detail=text)
        if kind == "retired":
            logger.info("{} ({}): {} retired, redirects to {}", place.name, place.state_code, g.host, text)
            out.result, out.host, out.detail = "rejected", g.host, f"retired: redirects to {text}"
            continue
        html = text or ""
        result, code, why = judge(place, g, html, index)
        logger.info("{} ({}): {} {} ({})", place.name, place.state_code, g.host, result, why)
        if result in ("found", "ambiguous"):
            return Outcome(place.jurisdiction_id, result, g.host, code, out.tried, why)
        out.result, out.host, out.client_code, out.detail = result, g.host, code, why
    return out


# ---------------------------------------------------------------------------------------------------- warehouse


def select_places(
    every: Sequence[Place],
    platforms: dict[str, set[str]],
    states: Sequence[str] = (),
    include_other_vendors: bool = False,
) -> list[Place]:
    """The places to check, best first.

    A place already on Municode Meetings is never checked again. A place on another meeting vendor is skipped
    unless ``include_other_vendors``: it can still keep a board, or its newer meetings, on Municode (owner,
    2026-12-17, #4492). Those come after the rest, as they are the less likely to have one.
    """
    wanted = {s.upper() for s in states}
    todo: list[Place] = []
    for p in every:
        on = platforms.get(p.jurisdiction_id, set())
        if municode.PLATFORM in on or (wanted and p.state_code not in wanted):
            continue
        if on & set(OTHER_VENDORS) and not include_other_vendors:
            continue
        todo.append(p)
    # Best first: places with no vendor, then counties and cities by population, then towns (no population on
    # record), then by name.
    todo.sort(key=lambda p: (bool(platforms.get(p.jurisdiction_id, set()) & set(OTHER_VENDORS)),
                             p.jurisdiction_type == "town", -(p.population or 0), p.state_code, p.name))
    return todo


def load_places(
    cur: Any, states: Sequence[str] = (), include_other_vendors: bool = False,
) -> tuple[list[Place], list[Place]]:
    """(every government city, town and county; those to check, best first)."""
    cur.execute(
        "SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, name, state_code, jurisdiction_type, geoid, population "
        "FROM public.jurisdictions WHERE jurisdiction_type IN ('city', 'town', 'county') AND is_government "
        "AND state_code IS NOT NULL ORDER BY jurisdiction_id"
    )
    every = [Place(r[0], r[1], r[2], r[3], r[4], r[5]) for r in cur.fetchall()]
    cur.execute(f"SELECT DISTINCT jurisdiction_id, platform FROM {TABLE} WHERE platform = ANY(%s)", (list(OTHER_VENDORS),))
    platforms: dict[str, set[str]] = defaultdict(set)
    for jid, platform in cur.fetchall():
        platforms[jid].add(platform)
    return every, select_places(every, platforms, states, include_other_vendors)


def write_found(conn: Any, place: Place, outcome: Outcome) -> None:
    """Record the portal for the place. Insert or update only: rows the survey wrote are left as they are."""
    url = municode.portal_root(outcome.host or "")
    try:
        _insert_found(conn, place, url)
    except Exception:
        conn.rollback()
        raise
    conn.commit()


def _insert_found(conn: Any, place: Place, url: str) -> None:
    with conn.cursor() as cur:
        cur.execute(
            f"INSERT INTO {TABLE} (jurisdiction_id, geoid, state_code, jurisdiction_type, platform, url, media, "
            "found_on, surveyed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now()) "
            "ON CONFLICT (jurisdiction_id, platform, url) DO UPDATE SET media = EXCLUDED.media, "
            "found_on = EXCLUDED.found_on, surveyed_at = EXCLUDED.surveyed_at",
            (place.jurisdiction_id, place.geoid, place.state_code,
             "county" if place.is_county else "municipality", municode.PLATFORM, url,
             "documents", FOUND_ON),
        )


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
        every, todo = load_places(cur, args.state or (), args.include_other_vendors)
    index = name_index(every)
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
            errors_in_a_row = 0
            blocks_in_a_row = 0
            for i, place in enumerate(todo, 1):
                outcome = await check_place(place, http, pacer, index)
                tally[outcome.result] += 1
                # Only a settled answer marks a place checked, and only in a run that writes: a dry run or a place
                # we couldn't reach is tried again next time.
                if args.apply and outcome.result not in ("blocked", "error"):
                    log.write(json.dumps(outcome.as_json()) + "\n")
                    log.flush()
                if outcome.result in ("found", "ambiguous"):
                    found.append({**outcome.as_json(), "name": place.name, "state_code": place.state_code})
                if outcome.result == "found" and args.apply:
                    write_found(conn, place, outcome)
                blocks_in_a_row = blocks_in_a_row + 1 if outcome.result == "blocked" else 0
                if blocks_in_a_row >= MAX_BLOCKS_IN_A_ROW:
                    logger.warning("{} portals in a row refused us (last: {}); stopping the sweep",
                                   blocks_in_a_row, outcome.detail)
                    break
                if outcome.result == "blocked":
                    logger.warning("{} refused us ({}); this place stays unchecked", outcome.host, outcome.detail)
                errors_in_a_row = errors_in_a_row + 1 if outcome.result == "error" else 0
                if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                    logger.warning("{} places in a row got no answer (last: {}); stopping the sweep",
                                   errors_in_a_row, outcome.detail)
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
    p.add_argument("--include-other-vendors", action="store_true",
                   help="also check places that already have another meeting vendor (Legistar, Granicus, ...), last")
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
