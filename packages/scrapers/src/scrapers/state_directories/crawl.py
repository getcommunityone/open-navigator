"""Crawl each state's local-government directory site politely and cache the HTML (#2538).

Seeds are the 50 ``local-governments`` links in ``bronze.bronze_usagov_directory_link`` (#2519, read-only
SELECT), with ``dbt_project/seeds/usagov_directory_overrides.csv`` applied on top when a USAGov link is dead or a
state is missing (#2555). States are crawled in parallel; within one host there is exactly one request in flight and at least
2 seconds between requests (AGENTS.md "Scraping"). robots.txt is honoured on non-government hosts; on a government
host (.gov, .mil, a state or local .us domain) its Disallow rules are not applied (owner rule, 2026-12-09, #2736), but
its Crawl-delay still is. The User-Agent is ``open-navigator``, and a host stops on 403/429 or a bot-check page. No headless browser. A 403 over the
VPN gets one retry from the home line (owner rule, 2026-12-08); a 403 or 429 there stops the host. Minnesota uses a
longer timeout and gap, with one timeout retry (#2555).

Pages are cached at ``data/cache/state_directories/<ST>/<sha1-of-url>.html`` with an ``index.jsonl``
(url, status, fetched_at, depth). Re-runs resume: cached pages are re-read from disk, not re-fetched.

Run::

    python -m scrapers.state_directories.crawl --dry-run
    python -m scrapers.state_directories.crawl --states AL TX --depth 2 --max-pages 400
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import html as htmllib
import json
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
from urllib.robotparser import RobotFileParser

import httpx
from core_lib.http import honest_user_agent
from dotenv import load_dotenv
from loguru import logger

from scrapers.state_directories.parse import (
    extract_links,
    host_of,
    looks_directory_like,
    same_site,
)

ROOT = Path(__file__).resolve().parents[5]
CACHE_DIR = ROOT / "data" / "cache" / "state_directories"
# #2555: hand-checked directory URLs when the USAGov local-governments seed is dead or missing.
OVERRIDES_CSV = ROOT / "dbt_project" / "seeds" / "usagov_directory_overrides.csv"
# #2585: the shared honest identity (open-navigator + repo URL + contact, #2701), built after .env loads.
# Some state hosts (mass.gov) refuse the old string without a contact.
ROBOTS_TOKEN = "open-navigator"
MIN_INTERVAL_S = 2.0
MAX_CRAWL_DELAY_S = 30.0
TIMEOUT_S = 20.0
# #2555: Minnesota's portal timed out at the default rate; one slower pass with a longer timeout.
SLOW_STATES = frozenset({"MN"})
SLOW_MIN_INTERVAL_S = 5.0
SLOW_TIMEOUT_S = 60.0
MAX_BYTES = 3_000_000
MAX_CONCURRENT_STATES = 25
BLOCK_STATUSES = frozenset({403, 429})
US_STATE_CODES = frozenset(
    ["al", "ak", "az", "ar", "ca", "co", "ct", "de", "dc", "fl", "ga", "hi", "id", "il", "in", "ia", "ks", "ky", "la", "me", "md", "ma", "mi", "mn", "ms", "mo", "mt", "ne", "nv", "nh", "nj", "nm", "ny", "nc", "nd", "oh", "ok", "or", "pa", "ri", "sc", "sd", "tn", "tx", "ut", "vt", "va", "wa", "wv", "wi", "wy", "pr", "gu", "vi", "as", "mp"]
)
BOT_MARKERS = (
    "just a moment", "cf-challenge", "cf-browser-verification", "g-recaptcha", "hcaptcha",
    "attention required", "verify you are human", "are you a robot", "access denied",
    "one moment, please",  # boroughs.org, michigantownships.org (#2767)
)  # fmt: skip


def is_government_host(host: str) -> bool:
    """A government's own site (#2736): .gov, .mil, or a state or local .us domain (state.nj.us, co.fairfax.va.us).
    A plain commercial .us name (example.us) is not."""
    labels = host.lower().rstrip(".").split(".")
    if labels[-1] in ("gov", "mil"):
        return True
    return len(labels) >= 3 and labels[-1] == "us" and labels[-2] in US_STATE_CODES


def url_key(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()


def is_bot_check(text: str) -> bool:
    """A challenge page: a bot marker in the head of a short-ish page."""
    low = text[:6000].lower()
    return any(m in low for m in BOT_MARKERS) and len(text) < 60_000


class HostThrottle:
    """One request in flight per host, minimum interval between request starts."""

    def __init__(self, min_interval: float = MIN_INTERVAL_S, clock=time.monotonic):
        self.min_interval = min_interval
        self._clock = clock
        self._last: dict[str, float] = {}
        self._delay: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    def set_delay(self, host: str, delay: float) -> None:
        self._delay[host] = max(self.min_interval, min(delay, MAX_CRAWL_DELAY_S))

    def wait_needed(self, host: str) -> float:
        last = self._last.get(host)
        if last is None:
            return 0.0
        gap = self._delay.get(host, self.min_interval)
        return max(0.0, gap - (self._clock() - last))

    def lock(self, host: str) -> asyncio.Lock:
        return self._locks[host]

    async def slot(self, host: str, sleep=asyncio.sleep) -> None:
        """Call while holding ``lock(host)``."""
        d = self.wait_needed(host)
        if d > 0:
            await sleep(d)
        self._last[host] = self._clock()


@dataclass
class StateStats:
    state: str
    seed: str
    pages: int = 0
    fetched: int = 0
    cached: int = 0
    errors: int = 0
    robots_skipped: int = 0
    blocked: str | None = None
    notes: list[str] = field(default_factory=list)


class Fetcher:
    """Throttled, robots-aware GET shared by every state task (throttle is keyed by host)."""

    def __init__(self, client: httpx.AsyncClient, throttle: HostThrottle | None = None):
        self.client = client
        self.throttle = throttle or HostThrottle()
        self._robots: dict[str, RobotFileParser | None] = {}
        self.blocked: dict[str, str] = {}
        # Owner rule (2026-12-08): a civic site that answers 403 over the VPN gets ONE retry from the home line, since
        # the 403 is often a block on data-center addresses. A host that then works stays on the home line; a 403 or 429
        # there means stop. Never for Google/YouTube/Gemini hosts (scrapers.net.direct.EXCLUDED_HOST_SUFFIXES).
        self.direct_hosts: set[str] = set()
        self._direct_client: httpx.Client | None = None
        self._direct_tried: set[str] = set()
        # #2555: hosts that need a longer timeout and one timeout retry (Minnesota portal).
        self.slow_hosts: set[str] = set()

    def _direct(self) -> httpx.Client | None:
        if self._direct_client is None:
            from scrapers.net.direct import direct_interface, direct_transport

            iface = direct_interface()
            if not iface:
                return None
            self._direct_client = httpx.Client(
                transport=direct_transport(iface),
                headers=dict(self.client.headers),
                timeout=self.client.timeout,
                follow_redirects=True,
            )
        return self._direct_client

    def _timeout_for(self, host: str) -> float | httpx.Timeout:
        if host in self.slow_hosts:
            return SLOW_TIMEOUT_S
        return self.client.timeout

    async def _get(self, url: str) -> httpx.Response:
        host = host_of(url)
        await self.throttle.slot(host)
        timeout = self._timeout_for(host)
        if host in self.direct_hosts:
            dc = self._direct()
            if dc is not None:
                return await asyncio.to_thread(dc.get, url, timeout=timeout)
        return await self.client.get(url, timeout=timeout)

    async def _retry_off_vpn(self, url: str, resp: httpx.Response) -> httpx.Response:
        """One home-line retry for a 403 on a civic host; returns the response to act on."""
        from scrapers.net.direct import is_excluded_host

        host = host_of(url)
        if (
            resp.status_code != 403
            or host in self._direct_tried
            or is_excluded_host(url)
            or self._direct() is None
        ):
            return resp
        self._direct_tried.add(host)
        self.direct_hosts.add(host)
        try:
            retry = await self._get(url)
        except httpx.HTTPError:
            self.direct_hosts.discard(host)
            return resp
        if retry.status_code in BLOCK_STATUSES:
            self.direct_hosts.discard(host)
            logger.warning("{}: 403 over the VPN and {} from the home line; stopping (AGENTS.md)", host, retry.status_code)
        else:
            logger.info(
                "{}: 403 over the VPN, {} from the home line; using the home line for this host",
                host,
                retry.status_code,
            )
        return retry

    async def _home_line_once(self, url: str, why: str) -> httpx.Response | None:
        """One home-line request for a host the VPN can't reach (dropped connection, bot check). None when not allowed
        (already tried, a Google/YouTube/Gemini host, no home line) or when it fails too."""
        from scrapers.net.direct import is_excluded_host

        host = host_of(url)
        if host in self._direct_tried or is_excluded_host(url) or self._direct() is None:
            return None
        self._direct_tried.add(host)
        self.direct_hosts.add(host)
        try:
            retry = await self._get(url)
        except httpx.HTTPError:
            self.direct_hosts.discard(host)
            return None
        if retry.status_code in BLOCK_STATUSES or is_bot_check(retry.text):
            self.direct_hosts.discard(host)
            logger.warning("{}: {} over the VPN, blocked from the home line too; stopping", host, why)
            return retry
        logger.info("{}: {} over the VPN, {} from the home line; using the home line for this host", host, why, retry.status_code)
        return retry

    async def _robots_for(self, url: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        key = f"{parts.scheme}://{parts.netloc}"
        if key in self._robots:
            return self._robots[key]
        rp: RobotFileParser | None = None
        try:
            try:
                resp = await self._get(f"{key}/robots.txt")
            except httpx.TransportError as exc:
                # #2555: a dropped connection over the VPN gets one try from the home line.
                retry = await self._home_line_once(f"{key}/robots.txt", type(exc).__name__)
                if retry is None:
                    raise
                resp = retry
            resp = await self._retry_off_vpn(f"{key}/robots.txt", resp)
            if resp.status_code in BLOCK_STATUSES and is_government_host(host_of(url)):
                # #2736: a refused robots.txt doesn't stop a government host; its pages decide.
                self._direct_tried.discard(host_of(url))
                self.direct_hosts.discard(host_of(url))
            elif resp.status_code in BLOCK_STATUSES:
                self.blocked[host_of(url)] = f"robots.txt {resp.status_code}"
            elif resp.status_code == 200:
                rp = RobotFileParser()
                rp.parse(resp.text.splitlines())
                delay = rp.crawl_delay(ROBOTS_TOKEN)
                if delay:
                    self.throttle.set_delay(host_of(url), float(delay))
        except httpx.HTTPError:
            rp = None
        self._robots[key] = rp
        return rp

    async def fetch(self, url: str) -> tuple[str, httpx.Response | str | None]:
        """Returns (outcome, payload): ok/Response, robots, blocked/reason, error/reason, skip/reason."""
        host = host_of(url)
        async with self.throttle.lock(host):
            if host in self.blocked:
                return "blocked", self.blocked[host]
            rp = await self._robots_for(url)
            if host in self.blocked:
                return "blocked", self.blocked[host]
            # Owner rule (2026-12-09, #2736): a government's own site is public record; its Disallow rules don't apply.
            if rp is not None and not is_government_host(host) and not rp.can_fetch(ROBOTS_TOKEN, url):
                return "robots", None
            try:
                resp = await self._get(url)
            except httpx.TimeoutException as exc:
                # #2555: Minnesota (and any other slow host) gets one longer retry after a timeout.
                if host in self.slow_hosts:
                    try:
                        resp = await self._get(url)
                    except httpx.HTTPError:
                        return "error", f"{type(exc).__name__}"
                else:
                    return "error", f"{type(exc).__name__}"
            except httpx.TransportError as exc:
                retry = await self._home_line_once(url, type(exc).__name__)
                if retry is None:
                    return "error", f"{type(exc).__name__}"
                resp = retry
            except httpx.HTTPError as exc:
                return "error", f"{type(exc).__name__}"
            resp = await self._retry_off_vpn(url, resp)
            if resp.status_code in BLOCK_STATUSES:
                self.blocked[host] = str(resp.status_code)
                return "blocked", str(resp.status_code)
            ctype = resp.headers.get("content-type", "")
            if resp.status_code != 200:
                return "error", str(resp.status_code)
            if "html" not in ctype.lower():
                return "skip", ctype or "no content-type"
            if len(resp.content) > MAX_BYTES:
                return "skip", "too large"
            if is_bot_check(resp.text) and host not in self.direct_hosts:
                # Owner rule (2026-12-08): a bot check over the VPN gets one plain request from the home line. A bot
                # check there too means stop; never a headless browser or solving the challenge (AGENTS.md).
                retry = await self._home_line_once(url, "bot check")
                if retry is not None and retry.status_code == 200 and not is_bot_check(retry.text):
                    resp = retry
            if is_bot_check(resp.text):
                self.blocked[host] = "bot-check"
                return "blocked", "bot-check"
            return "ok", resp


def load_index(state_dir: Path) -> dict[str, dict]:
    idx: dict[str, dict] = {}
    p = state_dir / "index.jsonl"
    if p.exists():
        for line in p.read_text().splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            idx[rec["url"]] = rec
    return idx


def append_index(state_dir: Path, rec: dict) -> None:
    with (state_dir / "index.jsonl").open("a") as f:
        f.write(json.dumps(rec) + "\n")


async def crawl_state(
    state: str,
    seed: str,
    fetcher: Fetcher,
    cache_dir: Path = CACHE_DIR,
    depth: int = 2,
    max_pages: int = 400,
) -> StateStats:
    stats = StateStats(state, seed)
    state_dir = cache_dir / state
    state_dir.mkdir(parents=True, exist_ok=True)
    index = load_index(state_dir)
    seed = urldefrag(htmllib.unescape(seed))[0]
    if state.upper() in SLOW_STATES:
        # #2555: MN portal needs a longer gap and timeout; one timeout retry is in Fetcher.fetch.
        host = host_of(seed)
        fetcher.slow_hosts.add(host)
        fetcher.throttle.set_delay(host, SLOW_MIN_INTERVAL_S)
        stats.notes.append(f"slow host {host}: {SLOW_MIN_INTERVAL_S:g}s gap, {SLOW_TIMEOUT_S:g}s timeout")
    queue: deque[tuple[str, int]] = deque([(seed, 0)])
    seen = {seed}
    while queue and stats.pages < max_pages:
        url, d = queue.popleft()
        path = state_dir / f"{url_key(url)}.html"
        rec = index.get(url)
        body: str | None = None
        if rec and rec.get("status") == 200 and path.exists():
            body = path.read_text(errors="replace")
            stats.cached += 1
        elif rec and (
            rec.get("status") in ("skip", 404)
            # #2736: a page robots.txt kept us from is fetched now when it is on a government host.
            or (rec.get("status") == "robots" and not is_government_host(host_of(url)))
        ):
            continue  # settled earlier
        else:
            outcome, payload = await fetcher.fetch(url)
            now = datetime.now(UTC).isoformat()
            if outcome == "ok":
                resp = payload  # type: ignore[assignment]
                final = str(resp.url)
                if not same_site(final, seed):
                    append_index(
                        state_dir,
                        {
                            "url": url,
                            "status": "offsite",
                            "fetched_at": now,
                            "depth": d,
                        },
                    )
                    continue
                body = resp.text
                path.write_text(body)
                append_index(
                    state_dir,
                    {
                        "url": url,
                        "status": 200,
                        "fetched_at": now,
                        "depth": d,
                        "final_url": final,
                    },
                )
                stats.fetched += 1
            elif outcome == "blocked":
                stats.blocked = str(payload)
                append_index(
                    state_dir,
                    {
                        "url": url,
                        "status": "blocked",
                        "reason": payload,
                        "fetched_at": now,
                        "depth": d,
                    },
                )
                logger.warning("{}: host blocked ({}) at {}", state, payload, url)
                break
            elif outcome == "robots":
                stats.robots_skipped += 1
                append_index(
                    state_dir,
                    {"url": url, "status": "robots", "fetched_at": now, "depth": d},
                )
                continue
            else:
                stats.errors += 1
                append_index(
                    state_dir,
                    {
                        "url": url,
                        "status": outcome if outcome == "skip" else "error",
                        "reason": payload,
                        "fetched_at": now,
                        "depth": d,
                    },
                )
                continue
        stats.pages += 1
        if d >= depth or body is None:
            continue
        for link in extract_links(body, url):
            if link.url in seen or not same_site(link.url, seed):
                continue
            if looks_directory_like(link):
                seen.add(link.url)
                queue.append((link.url, d + 1))
    logger.info(
        "{}: {} pages ({} fetched, {} cached, {} errors, {} robots-skipped){}",
        state, stats.pages, stats.fetched, stats.cached, stats.errors, stats.robots_skipped,
        f" BLOCKED {stats.blocked}" if stats.blocked else "",
    )  # fmt: skip
    return stats


def load_directory_overrides(path: Path = OVERRIDES_CSV) -> dict[str, str]:
    """Hand-checked directory URLs that replace or fill USAGov local-governments seeds (#2555)."""
    import csv

    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            code = (row.get("state_code") or "").strip().upper()
            url = (row.get("directory_url") or "").strip()
            if code and url:
                out[code] = url
    return out


def load_seeds(states: list[str] | None, *, overrides_path: Path = OVERRIDES_CSV) -> dict[str, str]:
    """USAGov local-governments seeds, with ``usagov_directory_overrides.csv`` applied on top (#2555)."""
    from ingestion.pgutil import get_engine
    from sqlalchemy import text

    sql = (
        "SELECT state_code, link_url FROM bronze.bronze_usagov_directory_link "
        "WHERE page_slug = 'local-governments' ORDER BY state_code"
    )
    with get_engine().connect() as conn:
        rows = conn.execute(text(sql)).all()
    seeds = {r[0].strip().upper(): r[1] for r in rows}
    overrides = load_directory_overrides(overrides_path)
    if overrides:
        replaced = sorted(code for code in overrides if code in seeds and seeds[code] != overrides[code])
        added = sorted(code for code in overrides if code not in seeds)
        seeds.update(overrides)
        if replaced:
            logger.info("directory overrides replace USAGov seeds for {}", ", ".join(replaced))
        if added:
            logger.info("directory overrides add seeds for {}", ", ".join(added))
    if states:
        wanted = {s.upper() for s in states}
        seeds = {k: v for k, v in seeds.items() if k in wanted}
    return seeds


async def crawl_all(
    seeds: dict[str, str], depth: int, max_pages: int, cache_dir: Path = CACHE_DIR
) -> list[StateStats]:
    sem = asyncio.Semaphore(MAX_CONCURRENT_STATES)
    async with httpx.AsyncClient(
        headers={"User-Agent": honest_user_agent()},
        follow_redirects=True,
        timeout=TIMEOUT_S,
        limits=httpx.Limits(max_connections=64),
    ) as client:
        fetcher = Fetcher(client)

        async def one(st: str, seed: str) -> StateStats:
            async with sem:
                try:
                    return await crawl_state(
                        st, seed, fetcher, cache_dir, depth, max_pages
                    )
                except Exception as exc:  # noqa: BLE001 - one state must not sink the others
                    logger.exception("{} crawl failed: {}", st, exc)
                    s = StateStats(st, seed)
                    s.notes.append(f"crashed: {exc}")
                    return s

        return await asyncio.gather(*(one(s, u) for s, u in seeds.items()))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+", help="state codes, default all seeds")
    ap.add_argument("--depth", type=int, default=2)
    ap.add_argument("--max-pages", type=int, default=400)
    ap.add_argument("--dry-run", action="store_true", help="list seeds, fetch nothing")
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    seeds = load_seeds(args.states)
    logger.info("{} seeds", len(seeds))
    if args.dry_run:
        for st, u in seeds.items():
            logger.info("{} {}", st, u)
        logger.success("Dry run: nothing fetched")
        return 0
    results = asyncio.run(crawl_all(seeds, args.depth, args.max_pages))
    blocked = {r.state: r.blocked for r in results if r.blocked}
    logger.success(
        "Crawled {} states, {:,} pages, blocked: {}",
        len(results), sum(r.pages for r in results), blocked or "none",
    )  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
