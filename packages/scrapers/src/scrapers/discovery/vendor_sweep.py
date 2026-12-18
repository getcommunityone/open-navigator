"""Find governments' meeting-software portals by sweeping each vendor's own host (#4448).

We mostly find a government's meeting portal from a link on its own website, so a place whose site doesn't link it, or
that has no site on record, stays without agendas and minutes. This sweep works the other way round, as
:mod:`scrapers.discovery.municode_sweep` does for Municode Meetings (#4433): it guesses each city, town and county's
portal address on the vendor's own host and keeps a guess only when the vendor confirms the portal exists and the
address was built from that place's own name and state.

Vendors so far:

- **CivicClerk** (``civicclerk``). A portal is ``<tenant>.portal.civicclerk.com``, and the tenant is the place's name
  with its state on the end: of the 723 portals we found by link on 2026-12-18, 534 cities and towns are
  ``<name><st>`` (``abbevillela``) and 136 counties ``<name>co<st>`` or ``<name>county<st>`` (``adamscowa``). The
  portal page is the same for every name, but the tenant's API (``<tenant>.api.civicclerk.com/v1/Events``) answers
  404 for a tenant that doesn't exist, so one small API read settles each guess.

How a guess is judged:

1. **The vendor says the portal exists** (an API answer with a list of events, even an empty one). A 404 is a miss.
2. **The address is this place's.** An exact guess is the place's whole name and state, so it is the place's unless
   another government in the state has the same name; then the one with a population on record owns it, as in
   #4433, and otherwise it goes to the report for a person, never to a place. A shortened guess ("Agawam Town" ->
   ``agawamma``) also needs the portal's own events to name the government ("Town of Agawam"), or it goes to the report.
   So does a portal whose events are a school board's (``hanovercova`` is Hanover County Public Schools).

Rules (AGENTS.md "Scraping", "Public meeting platforms"): we identify as ``open-navigator``; one request at a time to
the vendor, ``--gap`` seconds apart (2 s by default), because every tenant is one service; no login and no bot check.
The vendor's robots.txt is one file for every tenant (checked 2026-12-18: the same file for a real and a made-up
tenant), so it is read once at the start and the sweep stops if it disallows us. A 403, 429 or bot check stops the
sweep, and so do 10 places in a row with no answer.

A found portal is written to ``bronze.bronze_jurisdiction_meeting_source`` with ``found_on = '<vendor>_sweep'``, and
the meeting-source survey keeps it when it surveys the place again. Every place settled in a run that writes goes to
``data/cache/vendor_sweep/<vendor>/checked.jsonl``, and a re-run skips it (``--recheck`` to try again).

Order is best first (AGENTS.md, Big jobs): places with no meeting vendor, counties and cities by population, then
towns. Time ``--limit 50 --dry-run`` before a full run.

Usage::

    python -m scrapers.discovery.vendor_sweep --vendor civicclerk --limit 50 --dry-run   # time a sample, write nothing
    python -m scrapers.discovery.vendor_sweep --vendor civicclerk --states AL,GA          # two states
    python -m scrapers.discovery.vendor_sweep --vendor civicclerk                        # every place, resumable
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from loguru import logger

from scrapers.discovery.meeting_source_fingerprints import challenge_reason
from scrapers.discovery.municode_sweep import (
    OTHER_VENDORS,
    Guess,
    Pacer,
    Place,
    _alnum,
    _owner,
    base_name,
    checked_ids,
    core_name,
    name_index,
)
from scrapers.discovery.survey_meeting_sources import Government, names_government
from scrapers.platforms.http import ROBOT_NAME, USER_AGENT, parse_robots, robots_allows

TABLE = "bronze.bronze_jurisdiction_meeting_source"
DEFAULT_GAP_S = 2.0
TIMEOUT_S = 20.0
MAX_ERRORS_IN_A_ROW = 10
_SUFFIX = re.compile(r"\s+(city|town|village|borough|township)$", re.IGNORECASE)
# A tenant can be the place's school board (``hanovercova`` is Hanover County Public Schools): its events say so.
_SCHOOL = re.compile(
    r"\b(school board|board of education|public schools|school district|board of trustees)\b", re.IGNORECASE
)


def cache_dir() -> Path:
    root = Path(os.getenv("OPEN_NAVIGATOR_ROOT") or Path(__file__).resolve().parents[5])
    return root / "data" / "cache" / "vendor_sweep"


@dataclass(frozen=True)
class Vendor:
    """How to guess, probe and record one vendor's portals."""

    name: str  # the --vendor value
    platform: str  # bronze_jurisdiction_meeting_source.platform
    robots_url: str  # the robots.txt every tenant shares
    guesses: Callable[[Place], list[Guess]]  # Guess.host holds the tenant
    probe_url: Callable[[str], str]
    portal_url: Callable[[str], str]
    # The portal's own words when the answer says it exists; None when it says there is no such portal.
    read: Callable[[httpx.Response], str | None]

    @property
    def found_on(self) -> str:
        return f"{self.name}_sweep"


# ------------------------------------------------------------------------------------------------------ CivicClerk


def civicclerk_guesses(place: Place) -> list[Guess]:
    """Tenant names to try, most likely first; every one ends in the state, as the known portals do."""
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    names: list[tuple[str, str]] = []
    if place.is_county:
        names += [(f"{base}co{st}", "exact"), (f"{base}county{st}", "exact")]
        if st == "la":
            names.append((f"{base}parish{st}", "exact"))
    else:
        names.append((f"{base}{st}", "exact"))
        plain = _alnum(_SUFFIX.sub("", core_name(place)))
        if plain and plain != base:
            names.append((f"{plain}{st}", "first_word"))
    seen: set[str] = set()
    out: list[Guess] = []
    for tenant, kind in names:
        if tenant not in seen:
            seen.add(tenant)
            out.append(Guess(tenant, kind))
    return out


def civicclerk_read(resp: httpx.Response) -> str | None:
    """The events' own words when the tenant exists; None for a 404 (no such tenant)."""
    if resp.status_code == 404:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise VendorError("not JSON") from exc
    events = data.get("value") if isinstance(data, dict) else None
    if not isinstance(events, list):
        raise VendorError("no event list")
    words: list[str] = []
    for e in events:
        if not isinstance(e, dict):
            continue
        words += [str(e.get(k) or "") for k in ("eventName", "eventDescription", "eventNotice", "categoryName", "agendaName")]
        loc = e.get("eventLocation")
        if isinstance(loc, dict):
            words += [str(loc.get(k) or "") for k in ("address1", "city", "state")]
    return " ".join(w for w in words if w)


CIVICCLERK = Vendor(
    name="civicclerk",
    platform="civicclerk",
    robots_url="https://tuscaloosaal.api.civicclerk.com/robots.txt",
    guesses=civicclerk_guesses,
    probe_url=lambda tenant: f"https://{tenant}.api.civicclerk.com/v1/Events?$top=3",
    portal_url=lambda tenant: f"https://{tenant}.portal.civicclerk.com/",
    read=civicclerk_read,
)

VENDORS: dict[str, Vendor] = {v.name: v for v in (CIVICCLERK,)}


# --------------------------------------------------------------------------------------------------------- judging


class VendorError(Exception):
    """The vendor answered, but not in a way that says yes or no."""


class VendorBlocked(Exception):
    """A 403, 429 or bot check: stop the sweep."""


@dataclass
class Outcome:
    jurisdiction_id: str
    result: str  # found | none | ambiguous | error | blocked
    tenant: str | None = None
    tried: list[str] | None = None
    detail: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {
            "jurisdiction_id": self.jurisdiction_id, "result": self.result, "tenant": self.tenant,
            "tried": self.tried or [], "detail": self.detail,
            "checked_at": datetime.now(UTC).isoformat(timespec="seconds"),
        }


def _government(place: Place, name: str | None = None) -> Government:
    return Government(place.jurisdiction_id, place.geoid, name or place.name, place.state_code, "",
                      place.jurisdiction_type)


def judge(place: Place, guess: Guess, text: str, index: dict[tuple[str, bool, str], list[Place]]) -> tuple[str, str]:
    """(result, why) for a guess the vendor says exists."""
    named = names_government(text, _government(place))
    if _SCHOOL.search(text) and not named:
        return "ambiguous", "the portal's events are a school board's"
    if guess.kind == "first_word":
        plain = _alnum(_SUFFIX.sub("", core_name(place)))
        rivals = [r for r in index.get((place.state_code, False, plain), []) if r.jurisdiction_id != place.jurisdiction_id]
        if rivals:
            return "ambiguous", f"shortened name; {len(rivals)} other government(s) in {place.state_code} are called that"
        # "Agawam Town" is named "Town of Agawam" on its own pages.
        named = named or names_government(text, _government(place, _SUFFIX.sub("", core_name(place))))
        if not named:
            return "ambiguous", "shortened name, and the portal's events don't name the government"
        return "found", "shortened name, and the portal's events name the government"
    rivals = index.get((place.state_code, place.is_county, base_name(place)), [])
    others = {r.jurisdiction_id for r in rivals} - {place.jurisdiction_id}
    if others and not _owner(place, rivals):
        return "ambiguous", f"{len(others)} other government(s) in {place.state_code} share this name"
    return "found", "the address is the place's own name and state" + ("; its events name it" if named else "")


async def probe(client: httpx.AsyncClient, vendor: Vendor, tenant: str) -> str | None:
    url = vendor.probe_url(tenant)
    try:
        resp = await client.get(url)
    except httpx.HTTPError as exc:
        raise VendorError(repr(exc)[:200]) from exc
    ctype = resp.headers.get("content-type", "")
    reason = challenge_reason(resp.text if "html" in ctype else "", resp.status_code)
    if resp.status_code in (403, 429) or reason:
        raise VendorBlocked(f"{url}: {reason or resp.status_code}")
    return vendor.read(resp)


async def check_place(
    place: Place, vendor: Vendor, client: httpx.AsyncClient, pacer: Pacer, index: dict[tuple[str, bool, str], list[Place]],
) -> Outcome:
    tried: list[str] = []
    last: Outcome | None = None
    for g in vendor.guesses(place):
        await pacer.wait()
        tried.append(g.host)
        try:
            text = await probe(client, vendor, g.host)
        except VendorBlocked as exc:
            return Outcome(place.jurisdiction_id, "blocked", g.host, tried, str(exc)[:300])
        except VendorError as exc:
            return Outcome(place.jurisdiction_id, "error", g.host, tried, str(exc)[:300])
        if text is None:
            continue
        result, why = judge(place, g, text, index)
        logger.info("{} ({}): {} {} ({})", place.name, place.state_code, g.host, result, why)
        if result == "found":
            return Outcome(place.jurisdiction_id, result, g.host, tried, why)
        last = Outcome(place.jurisdiction_id, result, g.host, tried, why)
    return last or Outcome(place.jurisdiction_id, "none", None, tried)


# ------------------------------------------------------------------------------------------------------- warehouse


def select_places(
    every: Sequence[Place], platforms: dict[str, set[str]], vendor: Vendor,
    states: Sequence[str] = (), include_other_vendors: bool = False,
) -> list[Place]:
    """The places to check, best first. A place already on this vendor is never checked; a place on another vendor
    only with ``include_other_vendors``, and last."""
    wanted = {s.upper() for s in states}
    others = set(OTHER_VENDORS) - {vendor.platform}
    todo = [
        p for p in every
        if vendor.platform not in platforms.get(p.jurisdiction_id, set())
        and (not wanted or p.state_code in wanted)
        and (include_other_vendors or not platforms.get(p.jurisdiction_id, set()) & others)
    ]
    todo.sort(key=lambda p: (bool(platforms.get(p.jurisdiction_id, set()) & others),
                             p.jurisdiction_type == "town", -(p.population or 0), p.state_code, p.name))
    return todo


def load_places(cur: Any, vendor: Vendor, states: Sequence[str] = (), include_other_vendors: bool = False,
                ) -> tuple[list[Place], list[Place]]:
    cur.execute(
        "SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, name, state_code, jurisdiction_type, geoid, population "
        "FROM public.jurisdictions WHERE jurisdiction_type IN ('city', 'town', 'county') AND is_government "
        "AND state_code IS NOT NULL ORDER BY jurisdiction_id"
    )
    every = [Place(r[0], r[1], r[2], r[3], r[4], r[5]) for r in cur.fetchall()]
    cur.execute(f"SELECT DISTINCT jurisdiction_id, platform FROM {TABLE} WHERE platform = ANY(%s)",
                (sorted(set(OTHER_VENDORS) | {vendor.platform}),))
    platforms: dict[str, set[str]] = defaultdict(set)
    for jid, platform in cur.fetchall():
        platforms[jid].add(platform)
    return every, select_places(every, platforms, vendor, states, include_other_vendors)


def write_found(conn: Any, vendor: Vendor, place: Place, tenant: str) -> None:
    """Record the portal. Insert or update only: rows the survey wrote are left as they are."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {TABLE} (jurisdiction_id, geoid, state_code, jurisdiction_type, platform, url, media, "
                "found_on, surveyed_at) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now()) "
                "ON CONFLICT (jurisdiction_id, platform, url) DO UPDATE SET media = EXCLUDED.media, "
                "found_on = EXCLUDED.found_on, surveyed_at = EXCLUDED.surveyed_at",
                (place.jurisdiction_id, place.geoid, place.state_code,
                 "county" if place.is_county else "municipality", vendor.platform, vendor.portal_url(tenant),
                 "documents", vendor.found_on),
            )
    except Exception:
        conn.rollback()
        raise
    conn.commit()


async def robots_allow(client: httpx.AsyncClient, vendor: Vendor) -> bool:
    resp = await client.get(vendor.robots_url)
    parser = parse_robots(vendor.robots_url, resp.status_code, resp.text)
    return robots_allows(parser, vendor.probe_url("example"), ROBOT_NAME)


async def sweep(args: argparse.Namespace, conn: Any, client: httpx.AsyncClient | None = None) -> dict[str, Any]:
    vendor = VENDORS[args.vendor]
    with conn.cursor() as cur:
        every, todo = load_places(cur, vendor, parse_states(args.states), args.include_other_vendors)
    index = name_index(every)
    out_dir = Path(args.out_dir) / vendor.name
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "checked.jsonl"
    done = set() if args.recheck else checked_ids(log_path)
    todo = [p for p in todo if p.jurisdiction_id not in done]
    if args.limit:
        todo = todo[: args.limit]
    requests = sum(len(vendor.guesses(p)) for p in todo)
    logger.info("{}: {:,} places, {:,} requests at most, about {:.1f} hours at {}s apart",
                vendor.name, len(todo), requests, requests * args.gap / 3600, args.gap)
    tally: Counter = Counter()
    found: list[dict[str, Any]] = []
    started = time.monotonic()
    own = client is None
    client = client or httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S, follow_redirects=False)
    try:
        if not await robots_allow(client, vendor):
            logger.warning("{}'s robots.txt disallows us; stopping", vendor.name)
            return {"checked": 0, "by_result": {}, "found": [], "stopped": "robots"}
        pacer = Pacer(args.gap)
        errors_in_a_row = 0
        with log_path.open("a") as log:
            for i, place in enumerate(todo, 1):
                outcome = await check_place(place, vendor, client, pacer, index)
                tally[outcome.result] += 1
                if not args.dry_run and outcome.result not in ("blocked", "error"):
                    log.write(json.dumps(outcome.as_json()) + "\n")
                    log.flush()
                if outcome.result in ("found", "ambiguous"):
                    found.append({**outcome.as_json(), "name": place.name, "state_code": place.state_code})
                if outcome.result == "found" and not args.dry_run and outcome.tenant:
                    write_found(conn, vendor, place, outcome.tenant)
                if outcome.result == "blocked":
                    logger.warning("{} answered with a block ({}); stopping the sweep", vendor.name, outcome.detail)
                    break
                errors_in_a_row = errors_in_a_row + 1 if outcome.result == "error" else 0
                if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                    logger.warning("{} places in a row got no answer (last: {}); stopping", errors_in_a_row, outcome.detail)
                    break
                if i % 100 == 0:
                    rate = i / max(time.monotonic() - started, 1) * 3600
                    logger.info("[{:,}/{:,}] {} — {:,.0f} places an hour", i, len(todo), dict(tally), rate)
    finally:
        if own:
            await client.aclose()
    elapsed = time.monotonic() - started
    checked = sum(tally.values())
    summary = {
        "vendor": vendor.name, "checked": checked, "by_result": dict(tally), "found": found,
        "dry_run": bool(args.dry_run), "seconds": round(elapsed, 1),
        "places_an_hour": round(checked / elapsed * 3600) if elapsed and checked else None,
    }
    report = out_dir / f"sweep-{datetime.now():%Y%m%d-%H%M%S}.json"
    report.write_text(json.dumps(summary, indent=2))
    logger.success("{} — report {}", dict(tally), report)
    return summary


def parse_states(value: str | None) -> list[str]:
    return [s.strip().upper() for s in (value or "").split(",") if s.strip()]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--vendor", required=True, choices=sorted(VENDORS))
    p.add_argument("--states", help="only these states, comma-separated (AL,GA)")
    p.add_argument("--limit", type=int, default=0, help="check at most this many places")
    p.add_argument("--gap", type=float, default=DEFAULT_GAP_S, help="seconds between requests to the vendor")
    p.add_argument("--recheck", action="store_true", help="check places already in checked.jsonl again")
    p.add_argument("--include-other-vendors", action="store_true",
                   help="also check places that already have another meeting vendor, last")
    p.add_argument("--dry-run", action="store_true", help="write nothing: no warehouse rows, no checked list")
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
