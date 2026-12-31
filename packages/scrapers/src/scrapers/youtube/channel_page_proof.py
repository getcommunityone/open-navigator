"""Decide from a channel's own page whether a right-name channel is this place's.

A search result gives a channel's name and little else, so "City of Georgetown" could be any of several Georgetowns. The
search gate (#3905) refuses such a channel, and on 2026-12-23 it refused 1,003 of them in five states, right ones
included. This module looks at two more things:

- **The name.** When only one state has a government of that name, an exact government title ("Village of Round Lake
  Beach") is enough. So it is for a big city whose namesakes are tiny: Philadelphia, PA against Philadelphia, MS.
- **The channel's page.** Its links and description often name the state (``princeton-il.com``,
  ``georgetownky.gov``) or the place's own website. Another state or country there refuses the channel.

A channel with no upload in the last year is refused either way. Only ``/about``, ``/videos`` and ``/streams`` are read, which
YouTube's robots.txt allows; its search pages and video feed are not. A 403 or 429 stops the run.
"""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import requests
from core_lib.http import USER_AGENT
from loguru import logger

from scrapers.discovery.channel_government_mismatch import STATE_NAMES
from scrapers.youtube.channel_about_links import parse_channel_about_page
from scrapers.youtube.vpn_guard import note_youtube_refusal, require_vpn_for_url

METHOD = "channel_page_proof"
# The search gate's reason for refusing a right-name channel; only these are worth a page read.
NEEDS_PROOF = "nothing_ties_it_to_the_state_or_website"
PAGES_FILE = "youtube_channel_pages.jsonl"  # in data/cache
PAGES_KEPT_S = 7 * 86_400
PAUSE_S = 1.0
MAX_UNREAD_IN_A_ROW = 5
_COUNTRY_RE = re.compile(r'"country":\s*(?:\{"simpleText":\s*)?"([^"]{2,60})"')
_AGE_RE = re.compile(r'"(?:Streamed )?(\d+) (minute|hour|day|week|month|year)s? ago"')
_DAYS = {"minute": 0, "hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}
_KIND_TAIL_RE = re.compile(r" (?:city|town|township|village|borough|county|parish)$")
# A namesake this many times smaller doesn't make a big place's name ambiguous.
BIG_PLACE = 100_000
MAX_AGE_DAYS = 365
FAR_BIGGER = 20
_CODES = "|".join(sorted(c.lower() for c in STATE_NAMES))


class PageRefused(RuntimeError):
    """YouTube answered 403 or 429: stop asking (AGENTS.md, Scraping)."""


def _words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").lower()))


def place_key(name: str) -> str:
    """The name without its kind: ``Tuscaloosa County`` and ``Tuscaloosa`` are both ``tuscaloosa``."""
    return _KIND_TAIL_RE.sub("", _words(name))


class NameIndex:
    """The biggest government of each name in each state, counties apart from cities and towns."""

    def __init__(self, places: Iterable[tuple[str, str, str, int]]) -> None:
        self._states: dict[tuple[str, bool], dict[str, int]] = defaultdict(dict)
        self._kinds: dict[tuple[str, str], list[str]] = defaultdict(list)
        for name, state_code, jurisdiction_type, population in places:
            states = self._states[(place_key(name), jurisdiction_type == "county")]
            state = (state_code or "").upper()
            states[state] = max(states.get(state, 0), int(population or 0))
            self._kinds[(place_key(name), state)].append(jurisdiction_type)

    @classmethod
    def load(cls, conn: Any) -> NameIndex:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT name, state_code, jurisdiction_type, COALESCE(population, 0) FROM public.jurisdictions "
                "WHERE jurisdiction_type IN ('city', 'town', 'county') AND name IS NOT NULL"
            )
            return cls(cur.fetchall())

    def only_state(self, name: str, state_code: str, *, is_county: bool) -> bool:
        """True when no other state has a government of this name, or every other one is tiny beside it."""
        states = dict(self._states.get((place_key(name), is_county)) or {})
        own = states.pop((state_code or "").upper(), None)
        if own is None:
            return False
        return not states or (own >= BIG_PLACE and own >= FAR_BIGGER * max(states.values()))

    def shared_in_state(self, name: str, state_code: str, kind: str, title: str) -> bool:
        """True when the title could be another government of this name in the same state.

        Indiana has many Franklin townships, a Franklin city and a Franklin County. A title that says "County" is only
        a county's; one without "Township" is the city's when there is one city, and nobody's when there are several.
        """
        says = set(_words(title).split())
        says_county = bool(says & {"county", "parish"}) and not says & {"city", "town", "village"}
        if says_county != (kind == "county"):
            return True
        kinds = self._kinds.get((place_key(name), (state_code or "").upper()), [])
        if kinds.count(kind) != 1:
            return True
        if kind == "town" and "city" in kinds:
            return not says & {"township", "town"}
        return kind == "city" and "town" in kinds and "township" in says


@dataclass
class ChannelPage:
    links: list[str] = field(default_factory=list)
    description: str = ""
    country: str = ""
    newest_days: int | None = None  # days since the newest upload; None when the page lists none
    streams_read: bool = False  # the Live tab was read too

    @property
    def looks_dead(self) -> bool:
        return self.newest_days is None or self.newest_days >= MAX_AGE_DAYS


def _newest_days(html: str) -> int | None:
    return min((int(n) * _DAYS[unit] for n, unit in _AGE_RE.findall(html or "")), default=None)


def parse_channel_page(about_html: str, videos_html: str) -> ChannelPage:
    about = parse_channel_about_page(about_html)
    country = _COUNTRY_RE.search(about_html or "")
    return ChannelPage(
        links=[str(row.get("url") or "") for row in about.links or [] if row.get("url")],
        description=about.channel_description or "",
        country=country.group(1) if country else "",
        newest_days=_newest_days(videos_html),
    )


def read_channel_page(channel_id: str, session: requests.Session, *, timeout_s: float = 20.0) -> ChannelPage | None:
    """The channel's About and Videos pages, or ``None`` when either can't be read.

    Live-streamed meetings are on the Live tab only, so that is read too when Videos shows nothing in the last year.
    """

    def tab_html(tab: str) -> str | None:
        url = f"https://www.youtube.com/channel/{channel_id}/{tab}"
        require_vpn_for_url(url)  # YouTube only through the VPN (#488)
        response = session.get(url, timeout=timeout_s, headers={"User-Agent": USER_AGENT, "Accept-Language": "en-US"})
        if response.status_code in (403, 429):
            note_youtube_refusal(f"HTTP {response.status_code} on a channel page")
            raise PageRefused(f"HTTP {response.status_code}")
        if response.status_code != 200:
            return None
        if '"channelMetadataRenderer"' not in response.text:
            return None  # a consent, error or cut-down page says nothing about the channel
        return response.text

    about = tab_html("about")
    videos = tab_html("videos") if about is not None else None
    if about is None or videos is None:
        return None
    page = parse_channel_page(about, videos)
    if page.looks_dead:
        streams = tab_html("streams")
        if streams is None:
            return None
        ages = [age for age in (page.newest_days, _newest_days(streams)) if age is not None]
        page.newest_days = min(ages, default=None)
        page.streams_read = True
    return page


def states_named(page: ChannelPage, name: str) -> set[str]:
    """State codes the page's links and description tie to ``name``."""
    stem = "[-_]?".join(re.escape(w) for w in place_key(name).split())
    found: set[str] = set()
    for text in [*page.links, *re.findall(r"\S+\.\S+", page.description)]:
        low = text.lower()
        if stem:
            tied = re.findall(rf"{stem}(?:[-_]?(?:city|county|township|village|town))?[-_]?({_CODES})(?=[^a-z]|$)", low)
            found.update(code.upper() for code in tied)
        found.update(code.upper() for code in re.findall(rf"\.({_CODES})\.(?:us|gov)(?=[^a-z]|$)", low))
    plain = f" {_words(page.description)} "
    place = f" {place_key(name)} "
    for code, full in STATE_NAMES.items():
        # "Virginia" inside "West Virginia" is not Virginia, and a place may be named for a state.
        if f" {full} " in plain.replace(" west virginia ", " ") and f" {full} " not in place or code == "WV" and " west virginia " in plain:
            found.add(code)
        if re.search(rf"{re.escape(name)},\s*{code}\b", page.description, re.IGNORECASE):
            found.add(code)
    return found


def _host(url: str) -> str:
    return re.sub(r"^https?://", "", (url or "").strip().lower()).split("/")[0].removeprefix("www.")


def judge(
    page: ChannelPage,
    *,
    name: str,
    state_code: str,
    website_url: str,
    exact_title: bool,
    only_state: bool,
    shared_in_state: bool = False,
    max_age_days: int = MAX_AGE_DAYS,
) -> tuple[bool, str]:
    """``(accepted, reason)`` for a channel whose title already names this government."""
    if page.country and page.country.lower() not in ("united states", "usa", "us"):
        return False, "another_country"
    state = (state_code or "").upper()
    named = states_named(page, name)
    if named and state not in named:
        return False, "page_names_another_state"
    if shared_in_state:
        return False, "several_governments_with_that_name_in_the_state"
    if page.newest_days is None or page.newest_days > max_age_days:
        return False, "no_upload_in_a_year"
    site = _host(website_url)
    if "." in site and any(_host(link) == site for link in [*page.links, *re.findall(r"\S+\.\S+", page.description)]):
        return True, "links_the_places_website"
    if not exact_title:
        # "Community Foundation of Whitley County" is in the right county and isn't the county.
        return False, "title_is_not_only_the_government"
    if named == {state}:
        return True, "page_names_the_state"
    if only_state:
        return True, "only_government_with_that_name"
    return False, "nothing_ties_it_to_the_state_or_website"


class PageStore:
    """Channel pages read in the last week, so a second run (or ``--apply`` after a dry run) reads none of them again."""

    def __init__(self, path: Path, *, now: float | None = None) -> None:
        self._path = path
        self._pages: dict[str, ChannelPage] = {}
        cutoff = (now if now is not None else time.time()) - PAGES_KEPT_S
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                page = ChannelPage(**row["page"])
                # A dead-looking page saved before the Live tab was read is read again.
                if row["read_at"] >= cutoff and (page.streams_read or not page.looks_dead):
                    self._pages[row["channel_id"]] = page

    def get(self, channel_id: str) -> ChannelPage | None:
        return self._pages.get(channel_id)

    def add(self, channel_id: str, page: ChannelPage) -> None:
        self._pages[channel_id] = page
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as out:
            out.write(json.dumps({"channel_id": channel_id, "read_at": time.time(), "page": asdict(page)}) + "\n")


class PageProver:
    """Judges channels from their own pages, one read at a time, for the recovery command and for Discover."""

    def __init__(self, index: NameIndex, store: PageStore, *, pause_s: float = PAUSE_S) -> None:
        self._index = index
        self._store = store
        self._pause_s = pause_s
        self._session = requests.Session()
        self._unread_in_a_row = 0
        self._refused = ""
        self.pages_read = 0

    def _page(self, channel_id: str) -> ChannelPage | None:
        page = self._store.get(channel_id)
        if page is not None:
            return page
        if self._refused:
            raise PageRefused(self._refused)
        try:
            page = read_channel_page(channel_id, self._session)
        except PageRefused as exc:
            self._refused = str(exc)  # no more reads for the rest of the run
            raise
        except requests.RequestException as exc:
            logger.warning("Channel page {} not read: {}", channel_id, type(exc).__name__)
            page = None
        self.pages_read += 1
        time.sleep(self._pause_s)
        if self.pages_read % 50 == 0:
            logger.info("{} channel page(s) read so far", self.pages_read)
        if page is None:
            self._unread_in_a_row += 1
            if self._unread_in_a_row >= MAX_UNREAD_IN_A_ROW:
                self._refused = f"{self._unread_in_a_row} pages in a row came back incomplete"
                raise PageRefused(self._refused)
            return None
        self._unread_in_a_row = 0
        self._store.add(channel_id, page)
        return page

    def check(
        self, channel_id: str, *, name: str, state_code: str, kind: str, website_url: str, title: str, exact_title: bool
    ) -> tuple[bool, str, ChannelPage | None]:
        """``(accepted, reason, page)``; ``kind`` is ``city``, ``town`` or ``county``. Raises :class:`PageRefused`."""
        page = self._page(channel_id)
        if page is None:
            return False, "page_not_read", None
        ok, why = judge(
            page,
            name=name,
            state_code=state_code,
            website_url=website_url,
            exact_title=exact_title,
            only_state=self._index.only_state(name, state_code, is_county=kind == "county"),
            shared_in_state=self._index.shared_in_state(name, state_code, kind, title),
        )
        return ok, why, page
