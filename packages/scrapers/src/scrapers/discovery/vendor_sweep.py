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
- **eScribe** (``escribe``). A portal is ``pub-<tenant>.escribemeetings.com``, and the tenant is often the bare name
  (``pub-orinda``, ``pub-richmond``), sometimes with the state (``pub-marvinnc``, ``pub-alamance-nc``) or "city of"
  (``pub-cityofbaraboo``). A made-up name has no DNS record, so a guess costs a DNS lookup and no web request; a name
  that resolves is read once, and its page must name the government and its state ("City of Orinda", "Orinda, CA"),
  because a bare name is shared by places in many states.
- **Legistar** (``legistar``). A portal is ``<tenant>.legistar.com/``. We do not sweep ``webapi.legistar.com``,
  which returns HTTP 403 (Akamai "Access Denied") for unknown tenants. A made-up portal name returns HTTP 200 with
  ``"Invalid parameters!"`` instead of a 404 or DNS miss, so each guess is read once on the portal host and its page
  text must name the government and its state.
- **PrimeGov** (``primegov``). A portal is ``<tenant>.primegov.com/public/portal``. Unknown tenants fail DNS cleanly
  (``dns_first=True``). ``robots.txt`` disallows ``*``; the owner approved sweeping PrimeGov (2026-12-19, #4448), so
  ``respect_robots_disallow=False``. Any ``Crawl-delay``, 403/429 or bot check is still honoured, and redirects/logins
  are skipped.
- **Granicus** (``granicus``). A portal archive is ``<tenant>.granicus.com/ViewPublisher.php?view_id=1``. Unknown
  tenants return HTTP 404 (``core/error/NotFound.aspx``), and ``/`` on some tenants redirects to ``/account/login``.
  ``robots.txt`` disallows ``*`` with ``Crawl-delay: 10`` for named search engines; the owner approved sweeping Granicus
  (2026-12-19, #4448), so ``respect_robots_disallow=False``. ``Crawl-delay`` (10 s) is still honoured, we never log in,
  and login pages or redirects are never recorded as portals.

How a guess is judged:

1. **The vendor says the portal exists** (an API answer with a list of events, even an empty one; or, for Legistar,
   PrimeGov and Granicus, a 200 HTML portal page rather than a stub, error, or login page). A 404 is a miss.
2. **The address is this place's** (CivicClerk). An exact guess is the place's whole name and state, so it is the place's unless
   another government in the state has the same name; then the one with a population on record owns it, as in
   #4433, and otherwise it goes to the report for a person, never to a place. A shortened guess ("Agawam Town" ->
   ``agawamma``) also needs the portal's own events to name the government ("Town of Agawam"), or it goes to the report.
   So does a portal whose events are a school board's (``hanovercova`` is Hanover County Public Schools).
3. **The page names the place and its state** (eScribe, Legistar, PrimeGov, Granicus), and the address carries no other state. A county page
   that is its schools' ("Gloucester County Public Schools") doesn't count as naming the county.

Rules (AGENTS.md "Scraping", "Public meeting platforms"): we identify as ``open-navigator``; one request at a time to
the vendor, ``--gap`` seconds apart (2 s by default, or the vendor's ``Crawl-delay`` when larger), because every tenant is one service; no login and no bot check.
CivicClerk's robots.txt is one file for every tenant (checked 2026-12-18: the same file for a real and a made-up
tenant), so it is read once at the start and the sweep stops if it disallows us; Legistar's robots.txt returned 404
(checked 2026-12-18 on ``seattle.legistar.com/robots.txt``: no restrictions, no Crawl-delay) and is checked once at
the start too; eScribe's is read for each portal host that resolves, and a host whose robots.txt disallows us is
skipped. PrimeGov and Granicus have ``respect_robots_disallow=False`` (owner, 2026-12-19, #4448) while still reading
robots.txt for ``Crawl-delay`` and stopping on 403/429/bot checks. A 403, 429 or bot check stops the sweep, and so do 10 places in a row with no answer.

A found portal is written to ``bronze.bronze_jurisdiction_meeting_source`` with ``found_on = '<vendor>_sweep'``, and
the meeting-source survey keeps it when it surveys the place again. Every place settled in a run that writes goes to
``data/cache/vendor_sweep/<vendor>/checked.jsonl``, and a re-run skips it (``--recheck`` to try again).

Order is best first (AGENTS.md, Big jobs): places with no meeting vendor, counties and cities by population, then
towns. ``--needs-agendas`` cuts the list to places we hold recordings for but no agenda or minutes, most recordings
first. Time ``--limit 50 --dry-run`` before a full run.

Usage::

    python -m scrapers.discovery.vendor_sweep --vendor civicclerk --limit 50 --dry-run   # time a sample, write nothing
    python -m scrapers.discovery.vendor_sweep --vendor civicclerk --states AL,GA          # two states
    python -m scrapers.discovery.vendor_sweep --vendor civicclerk                        # every place, resumable
"""

from __future__ import annotations

import argparse
import asyncio
import html
import json
import os
import re
import socket
import time
from collections import Counter, defaultdict, deque
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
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
from scrapers.discovery.scrape_http import _direct_get
from scrapers.discovery.survey_meeting_sources import (
    STATE_NAMES,
    Government,
    names_government,
    names_state,
    vendor_host_agrees_with_state,
)
from scrapers.net.direct import direct_interface
from scrapers.platforms.http import (
    _SEARCH_ENGINES,
    ROBOT_NAME,
    USER_AGENT,
    parse_robots,
    robots_allows,
    robots_crawl_delay,
)
from scrapers.state_directories.crawl import is_government_host

TABLE = "bronze.bronze_jurisdiction_meeting_source"
DEFAULT_GAP_S = 2.0
TIMEOUT_S = 20.0
MAX_ERRORS_IN_A_ROW = 10
REFUSALS_OF_LAST = 20
DNS_OVER_HTTPS = "https://cloudflare-dns.com/dns-query"
DNS_GAP_S = 0.05  # between DNS lookups; they go to our resolver, not the vendor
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
    # A guess is looked up in DNS first; a name with no record is a miss and no web request is sent.
    dns_first: bool = False
    # Each portal host has its own robots.txt (read once per host), instead of one file for the vendor.
    robots_per_host: bool = False
    # The page must name the government and its state (the address alone doesn't say which place it is).
    page_names_place: bool = False
    # The vendor's portal page names no government at all (San Antonio's says "Search - PrimeGov Portal"), so the address
    # is judged instead: the place's name with its state, or a name only one large place has.
    page_is_silent: bool = False
    # The host came from the government's own website_url record (not a guessed tenant name).
    trust_own_site: bool = False
    # Honour robots.txt Disallow rules. False only where the owner approved sweeping (2026-12-19, #4448);
    # Crawl-delay and 403/429/bot-check stops are still honoured either way.
    respect_robots_disallow: bool = True

    def host(self, tenant: str) -> str:
        return httpx.URL(self.probe_url(tenant)).host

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

# --------------------------------------------------------------------------------------------------------- eScribe


def escribe_guesses(place: Place) -> list[Guess]:
    """Tenant names to try, most likely first. All are judged by the page, so every kind is ``exact``."""
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    if place.is_county:
        names = [f"{base}county", base, f"{base}{st}", f"{base}-{st}", f"{base}county{st}"]
    else:
        lead = "townof" if place.jurisdiction_type == "town" else "cityof"
        names = [base, f"{base}{st}", f"{lead}{base}"]
    out: list[Guess] = []
    for n in names:
        if all(g.host != f"pub-{n}" for g in out):
            out.append(Guess(f"pub-{n}", "exact"))
    return out


def escribe_read(resp: httpx.Response) -> str | None:
    """The page's text when it is a portal; None for a 404 or a redirect away."""
    if resp.status_code == 404 or 300 <= resp.status_code < 400:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    return re.sub(r"<[^>]+>", " ", resp.text)


ESCRIBE = Vendor(
    name="escribe",
    platform="escribe",
    robots_url="",
    guesses=escribe_guesses,
    probe_url=lambda tenant: f"https://{tenant}.escribemeetings.com/",
    portal_url=lambda tenant: f"https://{tenant}.escribemeetings.com/",
    read=escribe_read,
    dns_first=True,
    robots_per_host=True,
    page_names_place=True,
)

# -------------------------------------------------------------------------------------------------------- Legistar


def legistar_guesses(place: Place) -> list[Guess]:
    """Tenant names to try on ``<tenant>.legistar.com``, most likely first.

    ``webapi.legistar.com`` returns Akamai 403 for unknown tenants, so we probe the portal host directly.
    Every guess is judged by the page text (``page_names_place=True``), so every kind is ``exact``.
    """
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    if place.is_county:
        names = [f"{base}county", base, f"{base}{st}", f"{base}county{st}", f"countyof{base}"]
    else:
        lead = "townof" if place.jurisdiction_type == "town" else "cityof"
        names = [base, f"{base}{st}", f"{base}-{st}", f"{lead}{base}"]
    seen: set[str] = set()
    out: list[Guess] = []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(Guess(n, "exact"))
    return out


def legistar_read(resp: httpx.Response) -> str | None:
    """The page's readable text when it is a portal; None for 404, 3xx, or the ``Invalid parameters!`` stub."""
    if resp.status_code == 404 or 300 <= resp.status_code < 400:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", resp.text, flags=re.IGNORECASE | re.DOTALL)
    text = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())
    if not text or (len(text) < 200 and "invalid parameters" in text.lower()):
        return None
    return text


LEGISTAR = Vendor(
    name="legistar",
    platform="legistar",
    robots_url="https://seattle.legistar.com/robots.txt",
    guesses=legistar_guesses,
    probe_url=lambda tenant: f"https://{tenant}.legistar.com/",
    portal_url=lambda tenant: f"https://{tenant}.legistar.com/",
    read=legistar_read,
    page_names_place=True,
)

# -------------------------------------------------------------------------------------- CivicPlus Agenda Center

_SKIP_OWN_SITE_HOSTS = frozenset({
    "facebook.com", "www.facebook.com", "instagram.com", "www.instagram.com",
    "twitter.com", "www.twitter.com", "x.com", "www.x.com", "wikipedia.org",
    "en.wikipedia.org", "youtube.com", "www.youtube.com", "nextdoor.com",
})
_CIVICPLUS_MARKER_RE = re.compile(
    r"/AgendaCenter/ViewFile/(?:Agenda|Minutes)/_\d{8}-\d+|catAgendaRow|cp-Agenda",
    re.IGNORECASE,
)


def civicplus_guesses(place: Place) -> list[Guess]:
    """Return the government's own website host (single probe: ``https://<host>/AgendaCenter``)."""
    raw = (place.website_url or "").strip()
    if not raw:
        return []
    try:
        parsed = httpx.URL(raw if "//" in raw else f"https://{raw}")
    except httpx.InvalidURL:
        return []
    host = (parsed.host or "").lower().rstrip(".")
    if not host or "." not in host or host in _SKIP_OWN_SITE_HOSTS:
        return []
    if any(
        host.endswith(f".{skip}")
        for skip in ("facebook.com", "instagram.com", "twitter.com", "x.com", "wikipedia.org", "youtube.com", "nextdoor.com")
    ):
        return []
    return [Guess(host, "exact")]


def civicplus_read(resp: httpx.Response) -> str | None:
    """Confirm real CivicPlus Agenda Center markup; return None for 404, redirects, or soft-404 pages."""
    if resp.status_code == 404 or 300 <= resp.status_code < 400:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    raw = resp.text
    low = raw.lower()
    has_marker = bool(_CIVICPLUS_MARKER_RE.search(raw)) or ("cat-listing" in low and "civicplus" in low)
    if not has_marker:
        return None
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


CIVICPLUS = Vendor(
    name="civicplus_agenda_center",
    platform="civicplus_agenda_center",
    robots_url="",
    guesses=civicplus_guesses,
    probe_url=lambda host: f"https://{host}/AgendaCenter",
    portal_url=lambda host: f"https://{host}/AgendaCenter",
    read=civicplus_read,
    robots_per_host=True,
    trust_own_site=True,
)

# --------------------------------------------------------------------------------------------- PrimeGov / Granicus

_LOGIN_PATH = re.compile(r"/(?:account/)?login|notfound\.aspx", re.IGNORECASE)
_LOGIN_FORM_ACTION = re.compile(r"action=[\"'][^\"']*/(?:account/)?login", re.IGNORECASE)
_PASSWORD_INPUT = re.compile(r"<input[^>]+type=[\"']password[\"']", re.IGNORECASE)
_ERROR_STUB = re.compile(
    r"not found|invalid view|view not found|error occurred|page cannot be found",
    re.IGNORECASE,
)
_PRIMEGOV_PORTAL_MARKER = re.compile(r"public/portal|agenda|minutes|meeting", re.IGNORECASE)
_GRANICUS_ARCHIVE_MARKER = re.compile(
    r"ViewPublisher\.php|ViewPublisherRSS\.php|AgendaViewer\.php|MinutesViewer\.php|MediaPlayer\.php|view_id=",
    re.IGNORECASE,
)


def _strip_html(raw: str) -> str:
    body = re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", raw, flags=re.IGNORECASE | re.DOTALL)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


def _response_path(resp: httpx.Response) -> str:
    try:
        return resp.url.path
    except RuntimeError:
        return ""


def primegov_guesses(place: Place) -> list[Guess]:
    """Tenant names to try on ``<tenant>.primegov.com``, most likely first.

    Unknown tenants fail DNS cleanly (``dns_first=True``). Every guess is judged by the portal
    page text (``page_names_place=True``), so every kind is ``exact``.
    """
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    if place.is_county:
        names = [f"{base}county", base, f"{base}{st}", f"{base}co{st}", f"{base}county{st}"]
    else:
        lead = "townof" if place.jurisdiction_type == "town" else "cityof"
        names = [base, f"{base}{st}", f"{base}-{st}", f"{lead}{base}"]
    seen: set[str] = set()
    out: list[Guess] = []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(Guess(n, "exact"))
    return out


def primegov_read(resp: httpx.Response) -> str | None:
    """Readable text of ``/public/portal``; None for 404, redirects, login pages, or empty/error stubs."""
    if resp.status_code == 404 or 300 <= resp.status_code < 400:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    if _LOGIN_PATH.search(_response_path(resp)):
        return None
    raw = resp.text
    if _LOGIN_FORM_ACTION.search(raw):
        return None
    text = _strip_html(raw)
    if not text:
        return None
    if len(text) < 300 and _ERROR_STUB.search(text):
        return None
    if _PASSWORD_INPUT.search(raw) and not _PRIMEGOV_PORTAL_MARKER.search(raw):
        return None
    return text


PRIMEGOV = Vendor(
    name="primegov",
    platform="primegov",
    robots_url="",
    guesses=primegov_guesses,
    probe_url=lambda tenant: f"https://{tenant}.primegov.com/public/portal",
    portal_url=lambda tenant: f"https://{tenant}.primegov.com/public/portal",
    read=primegov_read,
    dns_first=True,
    robots_per_host=True,
    page_names_place=True, page_is_silent=True,
    respect_robots_disallow=False,  # owner, 2026-12-19, #4448
)


def granicus_guesses(place: Place) -> list[Guess]:
    """Tenant names to try on ``<tenant>.granicus.com``, most likely first.

    Unknown tenants return HTTP 404 (not a DNS miss). Every guess is judged by the
    ``ViewPublisher.php?view_id=1`` page text (``page_names_place=True``), so every kind is ``exact``.
    """
    st = place.state_code.lower()
    base = base_name(place)
    if not base or not st:
        return []
    if place.is_county:
        names = [f"{base}county", base, f"{base}{st}", f"{base}county{st}", f"{base}co{st}"]
    else:
        lead = "townof" if place.jurisdiction_type == "town" else "cityof"
        tail = "town" if place.jurisdiction_type == "town" else "city"
        names = [base, f"{base}{st}", f"{base}-{st}", f"{base}{tail}", f"{lead}{base}"]
    seen: set[str] = set()
    out: list[Guess] = []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(Guess(n, "exact"))
    return out


def granicus_read(resp: httpx.Response) -> str | None:
    """Readable text of ``ViewPublisher.php?view_id=1``; None for 404, redirects, login pages, or error stubs."""
    if resp.status_code == 404 or 300 <= resp.status_code < 400:
        return None
    if resp.status_code != 200:
        raise VendorError(f"HTTP {resp.status_code}")
    if _LOGIN_PATH.search(_response_path(resp)):
        return None
    raw = resp.text
    if _LOGIN_FORM_ACTION.search(raw):
        return None
    text = _strip_html(raw)
    if not text:
        return None
    if len(text) < 300 and _ERROR_STUB.search(text):
        return None
    if _PASSWORD_INPUT.search(raw) and not _GRANICUS_ARCHIVE_MARKER.search(raw):
        return None
    return text


GRANICUS = Vendor(
    name="granicus",
    platform="granicus",
    robots_url="https://loudoun.granicus.com/robots.txt",
    guesses=granicus_guesses,
    probe_url=lambda tenant: f"https://{tenant}.granicus.com/ViewPublisher.php?view_id=1",
    portal_url=lambda tenant: f"https://{tenant}.granicus.com/ViewPublisher.php?view_id=1",
    read=granicus_read,
    page_names_place=True,
    respect_robots_disallow=False,  # owner, 2026-12-19, #4448
)

VENDORS: dict[str, Vendor] = {
    v.name: v for v in (CIVICCLERK, ESCRIBE, LEGISTAR, CIVICPLUS, PRIMEGOV, GRANICUS)
}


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
    return Government(place.jurisdiction_id, place.geoid, name or place.name, place.state_code,
                      STATE_NAMES.get(place.state_code.upper(), ""), place.jurisdiction_type)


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


def www_twin(resp: httpx.Response, url: str) -> str | None:
    """The host this answer forwards the same page to, when it differs only by ``www.`` (one in four own sites does)."""
    if not 300 <= resp.status_code < 400:
        return None
    asked, to = httpx.URL(url), httpx.URL(url).join(resp.headers.get("location", ""))
    same_page = to.path.rstrip("/").lower() == asked.path.rstrip("/").lower()
    if to.scheme != "https" or not same_page or to.host == asked.host:
        return None
    return to.host if to.host.removeprefix("www.") == asked.host.removeprefix("www.") else None


async def probe(
    client: httpx.AsyncClient, vendor: Vendor, tenant: str, twins: dict[str, str] | None = None,
    get: Callable[[str], Awaitable[httpx.Response]] | None = None,
) -> str | None:
    """The portal page's text, or None. ``twins`` notes the ``www.`` twin a government's own site forwards to."""
    url = vendor.probe_url(tenant)
    try:
        resp = await (get or client.get)(url)
    except httpx.HTTPError as exc:
        raise VendorError(repr(exc)[:200]) from exc
    ctype = resp.headers.get("content-type", "")
    reason = challenge_reason(resp.text if "html" in ctype else "", resp.status_code)
    if resp.status_code in (403, 429) or reason:
        raise VendorBlocked(f"{url}: {reason or resp.status_code}")
    if vendor.trust_own_site and twins is not None and (twin := www_twin(resp, url)):
        twins[tenant] = twin
    return vendor.read(resp)


_SCHOOL_NAME = re.compile(
    r"\b(county|city|town)\s+(public\s+)?(schools?|school district|school board|board of education)\b", re.IGNORECASE
)


def best_known(place: Place, index: dict[tuple[str, bool, str], list[Place]]) -> bool:
    """Whether a bare name can only mean this place: it has at least 50,000 people and ten times those of every other
    government of the same kind and name in the country. Seattle and Detroit are; Erie, Pennsylvania (Colorado has one)
    isn't."""
    others = [
        r.population or 0
        for (_, is_county, base), rivals in index.items()
        if is_county == place.is_county and base == base_name(place)
        for r in rivals
        if r.jurisdiction_id != place.jurisdiction_id
    ]
    return (place.population or 0) >= max(50_000, 10 * max(others, default=0))


#: Words by which a page names some government or school: with any of them, a page isn't silent about whose it is.
_NAMES_SOMEBODY = re.compile(
    r"\b(city|county|town|township|village|borough|parish|municipality|board|commission) of\b"
    r"|\b[\w'.-]+ (county|parish|township|borough)\b|\bschools?\b|\bdistrict\b|\bauthority\b",
    re.IGNORECASE,
)
_PROVINCES = ("Ontario", "Quebec", "Alberta", "British Columbia", "Manitoba", "Saskatchewan", "Nova Scotia", "New Brunswick",
              "Newfoundland")


def names_another_state(text: str, gov: Government) -> bool:
    """Whether the page names a state or province and none of them is this government's."""
    if names_state(text, gov):
        return False
    codes = "|".join(code for code in STATE_NAMES if code != gov.state_code.upper())
    names = "|".join(re.escape(n) for n in (*STATE_NAMES.values(), *_PROVINCES) if n)
    return bool(re.search(rf"\b({names})\b", text) or re.search(rf",\s*({codes})\b", text))


def judge_page(
    place: Place, vendor: Vendor, guess: Guess, text: str, index: dict[tuple[str, bool, str], list[Place]],
) -> tuple[str, str]:
    """(result, why) for a portal page whose address alone doesn't say which place it is (eScribe, Legistar, PrimeGov, Granicus)."""
    gov = _government(place)
    # "Gloucester County Public Schools" names the schools, not the county.
    text = _SCHOOL_NAME.sub(" ", text)
    named = names_government(text, gov) or names_government(text, _government(place, _SUFFIX.sub("", core_name(place))))
    base = base_name(place)
    # "victor" + "ia" is also Victoria: then the address says nothing about the state.
    with_state = (guess.host == f"{base}{'county' if place.is_county else ''}{place.state_code.lower()}"
                  and not any(other == guess.host for _, _, other in index))
    if not named:
        silent = vendor.page_is_silent and not _NAMES_SOMEBODY.search(text)
        if not (silent and (with_state or best_known(place, index))):
            return "rejected", "the page doesn't name the government"
        # "sandiego" could be the city's or the county's, and the page won't say.
        twins = [r for r in index.get((place.state_code, not place.is_county, base), [])
                 if place.is_county or (r.population or 0) >= 50_000]
        if guess.host.removesuffix(place.state_code.lower()) == base and twins:
            return "ambiguous", "the page names nobody, and the address fits a city and a county"
    if names_another_state(text, gov):
        return "rejected", "the page names another state"
    host = vendor.host(guess.host)
    if not vendor_host_agrees_with_state(host, gov):
        return "rejected", "the address carries another state"
    if not (names_state(text, gov) or guess.host.endswith(place.state_code.lower()) or best_known(place, index)):
        return "rejected", f"the page doesn't name {place.state_code}"
    rivals = index.get((place.state_code, place.is_county, base_name(place)), [])
    others = {r.jurisdiction_id for r in rivals} - {place.jurisdiction_id}
    if others and not _owner(place, rivals):
        return "ambiguous", f"{len(others)} other government(s) in {place.state_code} share this name"
    if not named:
        return "found", "the address is the place's own name, and this vendor's page names nobody"
    return "found", "the page names the government and its state"


async def resolve(host: str) -> bool | None:
    """Whether ``host`` has a DNS record. ``None`` when the resolver couldn't tell (a temporary failure).

    The name is looked up fully qualified (a trailing dot): otherwise the resolver also tries it under the local search
    domain (``.lan``), and a missing name then took 10 to 23 seconds instead of 0.01 (2026-12-18).
    """
    domain = ".".join(host.rstrip(".").split(".")[-2:])
    if _gave_up[domain] >= GAVE_UP_TIMES:
        return await resolve_over_https(host)
    try:
        await asyncio.get_running_loop().getaddrinfo(host.rstrip(".") + ".", 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        if exc.errno in (socket.EAI_NONAME, getattr(socket, "EAI_NODATA", socket.EAI_NONAME)):
            return False
        _gave_up[domain] += 1
        return await resolve_over_https(host)
    return True


#: How often our own resolver has given up on a vendor's domain. After a few times its names go straight to the public
#: one, not 10 seconds later; one passing failure doesn't do that.
_gave_up: Counter[str] = Counter()
GAVE_UP_TIMES = 3


async def resolve_over_https(host: str, client: httpx.AsyncClient | None = None) -> bool | None:
    """Ask a public DNS service when this machine's own resolver gives up. It did for every missing PrimeGov name, after
    10 seconds each (2026-12-30), while the public answer is a plain "no such name"."""
    own = client is None
    client = client or httpx.AsyncClient(timeout=10.0)
    try:
        resp = await client.get(DNS_OVER_HTTPS, params={"name": host.rstrip("."), "type": "A"},
                                headers={"accept": "application/dns-json", "User-Agent": USER_AGENT})
        body = resp.json() if resp.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        return None
    finally:
        if own:
            await client.aclose()
    if body.get("Status") == 3:  # NXDOMAIN
        return False
    return bool(body.get("Answer")) if body.get("Status") == 0 else None


@dataclass
class Session:
    """What a run shares across places: the client, the paces, and each host's answer, read once."""

    client: httpx.AsyncClient
    pacer: Pacer
    dns_pacer: Pacer
    resolver: Callable[[str], Any] = resolve
    resolved: dict[str, bool | None] | None = None
    pages: dict[str, str | None] | None = None
    robots: dict[str, bool] | None = None
    home_line_get: Callable[[str], Awaitable[httpx.Response]] | None = None  # a GET outside the VPN, when there is one
    home_line: dict[str, bool] | None = None  # host -> whether the home line was let in

    def __post_init__(self) -> None:
        self.resolved, self.pages, self.robots, self.home_line = {}, {}, {}, {}


def refused(resp: httpx.Response) -> str | None:
    """Why this answer is a refusal (a 403, a 429 or a bot check), or None."""
    html = "html" in resp.headers.get("content-type", "")
    reason = challenge_reason(resp.text if html else "", resp.status_code)
    return reason or (str(resp.status_code) if resp.status_code in (403, 429) else None)


async def own_site_get(s: Session, url: str) -> httpx.Response:
    """GET a page on a government's own site. A 403 or a bot check over the VPN gets one try from the home line (#2555),
    once per host; a host that lets the home line in is read that way from then on. A 429 is never retried."""
    host = httpx.URL(url).host
    if s.home_line_get and s.home_line.get(host):
        return await s.home_line_get(url)
    resp = await s.client.get(url)
    if not s.home_line_get or host in s.home_line or resp.status_code == 429 or not refused(resp):
        return resp
    s.home_line[host] = False
    await s.pacer.wait()
    try:
        again = await s.home_line_get(url)
    except httpx.HTTPError:
        return resp
    if refused(again):
        return again
    s.home_line[host] = True
    return again


def _effective_crawl_delay(parser: Any, vendor: Vendor) -> float:
    """Honour Crawl-delay for our agent; when ignoring Disallow on owner-approved vendors
    (2026-12-19, #4448), also honour Crawl-delay set for named search engines (e.g. Granicus's 10 s)."""
    agents = (ROBOT_NAME,) if vendor.respect_robots_disallow else (ROBOT_NAME, *_SEARCH_ENGINES)
    return max((robots_crawl_delay(parser, a) for a in agents), default=0.0)


MAX_OWN_SITE_DELAY_S = 60.0  # a site that asks for longer waits is left out


async def host_allows(s: Session, vendor: Vendor, tenant: str) -> bool:
    host = vendor.host(tenant)
    if host not in s.robots:
        await s.pacer.wait()
        url = f"https://{host}/robots.txt"
        try:
            resp = await (own_site_get(s, url) if vendor.trust_own_site else s.client.get(url))
        except httpx.HTTPError as exc:
            raise VendorError(f"robots.txt: {exc!r}"[:200]) from exc
        ctype = resp.headers.get("content-type", "")
        reason = challenge_reason(resp.text if "html" in ctype else "", resp.status_code)
        if resp.status_code in (403, 429) or reason:
            raise VendorBlocked(f"{url}: {reason or resp.status_code}")
        parser = parse_robots(url, resp.status_code, resp.text)
        delay = _effective_crawl_delay(parser, vendor)
        if vendor.trust_own_site:  # each host is another government's: its delay is waited here, not set for all
            if delay > MAX_OWN_SITE_DELAY_S:
                s.robots[host] = False
                return False
            if delay > s.pacer.gap:
                await asyncio.sleep(delay - s.pacer.gap)
        elif delay > s.pacer.gap:
            logger.info("{}: honouring Crawl-delay of {}s (raising gap from {}s)", host, delay, s.pacer.gap)
            s.pacer.gap = delay
        # A government's own .gov, .mil or .us site is public record: its Disallow doesn't stop us (owner, #2736).
        if not vendor.respect_robots_disallow or (vendor.trust_own_site and is_government_host(host)):
            s.robots[host] = True
        else:
            s.robots[host] = robots_allows(parser, vendor.probe_url(tenant), ROBOT_NAME)
    return s.robots[host]


async def check_place(
    place: Place, vendor: Vendor, s: Session, index: dict[tuple[str, bool, str], list[Place]],
) -> Outcome:
    tried: list[str] = []
    last: Outcome | None = None
    guesses = vendor.guesses(place)
    twins: dict[str, str] = {}
    for g in guesses:  # grows by one when the place's own site forwards to its www. twin
        tried.append(g.host)
        host = vendor.host(g.host)
        try:
            if vendor.dns_first:
                if host not in s.resolved:
                    await s.dns_pacer.wait()
                    s.resolved[host] = await s.resolver(host)
                if s.resolved[host] is None:
                    return Outcome(place.jurisdiction_id, "error", g.host, tried, "no answer from DNS")
                if not s.resolved[host]:
                    continue
            if vendor.robots_per_host and not await host_allows(s, vendor, g.host):
                logger.info("{}: robots.txt disallows us; skipped", host)
                continue
            if host not in s.pages:
                await s.pacer.wait()
                s.pages[host] = await probe(
                    s.client, vendor, g.host, twins, partial(own_site_get, s) if vendor.trust_own_site else None)
            text = s.pages[host]
            if text is None and (twin := twins.get(g.host)) and twin not in tried:
                guesses.append(Guess(twin, g.kind))
        except VendorBlocked as exc:
            return Outcome(place.jurisdiction_id, "blocked", g.host, tried, str(exc)[:300])
        except VendorError as exc:
            return Outcome(place.jurisdiction_id, "error", g.host, tried, str(exc)[:300])
        if text is None:
            continue
        if vendor.trust_own_site:
            result, why = "found", "CivicPlus AgendaCenter confirmed on the government's own site"
        elif vendor.page_names_place:
            result, why = judge_page(place, vendor, g, text, index)
        else:
            result, why = judge(place, g, text, index)
        logger.info("{} ({}): {} {} ({})", place.name, place.state_code, g.host, result, why)
        if result == "found":
            return Outcome(place.jurisdiction_id, result, g.host, tried, why)
        if result == "ambiguous" or last is None:
            last = Outcome(place.jurisdiction_id, result, g.host, tried, why)
    return last or Outcome(place.jurisdiction_id, "none", None, tried)


# ------------------------------------------------------------------------------------------------------- warehouse


def select_places(
    every: Sequence[Place], platforms: dict[str, set[str]], vendor: Vendor,
    states: Sequence[str] = (), include_other_vendors: bool = False, recordings: dict[str, int] | None = None,
) -> list[Place]:
    """The places to check, best first. A place already on this vendor is never checked; a place on another vendor
    only with ``include_other_vendors``, and last. With ``recordings`` (place -> recorded meetings), only those places
    are checked, the most recordings first."""
    wanted = {s.upper() for s in states}
    others = set(OTHER_VENDORS) - {vendor.platform}
    todo = [
        p for p in every
        if vendor.platform not in platforms.get(p.jurisdiction_id, set())
        and (not wanted or p.state_code in wanted)
        and (include_other_vendors or not platforms.get(p.jurisdiction_id, set()) & others)
    ]
    if recordings is not None:
        todo = [p for p in todo if recordings.get(p.jurisdiction_id)]
        todo.sort(key=lambda p: (-recordings[p.jurisdiction_id], p.state_code, p.name))
        return todo
    todo.sort(key=lambda p: (bool(platforms.get(p.jurisdiction_id, set()) & others),
                             p.jurisdiction_type == "town", -(p.population or 0), p.state_code, p.name))
    return todo


def recordings_without_agendas(cur: Any) -> dict[str, int]:
    """Places we hold recordings for this year but no agenda or minutes at all, with their number of recordings."""
    cur.execute(
        "SELECT m.jurisdiction_id, count(*) FROM public.meeting_source_map m "
        "WHERE m.is_recorded AND m.meeting_date BETWEEN date_trunc('year', current_date)::date AND current_date "
        "AND m.jurisdiction_id NOT IN (SELECT d.jurisdiction_id FROM public.event_meeting_document d "
        "WHERE d.document_type IN ('agenda', 'minutes') AND d.jurisdiction_id IS NOT NULL) GROUP BY 1"
    )
    return {jid: n for jid, n in cur.fetchall()}


def load_places(cur: Any, vendor: Vendor, states: Sequence[str] = (), include_other_vendors: bool = False,
                needs_agendas: bool = False) -> tuple[list[Place], list[Place]]:
    cur.execute(
        "SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, name, state_code, jurisdiction_type, geoid, population, "
        "website_url FROM public.jurisdictions WHERE jurisdiction_type IN ('city', 'town', 'county') AND is_government "
        "AND state_code IS NOT NULL ORDER BY jurisdiction_id"
    )
    every = [Place(r[0], r[1], r[2], r[3], r[4], r[5], r[6] if len(r) > 6 else None) for r in cur.fetchall()]
    cur.execute(f"SELECT DISTINCT jurisdiction_id, platform FROM {TABLE} WHERE platform = ANY(%s)",
                (sorted(set(OTHER_VENDORS) | {vendor.platform}),))
    platforms: dict[str, set[str]] = defaultdict(set)
    for jid, platform in cur.fetchall():
        platforms[jid].add(platform)
    recordings = recordings_without_agendas(cur) if needs_agendas else None
    return every, select_places(every, platforms, vendor, states, include_other_vendors, recordings)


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


async def check_robots(client: httpx.AsyncClient, vendor: Vendor) -> tuple[bool, float]:
    """Read the vendor's shared robots.txt once: return ``(allowed, crawl_delay_s)``.

    Raises :class:`VendorBlocked` on 403/429 or a bot check. When ``vendor.respect_robots_disallow`` is ``False``
    (owner, 2026-12-19, #4448), ``Disallow`` does not stop the sweep, but ``Crawl-delay`` is still returned.
    """
    if not vendor.robots_url:  # read for each host instead
        return True, 0.0
    resp = await client.get(vendor.robots_url)
    ctype = resp.headers.get("content-type", "")
    reason = challenge_reason(resp.text if "html" in ctype else "", resp.status_code)
    if resp.status_code in (403, 429) or reason:
        raise VendorBlocked(f"{vendor.robots_url}: {reason or resp.status_code}")
    parser = parse_robots(vendor.robots_url, resp.status_code, resp.text)
    delay = _effective_crawl_delay(parser, vendor)
    if not vendor.respect_robots_disallow:
        return True, delay
    return robots_allows(parser, vendor.probe_url("example"), ROBOT_NAME), delay


async def robots_allow(client: httpx.AsyncClient, vendor: Vendor) -> bool:
    allowed, _ = await check_robots(client, vendor)
    return allowed


def rejected_ids(path: Path) -> set[str]:
    """Places whose last answer was a portal we turned down: worth asking again when the rule for judging one changes."""
    last: dict[str, str] = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        try:
            row = json.loads(line)
            last[row["jurisdiction_id"]] = row["result"]
        except (ValueError, KeyError):
            continue
    return {jid for jid, result in last.items() if result == "rejected"}


async def sweep(
    args: argparse.Namespace, conn: Any, client: httpx.AsyncClient | None = None, resolver: Callable[[str], Any] = resolve,
) -> dict[str, Any]:
    vendor = VENDORS[args.vendor]
    with conn.cursor() as cur:
        every, todo = load_places(cur, vendor, parse_states(args.states), args.include_other_vendors,
                                  getattr(args, "needs_agendas", False))
    # End the read here: left open for the hours a sweep takes, it blocks every rebuild of the tables it read.
    conn.commit()
    index = name_index(every)
    out_dir = Path(args.out_dir) / vendor.name
    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "checked.jsonl"
    done = set() if args.recheck else checked_ids(log_path)
    if getattr(args, "recheck_rejected", False):
        done -= rejected_ids(log_path)
    todo = [p for p in todo if p.jurisdiction_id not in done]
    if args.limit:
        todo = todo[: args.limit]
    requests = sum(len(vendor.guesses(p)) for p in todo)
    if vendor.dns_first:
        logger.info("{}: {:,} places, {:,} DNS lookups at most, about {:.1f} hours, then a web request per name found",
                    vendor.name, len(todo), requests, requests * (DNS_GAP_S + 0.05) / 3600)
    else:
        logger.info("{}: {:,} places, {:,} requests at most, about {:.1f} hours at {}s apart",
                    vendor.name, len(todo), requests, requests * args.gap / 3600, args.gap)
    tally: Counter = Counter()
    found: list[dict[str, Any]] = []
    started = time.monotonic()
    own = client is None
    client = client or httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S, follow_redirects=False)
    try:
        try:
            allowed, crawl_delay = await check_robots(client, vendor)
        except VendorBlocked as exc:
            logger.warning("{} robots.txt answered with a block ({}); stopping", vendor.name, exc)
            return {"checked": 0, "by_result": {}, "found": [], "stopped": "blocked"}
        if not allowed:
            logger.warning("{}'s robots.txt disallows us; stopping", vendor.name)
            return {"checked": 0, "by_result": {}, "found": [], "stopped": "robots"}
        gap = max(args.gap, crawl_delay)
        if crawl_delay > args.gap:
            logger.info("{}: honouring Crawl-delay of {}s (overriding --gap {}s)", vendor.name, crawl_delay, args.gap)
        session = Session(client, Pacer(gap), Pacer(DNS_GAP_S), resolver)
        if own and vendor.trust_own_site and direct_interface():
            session.home_line_get = lambda url: _direct_get(client, url, {})
        errors_in_a_row = 0
        refusals: deque[bool] = deque(maxlen=REFUSALS_OF_LAST)
        # A site that refused us is settled only if the search doesn't end because every site refuses.
        refused_here: list[str] = []
        with log_path.open("a") as log:
            for i, place in enumerate(todo, 1):
                outcome = await check_place(place, vendor, session, index)
                tally[outcome.result] += 1
                if not args.dry_run and outcome.result not in ("blocked", "error"):
                    log.write(json.dumps(outcome.as_json()) + "\n")
                    log.flush()
                if outcome.result in ("found", "ambiguous"):
                    found.append({**outcome.as_json(), "name": place.name, "state_code": place.state_code})
                if outcome.result == "found" and not args.dry_run and outcome.tenant:
                    write_found(conn, vendor, place, outcome.tenant)
                if outcome.result == "blocked" and vendor.trust_own_site:
                    # Each place is asked on its own site, so a refusal is that site's alone. Settled: not asked again.
                    logger.info("{} ({}): its site refused us ({}); left alone", place.name, place.state_code, outcome.detail)
                    refused_here.append(json.dumps(outcome.as_json()) + "\n")
                elif outcome.result == "blocked":
                    logger.warning("{} answered with a block ({}); stopping the sweep", vendor.name, outcome.detail)
                    break
                if outcome.result == "error":
                    logger.warning("{} ({}): no answer from {} ({})", place.name, place.state_code, outcome.tenant,
                                   outcome.detail)
                # Ten refusals in the last twenty sites are no longer one site's: something is refusing us everywhere.
                refusals.append(outcome.result == "blocked")
                if sum(refusals) >= MAX_ERRORS_IN_A_ROW:
                    logger.warning("{} of the last {} sites refused us; stopping", sum(refusals), len(refusals))
                    refused_here.clear()
                    break
                errors_in_a_row = errors_in_a_row + 1 if outcome.result == "error" else 0
                if errors_in_a_row >= MAX_ERRORS_IN_A_ROW:
                    logger.warning("{} places in a row got no answer (last: {}); stopping", errors_in_a_row, outcome.detail)
                    break
                if i % 100 == 0:
                    rate = i / max(time.monotonic() - started, 1) * 3600
                    logger.info("[{:,}/{:,}] {} — {:,.0f} places an hour", i, len(todo), dict(tally), rate)
            if not args.dry_run:
                log.writelines(refused_here)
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
    p.add_argument("--recheck-rejected", action="store_true", help="also check the places whose portal was turned down")
    p.add_argument("--include-other-vendors", action="store_true",
                   help="also check places that already have another meeting vendor, last")
    p.add_argument("--needs-agendas", action="store_true",
                   help="only places we hold recordings for this year but no agenda or minutes, most recordings first")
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
