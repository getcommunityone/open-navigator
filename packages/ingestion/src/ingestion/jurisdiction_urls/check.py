"""Check each jurisdiction's known website URLs politely and keep the history (#2537).

Run: ``python -m ingestion.jurisdiction_urls.check --states AL --limit 200 [--dry-run] [--resume 30]``

Candidates come from read-only SELECTs on the warehouse; every check is appended to
``bronze.bronze_jurisdiction_url_check`` (never updated, dropped or truncated).
Politeness (AGENTS.md "Scraping"): identifies as ``open-navigator``, honours robots.txt,
one in-flight request per host, at least 2 seconds between requests to a host, and a
403/429 stops that host for the rest of the run.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import html
import re
import time
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from dotenv import load_dotenv
from loguru import logger
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

ROBOTS_TOKEN = "open-navigator"
#: a site that asks for a longer wait than this is left alone
MAX_CRAWL_DELAY_S = 60.0
TIMEOUT_S = 15.0
MIN_HOST_INTERVAL_S = 2.0
MAX_CONCURRENT_HOSTS = 8
BLOCK_STATUSES = frozenset({403, 429})
TABLE = "bronze.bronze_jurisdiction_url_check"
# The source of a check that read the page: the second when the page also names its place and reads like a government's.
PAGE_READ, PAGE_NAMED = "page_read", "page_named"
# A page read over the home line, after the VPN was refused, that failed too. One that worked is saved as any page read.
HOME_LINE = "home_line"

DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    jurisdiction_id text NOT NULL,
    url             text NOT NULL,
    checked_at      timestamptz NOT NULL,
    status_code     integer,
    final_url       text,
    error           text,
    source          text,
    PRIMARY KEY (jurisdiction_id, url, checked_at)
)
"""


@dataclass(frozen=True)
class Candidate:
    jurisdiction_id: str
    url: str
    source: str
    # only for a page read: whose page it should be
    name: str = ""
    kind: str = ""


@dataclass
class CheckResult:
    jurisdiction_id: str
    url: str
    checked_at: datetime
    status_code: int | None
    final_url: str | None
    error: str | None
    source: str

    def as_row(self) -> dict[str, Any]:
        return self.__dict__.copy()


def normalize_url(raw: str | None) -> str | None:
    """Trim and add https:// when the scheme is missing; None if unusable."""
    if not raw:
        return None
    url = raw.strip()
    if not url or " " in url:
        return None
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = "https://" + url.lstrip("/")
    return url if urlsplit(url).hostname else None


def host_of(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def norm_name(name: str | None) -> str:
    n = (name or "").lower()
    n = re.sub(r"^(city|town|village|borough) of ", "", n)
    n = re.sub(r"\s+(city|town|village|borough|county)$", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


class HostThrottle:
    """Per-host serialisation plus a minimum interval between request starts."""

    def __init__(self, min_interval: float = MIN_HOST_INTERVAL_S, clock=time.monotonic):
        self.min_interval = min_interval
        self._clock = clock
        self._last: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def wait_needed(self, host: str) -> float:
        last = self._last.get(host)
        if last is None:
            return 0.0
        return max(0.0, self.min_interval - (self._clock() - last))

    def lock(self, host: str) -> asyncio.Lock:
        return self._locks[host]

    def mark(self, host: str) -> None:
        self._last[host] = self._clock()

    async def acquire_slot(self, host: str, sleep=asyncio.sleep) -> None:
        """Call while holding ``lock(host)``: sleep until the interval has passed."""
        delay = self.wait_needed(host)
        if delay > 0:
            await sleep(delay)
        self.mark(host)


# What the name lookup says when a host has no address.
NO_ADDRESS = re.compile(
    r"errno -[25]\]|name or service not known|no address associated", re.IGNORECASE
)


GOVERNMENT_HOST = re.compile(r"(?:\.gov|\.mil|\.[a-z]{2}\.us)$")

# What a page says about itself once somebody else owns the address. Read in the title and description only, so a council
# page that mentions a casino passes. Most takeovers are Indonesian gambling pages: togel, slot gacor, situs judi.
TAKEN_OVER = {
    "gambling": re.compile(
        r"\b(?:togel|toto ?(?:slot|macau|4d)|slots? ?(?:online|gacor|demo|dana|qris)|slots?[ -]?\d{2,}|slots real money|"
        r"gacor|situs (?:judi|slot|togel|resmi|toto|bandar)|judi (?:online|bola|slot)|bandar (?:judi|togel|slot|resmi|bola)|"
        r"maxwin|sbobet|showbet|bri ?303|sohbet|(?:online|crypto|live) casino|casino (?:online|bonus|games|sites?)|sportsbook|"
        r"betting (?:sites?|odds|tips|bonus)|(?:online|sports) betting (?:site|bonus|platform)|poker online|baccarat|"
        r"nh[aà] c[aá]i|c[aá] c[uư][oợ]c|카지노|토토)\b",
        re.IGNORECASE,
    ),
    "adult": re.compile(
        r"\b(?:porn\w*|xxx (?:videos?|movies?|sex)|escorts? (?:service|agency|girls?)|sex (?:cams?|videos?|toys?)|onlyfans|hentai|phone sex|chat ?lines)\b",
        re.IGNORECASE,
    ),
    "pharmacy or loans": re.compile(r"\b(?:viagra|cialis|payday loans?|loans for bad credit|online pharmacy)\b", re.IGNORECASE),
    "domain for sale": re.compile(
        r"\bdomain(?: name)?\b.{0,80}?\bfor sale\b|\bdomain(?: name)? (?:is |has |may be )?(?:available|expired|parked|parking)\b|"
        r"\bbuy this domain\b|"
        r"\b[\w-]+\.(?:com|org|net|us|info) is for sale\b|\bparked (?:domain|page)\b|\bhugedomains\b",
        re.IGNORECASE,
    ),
    "account suspended": re.compile(r"\b(?:account|site|website|domain) (?:has been |is )?suspended\b", re.IGNORECASE),
}


def page_words(page: str) -> tuple[str, str]:
    """A page's title and description."""

    def clean(found: re.Match | None) -> str:
        return " ".join(html.unescape(found[1]).split()) if found else ""

    title = clean(re.search(r"<title[^>]*>(.*?)</title>", page, re.IGNORECASE | re.DOTALL))
    about = ""
    for tag in re.findall(r"<meta\b[^>]*>", page, re.IGNORECASE):
        if re.search(r"""(?:name|property)\s*=\s*["']?(?:og:)?description\b""", tag, re.IGNORECASE):
            # up to the same kind of quote that opened it, so an apostrophe doesn't cut it short
            found = re.search(r"""content\s*=\s*(?:"([^"]*)"|'([^']*)')""", tag, re.IGNORECASE)
            if found:
                about = f"{about} {' '.join(html.unescape(found[1] or found[2] or '').split())}".strip()
    return title, about


def taken_over(page: str) -> str | None:
    """Why this page can't be a government's, or None."""
    title, about = page_words(page)
    words = f"{title} {about}"
    for why, pattern in TAKEN_OVER.items():
        if pattern.search(words):
            return why
    letters = [c for c in title if c.isalpha()]
    if len(letters) > 5 and sum(ord(c) > 0x2FF for c in letters) > len(letters) / 2:
        return "title in another alphabet"
    return None


# A page that asks whether we are a browser. We never pass one, so the page behind it was not read.
BOT_CHECK = re.compile(
    r"^(?:one moment, please|just a moment|attention required|checking your browser|verify(?:ing)? you are human|"
    r"are you a robot|security check|access denied)",
    re.IGNORECASE,
)

# Words in a place's name that only say what kind of government it is.
KIND_WORDS = frozenset(
    "city town township village borough county parish municipality municipio consolidated unified metropolitan government "  # noqa: SIM905
    "charter plantation school schools district public independent community unit elementary high central cooperative "
    "exempted local area union corporation isd no".split()
)

# Somebody else's page about the place, by its title: a chamber, a visitor site, a development group, a local paper, or a
# made-up "guide" put at a lapsed address. The place's own name comes off first (Guide Rock, Nebraska).
OTHER_OWNER_TITLE = re.compile(
    r"\b(?:chamber|visit|visitors?|tourism|travel|guide|getaway|destination|explore|revitalization|economic development|"
    r"development corporation|cdc|main street|association|dispatch|news board|gazette|herald|tribune|for sale|coming soon|"
    r"coupons?|pharmacy|beekeeping|makers|agen|berita|terpercaya|situs)\b",
    re.IGNORECASE,
)

# What a government's own page talks about. One word is enough, next to the place's name.
GOVERNMENT_WORDS = {
    "school_district": re.compile(r"\b(?:schools?|district|superintendent|students?|isd|board of education)\b"),
    "": re.compile(
        r"\b(?:city of|town of|village of|borough of|township of|county of|(?:city|town|village|borough|county|municipal|"
        r"police|township) (?:council|hall|clerk|board|court|manager|commission|commissioners?|administrator|offices?|"
        r"government|code|department|ordinances?)|mayor|alderm[ae]n|selectmen|select ?board|selectboard|trustees|"
        r"ordinances?|commissioners?|supervisors|parish council|police jury|public works|utility bill|water bill|courthouse|"
        r"zoning|board of supervisors|official (?:web ?)?site)\b"
    ),
}


def plain_words(text_: str) -> str:
    """Lower case, no accents, and one space between words."""
    flat = unicodedata.normalize("NFKD", text_).encode("ascii", "ignore").decode().lower().replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", flat).split())


def names_its_place(page: str, name: str, kind: str) -> bool:
    """Does this page name the place, and read like a government's own?

    A list of bad words can't catch every page that somebody else put at a lapsed address (one town's now sells fish
    dryers), so we ask for proof that it is the right one. The name has to stand in the title, the description or the
    text a reader sees, as words: an address such as "cityofalturas.org" proves nothing. The page's text is not kept.
    """
    title, about = page_words(page)
    own_words = "|".join(re.escape(w) for w in plain_words(name).split())
    if BOT_CHECK.search(title) or OTHER_OWNER_TITLE.search(re.sub(rf"\b(?:{own_words or '$^'})\b", " ", plain_words(title))):
        return False
    seen = re.sub(r"<(script|style|noscript|template)\b.*?</\1\s*>|<!--.*?-->", " ", page, flags=re.IGNORECASE | re.DOTALL)
    words = f" {plain_words(html.unescape(f'{title} {about} ' + re.sub(r'<[^>]+>', ' ', seen)))} "
    core = [w for w in plain_words(re.sub(r"\(.*?\)", " ", name)).split() if w not in KIND_WORDS] or plain_words(name).split()
    if core and core[0] in ("st", "saint"):
        named = any(f" {' '.join([first, *core[1:]])} " in words for first in ("st", "saint"))
    else:
        named = f" {' '.join(core)} " in words
    return named and bool(GOVERNMENT_WORDS.get(kind, GOVERNMENT_WORDS[""]).search(words))


class UrlChecker:
    def __init__(
        self,
        client: httpx.AsyncClient,
        throttle: HostThrottle | None = None,
        read_page: bool = False,
    ):
        self.client = client
        self.read_page = read_page
        # Addresses an earlier read found taken over: an ordinary check would pass them again, so read those too.
        self.reread: set[tuple[str, str]] = set()
        self.titles: dict[tuple[str, str], str] = {}
        self.throttle = throttle or HostThrottle()
        self._robots: dict[str, RobotFileParser | None] = {}
        self.blocked: dict[str, int] = {}

    async def _request(self, method: str, url: str) -> httpx.Response:
        await self.throttle.acquire_slot(host_of(url))
        return await self.client.request(method, url)

    async def _robots_for(self, url: str) -> RobotFileParser | None:
        """Parsed robots.txt for the URL's host; None means everything allowed."""
        parts = urlsplit(url)
        key = f"{parts.scheme}://{parts.netloc}"
        if key in self._robots:
            return self._robots[key]
        rp: RobotFileParser | None = None
        try:
            resp = await self._request("GET", f"{key}/robots.txt")
            if resp.status_code in BLOCK_STATUSES:
                self.blocked[host_of(url)] = resp.status_code
            elif resp.status_code == 200:
                rp = RobotFileParser()
                rp.parse(resp.text.splitlines())
        except (httpx.HTTPError, httpx.InvalidURL):
            rp = None  # unreachable robots.txt: the page check will record the failure
        self._robots[key] = rp
        return rp

    async def check(self, cand: Candidate) -> CheckResult:
        source = cand.source

        def result(status=None, final=None, error=None) -> CheckResult:
            return CheckResult(
                cand.jurisdiction_id,
                cand.url,
                datetime.now(UTC),
                status,
                final,
                error,
                source,
            )

        host = host_of(cand.url)
        async with self.throttle.lock(host):
            if host in self.blocked:
                return result(self.blocked[host], None, "host_blocked")
            rp = await self._robots_for(cand.url)
            if host in self.blocked:
                return result(self.blocked[host], None, "host_blocked")
            if rp is not None and not rp.can_fetch(ROBOTS_TOKEN, cand.url):
                # a government's own site is public record, so Disallow doesn't stop us there; its Crawl-delay still counts (#2736)
                delay = float(rp.crawl_delay(ROBOTS_TOKEN) or 0)
                if not GOVERNMENT_HOST.search(host) or delay > MAX_CRAWL_DELAY_S:
                    return result(None, None, "robots")
                await asyncio.sleep(delay)
            try:
                read = self.read_page or (cand.jurisdiction_id, bare(cand.url)) in self.reread
                method = "GET" if read else "HEAD"
                resp = await self._request(method, cand.url)
                if method == "HEAD" and (
                    resp.status_code in (403, 405, 501) or resp.status_code >= 500
                ):
                    resp = await self._request("GET", cand.url)
                if resp.status_code in BLOCK_STATUSES:
                    self.blocked[host] = resp.status_code
                why = None
                if read and resp.is_success:
                    self.titles[(cand.jurisdiction_id, cand.url)] = page_words(resp.text)[0]
                    if not GOVERNMENT_HOST.search(host_of(str(resp.url))):
                        why = taken_over(resp.text)
                    if cand.source == PAGE_READ and not why and names_its_place(resp.text, cand.name, cand.kind):
                        source = PAGE_NAMED
                return result(
                    resp.status_code, str(resp.url), f"taken_over: {why}" if why else None
                )
            except httpx.TimeoutException:
                return result(error="timeout")
            except (httpx.HTTPError, httpx.InvalidURL) as exc:  # one mistyped address must not end the run
                failed = result(error=f"{type(exc).__name__}: {exc}"[:300])
        # Some governments answer only at "www." (houstontx.gov had no address of its own on 2026-12-30).
        if NO_ADDRESS.search(failed.error or "") and not host.startswith("www."):
            parts = urlsplit(cand.url)
            www = replace(
                cand, url=parts._replace(netloc=f"www.{parts.netloc}").geturl()
            )
            tried = await self.check(www)
            if tried.status_code is not None:
                source = tried.source
                return result(tried.status_code, tried.final_url, tried.error)
        return failed


async def run_checks(
    candidates: Iterable[Candidate],
    client: httpx.AsyncClient,
    on_batch=None,
    batch_size: int = 200,
    throttle: HostThrottle | None = None,
    checker: UrlChecker | None = None,
    hosts: int = MAX_CONCURRENT_HOSTS,
) -> list[CheckResult]:
    """Check candidates: different hosts run concurrently, each host strictly serial."""
    checker = checker or UrlChecker(client, throttle)
    by_host: dict[str, list[Candidate]] = defaultdict(list)
    for c in candidates:
        by_host[host_of(c.url)].append(c)
    sem = asyncio.Semaphore(hosts)
    results: list[CheckResult] = []
    pending: list[CheckResult] = []

    async def flush(force: bool = False) -> None:
        if on_batch and pending and (force or len(pending) >= batch_size):
            batch = pending[:]
            pending.clear()
            await asyncio.to_thread(on_batch, batch)

    async def worker(cands: list[Candidate]) -> None:
        async with sem:
            for c in cands:
                r = await checker.check(c)
                results.append(r)
                pending.append(r)
                await flush()

    await asyncio.gather(*(worker(v) for v in by_host.values()))
    await flush(force=True)
    return results


def site_of(url: str) -> str:
    """The host without ``www.``: ``http://www.nola.gov`` and ``https://nola.gov`` are one site."""
    return host_of(url).removeprefix("www.")


def bare(url: str) -> str:
    """An address as compared with another: no scheme, ``www.`` or closing slash, lower case."""
    return re.sub(r"^https?://(www\.)?|/+$", "", url.lower())


def several_sites(
    cands: Iterable[Candidate], recordings: dict[str, int]
) -> list[Candidate]:
    """Only places with more than one website on record, those with the most recordings first (#5738).

    One address per site: the same site written two ways is asked once.
    """
    by_place: dict[str, dict[str, Candidate]] = defaultdict(dict)
    for c in cands:
        by_place[c.jurisdiction_id].setdefault(site_of(c.url), c)
    places = [j for j, sites in by_place.items() if len(sites) > 1]
    places.sort(key=lambda j: (-recordings.get(j, 0), j))
    return [c for j in places for c in by_place[j].values()]


# ---------------------------------------------------------------- warehouse


def load_candidates(
    engine, states: list[str] | None, resume_days: int | None
) -> list[Candidate]:
    """Read-only SELECTs over the known URL sources, de-duplicated."""
    st = [s.upper() for s in states] if states else None
    flt = "AND state_code = ANY(:st)" if st else ""
    params: dict[str, Any] = {"st": st}
    out: dict[tuple[str, str], Candidate] = {}

    def add(jid, raw, source):
        url = normalize_url(raw)
        if jid and url:
            out.setdefault((jid, url), Candidate(jid, url, source))

    with engine.connect() as conn:
        jur = conn.execute(
            text(
                f"SELECT jurisdiction_id, name, state_code, jurisdiction_type, website_url "
                f"FROM public.jurisdictions WHERE true {flt}"
            ),
            params,
        ).all()
        for jid, _n, _s, _t, url in jur:
            add(jid, url, "jurisdictions")
        for jid, url, src in conn.execute(
            text(
                f"SELECT jurisdiction_id, website_url, website_source "
                f"FROM intermediate.int_jurisdiction_websites "
                f"WHERE website_url IS NOT NULL {flt}"
            ),
            params,
        ):
            add(jid, url, src or "int_jurisdiction_websites")

        # TML / CivicPatch carry no warehouse jurisdiction_id: match on name + state,
        # keeping only unambiguous matches.
        index: dict[tuple[str, str], list[str]] = defaultdict(list)
        for jid, name, sc, _t, _u in jur:
            index[(sc, norm_name(name))].append(jid)

        def match(sc, name):
            ids = index.get((sc, norm_name(name)), [])
            return ids[0] if len(ids) == 1 else None

        for table, sql, source in (
            (
                "bronze.bronze_tml_city",
                (
                    f"SELECT name, state_code::text, website_url FROM bronze.bronze_tml_city "
                    f"WHERE coalesce(website_url,'')<>'' {flt}"
                ),
                "tml",
            ),
            (
                "bronze.bronze_officials_civicpatch_organization",
                (
                    f"SELECT jurisdiction_name, state_code, jurisdiction_website "
                    f"FROM bronze.bronze_officials_civicpatch_organization "
                    f"WHERE coalesce(jurisdiction_website,'')<>'' AND tier <> 'federal' {flt}"
                ),
                "civicpatch",
            ),
        ):
            try:
                for name, sc, url in conn.execute(text(sql), params):
                    add(match(sc, name), url, source)
            except ProgrammingError as exc:  # table absent in this warehouse
                conn.rollback()
                logger.warning("skipping {}: {}", table, str(exc).splitlines()[0])

        if resume_days is not None:
            try:
                done = {
                    (j, u)
                    for j, u in conn.execute(
                        text(
                            f"SELECT jurisdiction_id, url FROM {TABLE} "
                            f"WHERE checked_at > now() - make_interval(days => :d)"
                        ),
                        {"d": resume_days},
                    )
                }
                for k in [k for k in out if k in done]:
                    del out[k]
            except ProgrammingError:
                conn.rollback()  # history table not created yet
    return sorted(out.values(), key=lambda c: (c.jurisdiction_id, c.url))


def load_pages_to_read(engine, resume_days: int | None) -> list[Candidate]:
    """The website each place shows, when it isn't on a government domain and worked last time, or was never checked.

    Only these can be taken over: a .gov, .mil or state .us name can't be bought, so one is read only when it was never
    checked. The largest places come first, so a run that stops early has read the sites most people use.
    """
    with engine.connect() as conn:
        shown = conn.execute(
            text(
                "SELECT jurisdiction_id, website_url, display_name, jurisdiction_type FROM public.jurisdictions "
                "WHERE website_url IS NOT NULL ORDER BY population DESC NULLS LAST, jurisdiction_id"
            )
        ).all()
        last: dict[tuple[str, str], tuple[bool, str]] = {}
        read: set[tuple[str, str]] = set()
        for jid, url, works, final, recent, turned_away, by_robots in conn.execute(
            text(
                # one page read that got no answer is tried again: a slow server isn't a dead site
                f"SELECT jurisdiction_id, url, status_code BETWEEN 200 AND 399 AND coalesce(error, '') = '' "
                f"OR (source = '{PAGE_READ}' AND error ~ '^(timeout|ConnectError|RemoteProtocolError|ReadError)'), final_url, "
                f"(source = '{PAGE_NAMED}' AND checked_at > now() - make_interval(days => :d)) "
                # a run that stopped early and starts again leaves alone what it asked already
                "OR checked_at > now() - interval '12 hours', "
                "coalesce(error, '') IN ('robots', 'host_blocked'), coalesce(error, '') = 'robots' "
                f"FROM {TABLE} ORDER BY checked_at"
            ),
            {"d": resume_days or 0},
        ):
            if by_robots and GOVERNMENT_HOST.search(host_of(url)):
                continue  # its robots.txt no longer stops us, so the site hasn't been asked yet
            key = (jid, bare(url))
            if not turned_away:
                last[key] = (bool(works), final or url)
            else:  # an earlier check stands; with none, the site has still been asked
                last.setdefault(key, (False, url))
            if recent:
                read.add(key)
    return [
        Candidate(jid, normalize_url(url), PAGE_READ, name or "", kind or "")
        for jid, url, name, kind in shown
        if normalize_url(url)
        and last.get((jid, bare(url)), (True, ""))[0]
        and (jid, bare(url)) not in read
        # a government name that now leads somewhere else is read as well
        and not (
            (jid, bare(url)) in last
            and GOVERNMENT_HOST.search(host_of(normalize_url(url)))
            and GOVERNMENT_HOST.search(host_of(last[(jid, bare(url))][1]))
        )
    ]


def load_refused(engine) -> list[Candidate]:
    """The website each place shows, when the VPN's last try was refused or cut off and the home line hasn't tried it.

    Many governments refuse a VPN address, so each gets one try over the home line (owner, #2555). A failure is
    saved with the source ``home_line``, and isn't tried again for 30 days.
    """
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "WITH last AS (SELECT DISTINCT ON (jurisdiction_id, site) jurisdiction_id, site, status_code, error, source "
                "FROM (SELECT *, regexp_replace(lower(url), '^https?://(www\\.)?|/+$', '', 'g') AS site "
                f"FROM {TABLE} WHERE checked_at > now() - make_interval(days => 30)) AS c "
                "ORDER BY jurisdiction_id, site, checked_at DESC) "
                "SELECT j.jurisdiction_id, j.website_url, j.display_name, j.jurisdiction_type FROM public.jurisdictions AS j "
                "JOIN last ON last.jurisdiction_id = j.jurisdiction_id "
                "AND last.site = regexp_replace(lower(j.website_url), '^https?://(www\\.)?|/+$', '', 'g') "
                f"WHERE last.source IS DISTINCT FROM '{HOME_LINE}' AND (last.status_code = 403 "
                "OR (last.status_code IS NULL AND last.error ~ '^(timeout|ConnectError|RemoteProtocolError|ReadError)' "
                "AND last.error !~* '(errno -2|errno -5|name or service not known|no address associated)')) "
                "ORDER BY j.population DESC NULLS LAST, j.jurisdiction_id"
            )
        ).all()
    return [Candidate(jid, normalize_url(url), PAGE_READ, name or "", kind or "") for jid, url, name, kind in rows if normalize_url(url)]


def load_taken_over(engine) -> set[tuple[str, str]]:
    """(place, address) pairs whose last page read found a takeover."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT jurisdiction_id, url, error FROM {TABLE} "
                f"WHERE source IN ('{PAGE_READ}', '{PAGE_NAMED}') OR error LIKE 'taken_over:%' ORDER BY checked_at"
            )
        )
        last = {(j, bare(u)): error or "" for j, u, error in rows}
    return {key for key, error in last.items() if error.startswith("taken_over:")}


def load_no_address(engine) -> set[tuple[str, str]]:
    """(place, address) pairs whose last check found no such host."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                f"SELECT DISTINCT ON (jurisdiction_id, url) jurisdiction_id, url, error "
                f"FROM {TABLE} ORDER BY jurisdiction_id, url, checked_at DESC"
            )
        )
        return {(j, u) for j, u, error in rows if NO_ADDRESS.search(error or "")}


def load_recordings(engine) -> dict[str, int]:
    """This year's recordings per place."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT jurisdiction_id, count(*) FROM public.meeting_source_map WHERE is_recorded "
                "AND meeting_date BETWEEN date_trunc('year', current_date)::date AND current_date GROUP BY 1"
            )
        )
        return {j: n for j, n in rows if j}


def ensure_table(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text(DDL))


def write_batch(engine, rows: list[CheckResult]) -> None:
    sql = text(
        f"INSERT INTO {TABLE} (jurisdiction_id,url,checked_at,status_code,final_url,error,source) "
        f"VALUES (:jurisdiction_id,:url,:checked_at,:status_code,:final_url,:error,:source) "
        f"ON CONFLICT DO NOTHING"
    )
    with engine.begin() as conn:
        conn.execute(sql, [r.as_row() for r in rows])


def summarize(results: list[CheckResult]) -> dict[str, Any]:
    dist = Counter(
        r.status_code
        if r.status_code is not None
        else (r.error or "none").split(":")[0]
        for r in results
    )
    moved = sum(
        1
        for r in results
        if r.final_url and r.final_url.rstrip("/") != r.url.rstrip("/")
    )
    return {"total": len(results), "status": dict(dist), "final_url_differs": moved}


async def amain(args: argparse.Namespace) -> None:
    from core_lib.db import get_sync_engine

    engine = get_sync_engine()
    if not args.dry_run:
        ensure_table(engine)
    # With --several-sites, sites are counted before the ones already checked are dropped.
    transport = None
    if args.home_line:
        from scrapers.discovery.scrape_http import interface_bound_transport
        from scrapers.net.direct import direct_interface, is_excluded_host

        iface = direct_interface()
        if not iface:
            raise SystemExit("No VPN is up, or the home line can't be found: a second try would take the same route.")
        transport = interface_bound_transport(iface)
        cands = [c for c in load_refused(engine) if not is_excluded_host(c.url)]
    elif args.read_page:
        cands = load_pages_to_read(engine, args.resume)
    else:
        cands = load_candidates(
            engine, args.states, None if args.several_sites else args.resume
        )
    if args.several_sites:
        recordings = load_recordings(engine)
        cands = several_sites(cands, recordings)
        if args.with_recordings:
            cands = [c for c in cands if recordings.get(c.jurisdiction_id)]
        if args.resume is not None:
            todo = {
                (c.jurisdiction_id, c.url)
                for c in load_candidates(engine, args.states, args.resume)
            }
            cands = [c for c in cands if (c.jurisdiction_id, c.url) in todo]
    if args.no_address:
        again = load_no_address(engine)
        cands = [c for c in cands if (c.jurisdiction_id, c.url) in again]
    if args.limit:
        cands = cands[: args.limit]
    logger.info(
        "{:,} candidate URLs ({} hosts)",
        len(cands),
        len({host_of(c.url) for c in cands}),
    )
    if args.titles:  # the rows are added as each batch is saved, so a run that stops early keeps them
        with args.titles.open("w", newline="") as f:
            csv.writer(f).writerow(["jurisdiction_id", "url", "status_code", "final_url", "error", "title", "names_its_place"])
    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=TIMEOUT_S,
        limits=httpx.Limits(max_connections=32),
        transport=transport,
    ) as client:
        def save_titles(rows: list[CheckResult]) -> None:
            if not args.titles:
                return
            with args.titles.open("a", newline="") as f:
                csv.writer(f).writerows(
                    [r.jurisdiction_id, r.url, r.status_code, r.final_url, r.error,
                     checker.titles.get((r.jurisdiction_id, r.url), ""), r.source == PAGE_NAMED]
                    for r in rows
                )

        def save(rows: list[CheckResult]) -> None:
            if args.home_line:
                rows = [r if r.status_code and r.status_code < 400 else replace(r, source=HOME_LINE) for r in rows]
            write_batch(engine, rows)
            save_titles(rows)

        on_batch = save_titles if args.dry_run else save
        checker = UrlChecker(client, read_page=args.read_page)
        if not args.read_page:
            try:
                checker.reread = load_taken_over(engine)
            except ProgrammingError:  # a dry run before the first check: no history table yet
                checker.reread = set()
        results = await run_checks(cands, client, on_batch, checker=checker, hosts=args.hosts)
    logger.success(
        "Checked {:,} URLs{}: {}",
        len(results),
        " (dry run, nothing written)" if args.dry_run else "",
        summarize(results),
    )


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--states", nargs="+", help="state codes, e.g. AL TX")
    p.add_argument("--limit", type=int, help="check at most N candidate URLs")
    p.add_argument("--dry-run", action="store_true", help="check but write nothing")
    p.add_argument(
        "--several-sites",
        action="store_true",
        help="only places with more than one website on record, most recordings this year first",
    )
    p.add_argument(
        "--with-recordings",
        action="store_true",
        help="with --several-sites: only places with a recording this year",
    )
    p.add_argument(
        "--no-address",
        action="store_true",
        help="only addresses whose last check found no such host",
    )
    p.add_argument(
        "--read-page",
        action="store_true",
        help="open the website each place shows, when it isn't on a government domain, and record a takeover as a failure",
    )
    p.add_argument(
        "--home-line",
        action="store_true",
        help="with --read-page: one more try, outside the VPN, for each site that refused or dropped the VPN's request",
    )
    p.add_argument("--hosts", type=int, choices=range(1, 17), default=MAX_CONCURRENT_HOSTS, metavar="1-16",
                   help="how many different hosts to ask at once (default 8); one request at a time each")
    p.add_argument("--titles", type=Path, metavar="FILE", help="with --read-page: save each page's title as CSV")
    p.add_argument(
        "--resume",
        type=int,
        nargs="?",
        const=30,
        default=None,
        metavar="DAYS",
        help="skip (jurisdiction_id, url) checked in the last DAYS (default 30)",
    )
    args = p.parse_args(argv)
    if args.read_page and (args.states or args.several_sites or args.no_address):
        p.error("--read-page picks its own addresses: don't use it with --states, --several-sites or --no-address")
    if (args.titles or args.home_line) and not args.read_page:
        p.error("--titles and --home-line need --read-page")
    load_dotenv(Path(__file__).resolve().parents[5] / ".env")
    asyncio.run(amain(args))


if __name__ == "__main__":
    main()
