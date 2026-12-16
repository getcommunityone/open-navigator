"""Find the pages where a state or county posts its ballot measures (#2110).

Starting from a jurisdiction's own official site (its ``website_url``, or the Secretary of State's site for a state),
the finder follows links that look like ballot-measure pages ("ballot measures", "constitutional amendments",
"sample ballot", "propositions", "elections") and returns ranked candidate pages. It never leaves the official hosts
it started from, and never treats a non-government host as official unless it was given as a seed.

Rules (AGENTS.md, "Scraping"):

* identify as ``open-navigator`` (``core_lib.http.user_agent``), one request at a time per host, at least
  ``MIN_DELAY_SECONDS`` apart;
* a government host (``.gov``, ``.mil``, a state or local ``.us``) is public record: its robots.txt Disallow rules don't
  stop the finder, but its Crawl-delay is honoured; any other host's robots.txt is obeyed;
* a 403 or 429 stops all requests to that host for the run; no retry, no login, no bot-check bypass.

The crawl itself runs on the owner's machine. Everything here except ``PoliteFetcher`` is pure, so tests drive the
finder with a fake fetcher and HTML written for the test.

Usage::

    python -m ingestion.ballot_locations.find --scope state:AL --seed https://www.sos.alabama.gov/
    python -m ingestion.ballot_locations.find --scope county:AL:Jefferson --seed https://www.jccal.org/ --max-pages 15

Writes ``data/cache/ballot_locations/candidates/<scope>.json``. Docs:
``web_docs/docs/development/ballot-measure-locations.md``.
"""

from __future__ import annotations

import argparse
import heapq
import json
import re
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

from loguru import logger

from ingestion.ballot_locations.pdf import MAX_PDF_BYTES, is_pdf, pdf_text

MAX_PAGES = 25
MAX_DEPTH = 3
MIN_DELAY_SECONDS = 2.0
MAX_CANDIDATES = 10
OUT_DIR = Path("data/cache/ballot_locations/candidates")

#: Weighted phrases. A link's score is the sum over its anchor text (full weight) and URL path (half weight).
KEYWORDS: dict[str, float] = {
    "ballot measure": 6,
    "ballot question": 6,
    "ballot issue": 5,
    "constitutional amendment": 5,
    "proposed amendment": 5,
    "statewide measure": 5,
    "proposition": 4,
    "referend": 4,
    "initiative": 3,
    "sample ballot": 4,
    "amendment": 2,
    "measure": 2,
    "ballot": 2,
    "election": 1,
    "voter": 0.5,
}
#: Links never followed: files the finder can't read and pages that can't list measures. PDFs are read (``pdf.py``),
#: up to ``MAX_PDFS`` a run, and are leaves: their links aren't followed.
_SKIP_EXT = re.compile(
    r"\.(?:jpg|jpeg|png|gif|svg|zip|mp4|mp3|docx?|xlsx?|pptx?|css|js|ico)$",
    re.IGNORECASE,
)
_PDF_EXT = re.compile(r"\.pdf$", re.IGNORECASE)
MAX_PDFS = 5
_SKIP_PATH = re.compile(
    r"(?:login|signin|sign-in|account|cart|search\?|calendar/|/print/)", re.IGNORECASE
)
_GOV_HOST = re.compile(
    r"(?:\.gov|\.mil|\.[a-z]{2}\.us)$", re.IGNORECASE
)  # .us only as a state or local name (state.nj.us)

Fetch = Callable[[str], "Page"]


class HostBlocked(Exception):
    """The host answered 403 or 429: stop asking it for the rest of the run."""


class Disallowed(Exception):
    """robots.txt disallows this path on a non-government host: skip this URL only."""


@dataclass(frozen=True)
class Page:
    url: str
    status: int
    html: str = ""
    #: Text already extracted (a PDF); a page with ``text`` and no ``html`` has no links.
    text: str = ""


def page_content(page: Page, url: str = "") -> tuple[list[Link], str]:
    """A fetched page's links and visible text: parsed from its HTML, or a PDF's extracted text with no links."""
    if page.html:
        return parse_page(page.url or url, page.html)
    return [], page.text


@dataclass(frozen=True)
class Link:
    url: str
    text: str


@dataclass
class Candidate:
    scope: str
    url: str
    rank: int
    score: float
    page_score: float
    link_score: float
    depth: int
    found_at: str = field(
        default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds")
    )


def is_government_host(host: str) -> bool:
    return bool(_GOV_HOST.search(host.lower().rstrip(".")))


def base_domain(host: str) -> str:
    """``www.sos.alabama.gov`` -> ``sos.alabama.gov``: the seed host without ``www.``."""
    host = host.lower().rstrip(".")
    return host.removeprefix("www.")


def allowed(url: str, bases: Iterable[str]) -> bool:
    """On one of the seed hosts (or a subdomain of one), over http(s)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    host = base_domain(parts.hostname)
    return any(host == b or host.endswith("." + b) for b in bases)


def normalize(url: str) -> str:
    url, _frag = urldefrag(url.strip())
    return url.rstrip("/") if urlsplit(url).path not in ("", "/") else url


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, list[str]]] = []
        self.text: list[str] = []
        self._open: list[str] | None = None
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self._open = []
                self.links.append((href, self._open))

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1
        if tag == "a":
            self._open = None

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        self.text.append(data)
        if self._open is not None:
            self._open.append(data)


def parse_page(base_url: str, html: str) -> tuple[list[Link], str]:
    """The page's links (absolute, de-fragmented) and its visible text."""
    p = _LinkParser()
    try:
        p.feed(html)
        p.close()
    except (ValueError, AssertionError) as exc:  # malformed HTML: keep what was parsed
        logger.debug("parse error on {}: {}", base_url, exc)
    links: list[Link] = []
    seen: set[str] = set()
    for href, parts in p.links:
        if href.startswith(("mailto:", "tel:", "javascript:")):
            continue
        url = normalize(urljoin(base_url, href))
        if url in seen:
            continue
        seen.add(url)
        links.append(Link(url, " ".join(" ".join(parts).split())))
    return links, " ".join(" ".join(p.text).split())


def keyword_score(text: str) -> float:
    t = text.lower()
    return sum(w for k, w in KEYWORDS.items() if k in t)


def link_score(link: Link) -> float:
    path = urlsplit(link.url).path.replace("-", " ").replace("_", " ").replace("/", " ")
    return keyword_score(link.text) + keyword_score(path) / 2


def page_score(text: str, title_hint: str = "") -> float:
    """How much a page reads like a list of measures: each keyword counted once, plus labels like "Amendment 1"."""
    labels = len(
        set(
            re.findall(
                r"\b(?:amendment|question|proposition|measure|issue)\s+(?:no\.?\s*)?\d{1,3}\b",
                text,
                re.IGNORECASE,
            )
        )
    )
    return keyword_score(text) + keyword_score(title_hint) + min(labels, 10)


def _bases_of(seeds: Iterable[str]) -> list[str]:
    return sorted({base_domain(urlsplit(s).hostname or "") for s in seeds} - {""})


def find_candidates(
    scope: str,
    seeds: Sequence[str],
    fetch: Fetch,
    *,
    max_pages: int = MAX_PAGES,
    max_depth: int = MAX_DEPTH,
    max_candidates: int = MAX_CANDIDATES,
    max_pdfs: int = MAX_PDFS,
) -> list[Candidate]:
    """Best-first crawl from the seeds, on the seed hosts only. Returns the top pages by score, ranked from 1.

    A host that blocks (``HostBlocked``) is dropped for the rest of the run; a page that isn't a 200 is skipped. Seeds
    are always fetched first; after that the most promising link is fetched next.
    """
    bases = _bases_of(seeds)
    queue: list[
        tuple[float, int, int, str, float]
    ] = []  # (-priority, order, depth, url, link score)
    order = 0
    for s in seeds:
        heapq.heappush(queue, (-1e9, order, 0, normalize(s), 0.0))
        order += 1
    seen: set[str] = {normalize(s) for s in seeds}
    blocked: set[str] = set()
    scored: list[tuple[float, float, float, int, str]] = []
    fetched = 0
    pdfs_fetched = 0
    while queue and fetched < max_pages:
        _neg, _o, depth, url, lscore = heapq.heappop(queue)
        host = base_domain(urlsplit(url).hostname or "")
        if host in blocked:
            continue
        is_pdf_link = bool(_PDF_EXT.search(urlsplit(url).path))
        if is_pdf_link:
            # The best-scoring PDFs are fetched first (the queue is by score); past the cap the rest are skipped.
            if pdfs_fetched >= max_pdfs:
                continue
            pdfs_fetched += 1
        try:
            page = fetch(url)
        except Disallowed:
            logger.debug("{}: disallowed by robots.txt, skipped", url)
            continue
        except HostBlocked as exc:
            logger.warning("{}: {} - stopping requests to {}", url, exc, host)
            blocked.add(host)
            continue
        fetched += 1
        if page.status != 200 or not (page.html or page.text) or not allowed(page.url or url, bases):
            logger.debug("{}: status {}", url, page.status)
            continue
        links, text = page_content(page, url)
        pscore = page_score(text)
        scored.append(
            (pscore + lscore, pscore, lscore, depth, normalize(page.url or url))
        )
        if depth >= max_depth:
            continue
        for link in links:
            if link.url in seen or not allowed(link.url, bases):
                continue
            path = urlsplit(link.url).path
            if _SKIP_EXT.search(path) or _SKIP_PATH.search(link.url):
                continue
            s = link_score(link)
            if s <= 0:
                continue
            seen.add(link.url)
            heapq.heappush(queue, (-s, order, depth + 1, link.url, s))
            order += 1
    best: dict[str, tuple[float, float, float, int]] = {}
    for total, ps, ls, d, u in scored:
        if total > 0 and (u not in best or total > best[u][0]):
            best[u] = (total, ps, ls, d)
    ranked = sorted(best.items(), key=lambda kv: (-kv[1][0], kv[1][3], kv[0]))[
        :max_candidates
    ]
    logger.info("{}: fetched {} pages, {} candidates", scope, fetched, len(ranked))
    return [
        Candidate(
            scope=scope,
            url=u,
            rank=i,
            score=round(t, 2),
            page_score=round(ps, 2),
            link_score=round(ls, 2),
            depth=d,
        )
        for i, (u, (t, ps, ls, d)) in enumerate(ranked, start=1)
    ]


class PoliteFetcher:
    """Fetch pages the way AGENTS.md "Scraping" asks.

    * Honest user agent; one request at a time; requests to the same site (``base_domain``) at least ``min_delay``
      seconds apart, or the host's Crawl-delay if longer. The robots.txt request is paced and counted too.
    * Redirects are followed by hand (at most ``MAX_REDIRECTS``), and every hop must stay on the official hosts given
      in ``bases``; a hop that leaves them ends the fetch with ``status=0`` and is never requested.
    * Government hosts: robots Disallow isn't applied, Crawl-delay is. Other hosts: a disallowed path raises
      ``Disallowed`` (that URL only is skipped).
    * A 403 or 429, on a page or on robots.txt, raises ``HostBlocked``: the finder stops asking that site.
    """

    MAX_REDIRECTS = 5

    def __init__(
        self,
        bases: Iterable[str],
        *,
        min_delay: float = MIN_DELAY_SECONDS,
        timeout: float = 20.0,
        transport: object | None = None,  # tests pass an httpx.MockTransport
    ) -> None:
        import httpx
        from core_lib.http.user_agent import USER_AGENT

        self._ua = USER_AGENT
        self._bases = sorted(set(bases))
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            follow_redirects=False,
            transport=transport,
        )
        self._min_delay = min_delay
        self._last: dict[str, float] = {}
        self._robots: dict[str, object] = {}

    def _get(self, url: str, delay: float):
        """One paced request; pacing is per site (``base_domain``), so www.x.gov and x.gov share one clock."""
        site = base_domain(urlsplit(url).hostname or "")
        wait = self._last.get(site, 0.0) + delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            return self._read_capped(url)
        finally:
            self._last[site] = time.monotonic()

    def _read_capped(self, url: str):
        """GET ``url``, reading at most ``MAX_PDF_BYTES`` of the body, so a huge file is never held in memory. A body
        cut at the cap comes back with ``truncated`` set on ``response.extensions``."""
        import httpx

        with self._client.stream("GET", url) as r:
            declared = r.headers.get("content-length", "")
            chunks: list[bytes] = []
            total, truncated = 0, False
            if declared.isdigit() and int(declared) > MAX_PDF_BYTES:
                truncated = True
            else:
                for chunk in r.iter_bytes():
                    total += len(chunk)
                    if total > MAX_PDF_BYTES:
                        truncated = True
                        break
                    chunks.append(chunk)
            headers = [(k, v) for k, v in r.headers.items() if k.lower() not in ("content-length", "content-encoding")]
            out = httpx.Response(r.status_code, headers=headers, content=b"".join(chunks), request=r.request)
            out.extensions["truncated"] = truncated
            return out

    def _robot(self, scheme: str, host: str):
        from urllib.robotparser import RobotFileParser

        import httpx

        key = f"{scheme}://{host}"
        if key not in self._robots:
            rp = RobotFileParser()
            try:
                r = self._get(f"{key}/robots.txt", self._min_delay)
            except httpx.HTTPError:
                r = None
            if r is not None and r.status_code in (403, 429):
                raise HostBlocked(f"HTTP {r.status_code} on robots.txt")
            rp.parse(
                r.text.splitlines() if r is not None and r.status_code == 200 else []
            )
            self._robots[key] = rp
        return self._robots[key]

    def __call__(self, url: str) -> Page:
        for _hop in range(self.MAX_REDIRECTS + 1):
            if not allowed(url, self._bases):
                logger.info("redirect leaves the official hosts, not followed: {}", url)
                return Page(url, 0, "")
            parts = urlsplit(url)
            host = parts.hostname or ""
            rp = self._robot(parts.scheme, host)
            if not is_government_host(host) and not rp.can_fetch("open-navigator", url):
                raise Disallowed(url)
            delay = max(self._min_delay, float(rp.crawl_delay("open-navigator") or 0))
            r = self._get(url, delay)
            if r.status_code in (403, 429):
                raise HostBlocked(f"HTTP {r.status_code}")
            if r.is_redirect and r.headers.get("location"):
                url = normalize(urljoin(url, r.headers["location"]))
                continue
            ctype = r.headers.get("content-type", "")
            if r.status_code == 200 and is_pdf(ctype, url, r.content[:5]):
                if r.extensions.get("truncated"):
                    logger.info("{}: PDF over {:,} bytes; not read", url, MAX_PDF_BYTES)
                    return Page(url, r.status_code, "", "")
                return Page(url, r.status_code, "", pdf_text(r.content))
            html = r.text if "html" in ctype or not ctype else ""
            return Page(url, r.status_code, html)
        logger.info("too many redirects: {}", url)
        return Page(url, 0, "")


def write_candidates(
    scope: str, candidates: list[Candidate], out_dir: Path = OUT_DIR
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / (re.sub(r"[^A-Za-z0-9]+", "_", scope).strip("_") + ".json")
    path.write_text(
        json.dumps([asdict(c) for c in candidates], indent=1), encoding="utf-8"
    )
    return path


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Find where a state or county posts its ballot measures (#2110)"
    )
    ap.add_argument("--scope", required=True, help="state:AL or county:AL:Jefferson")
    ap.add_argument(
        "--seed",
        action="append",
        required=True,
        help="an official start URL (repeatable)",
    )
    ap.add_argument("--max-pages", type=int, default=MAX_PAGES)
    ap.add_argument("--max-depth", type=int, default=MAX_DEPTH)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    if not re.fullmatch(r"(?:state:[A-Z]{2}|county:[A-Z]{2}:.+)", a.scope):
        ap.error("--scope must be state:XX or county:XX:<name>")
    candidates = find_candidates(
        a.scope,
        a.seed,
        PoliteFetcher(_bases_of(a.seed)),
        max_pages=a.max_pages,
        max_depth=a.max_depth,
    )
    path = write_candidates(a.scope, candidates, a.out_dir)
    logger.success("{} candidates for {} -> {}", len(candidates), a.scope, path)
    return 0 if candidates else 1


if __name__ == "__main__":
    raise SystemExit(main())
