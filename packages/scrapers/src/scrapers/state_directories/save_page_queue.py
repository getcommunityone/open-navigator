"""The guided save-a-page queue: directory pages our crawler can't read, saved one at a time by a person (#2767).

Some public directory pages refuse automated requests: a bot check ("One moment, please..."), a 403, dropped
connections, or a cached record of ``error``. AGENTS.md forbids getting past a bot check by any automated means; the
allowed path is a person opening the public page in their own browser and saving it. This module turns that into a
queue, so the person always knows what is next and what was done:

- :func:`tasks_from_cache` builds one task per state-directory page whose latest record in
  ``data/cache/state_directories/<ST>/index.jsonl`` is ``error``, ``robots`` or ``blocked``.
- :func:`league_tasks_from_cache` adds a ``league`` task per league directory page that refused us: the league homepage
  when ``data/cache/leagueofcities/<ST>/cities.json`` records ``homepage_http_<status>``, and every page its
  ``pages_index.json`` marks ``fetch_failed``.
- :meth:`TaskStore.add_government_sites` adds a ``government_site`` task per city, town or county whose own website
  refused the site survey and that has no meetings with us, largest first (#5754). It runs each time the page asks for
  the next task, so a newly blocked site queues itself.
- :func:`submit` files a pasted page through :func:`import_saved.import_html`, which refuses a page that is itself a
  bot check (a ``league`` task goes to ``leagueofcities/<ST>/saved_pages/`` instead), and counts the links on it. :func:`skip` and :func:`reopen` move a task between ``todo`` and ``skipped``.
  ``done`` is final.
- :class:`TaskStore` keeps the tasks in ``bronze.bronze_saved_page_task`` (one row per URL). It creates the table if
  missing and never drops or deletes. The pasted HTML goes to the cache file, not the table.

    python -m scrapers.state_directories.save_page_queue build      # add tasks from both caches
    python -m scrapers.state_directories.save_page_queue build --kind league
    python -m scrapers.state_directories.save_page_queue progress   # done / skipped / to do

The "Save a page" view on /admin/website-lookup walks a person through the queue (``api/routes/save_page_queue.py``).
The league downloader reads ``saved_pages/`` (:func:`league_saved_pages`) before it fetches a page.
Docs: ``web_docs/docs/data-sources/google-website-lookup.md`` ("Save a page").
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from loguru import logger

from scrapers.discovery.meeting_source_fingerprints import MeetingSource, detect_meeting_sources
from scrapers.state_directories.crawl import CACHE_DIR, ROOT, is_bot_check, load_index, url_key
from scrapers.state_directories.import_saved import import_html
from scrapers.state_directories.parse import extract_links

TaskKind = Literal["state_directory", "league", "government_site"]
TaskStatus = Literal["todo", "done", "skipped"]

#: Latest cache statuses that mean the crawler couldn't read the page and a person may save it.
NEEDS_SAVE = ("error", "robots", "blocked")
#: The league-of-cities cache (``scrapers.leagueofcities.download_league_city_directories``): ``<ST>/cities.json`` and
#: ``<ST>/pages_index.json`` per state. A saved league page goes to ``<ST>/saved_pages/`` beside them (#2767).
LEAGUE_CACHE_DIR = ROOT / "data" / "cache" / "leagueofcities"
LEAGUE_SAVED_DIR = "saved_pages"
#: A government's own website, saved by a person: ``<ST>/<url key>.html`` and ``<ST>/index.jsonl`` (#5754).
GOVERNMENT_CACHE_DIR = ROOT / "data" / "cache" / "government_sites"
#: ``found_on`` of a meeting source read from a saved page. The site survey keeps every row that ends in ``_sweep``.
FOUND_ON = "saved_page_sweep"
#: The longest page a person may paste (a directory page is rarely over 2 MB).
MAX_PASTE_CHARS = 5_000_000


class TaskStateError(ValueError):
    """The task can't make that move (for example, submitting a task that is already done)."""


class BotCheckPage(ValueError):
    """The pasted page is a bot-check page, not the directory."""


@dataclass(frozen=True)
class SavedPageTask:
    url: str
    state_code: str
    kind: TaskKind
    reason: str
    status: TaskStatus = "todo"
    task_id: int | None = None
    saved_path: str | None = None
    links_found: int | None = None
    submitted_at: datetime | None = None
    jurisdiction_id: str | None = None
    #: The government's right address, when the page or a person says it moved (#5754).
    correct_url: str | None = None
    #: Another address we hold for the same place, offered to the person; never used by itself.
    other_url: str | None = None
    #: What the save found (video channels, agenda portals). Goes to the survey's table, not this one.
    sources: tuple[MeetingSource, ...] = field(default=(), compare=False)


def _reason(rec: dict) -> str:
    status = str(rec.get("status"))
    detail = rec.get("reason")
    return f"{status}: {detail}" if detail else status


def tasks_from_cache(cache_dir: Path = CACHE_DIR, states: Iterable[str] | None = None) -> list[SavedPageTask]:
    """One ``todo`` task per state-directory page whose latest cache record says we couldn't read it.

    ``load_index`` keeps the last record per URL, so a page that was saved or fetched later (status 200) drops out.
    Ordered by state, then URL, so the queue is stable between builds.
    """
    wanted = {s.strip().upper() for s in states} if states else None
    tasks: list[SavedPageTask] = []
    if not cache_dir.is_dir():
        return tasks
    for state_dir in sorted(p for p in cache_dir.iterdir() if p.is_dir() and len(p.name) == 2):
        st = state_dir.name.upper()
        if wanted is not None and st not in wanted:
            continue
        for url, rec in sorted(load_index(state_dir).items()):
            if str(rec.get("status")) in NEEDS_SAVE:
                tasks.append(SavedPageTask(url=url, state_code=st, kind="state_directory", reason=_reason(rec)))
    return tasks


def _read_json(path: Path) -> dict:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def league_saved_pages(state_dir: Path) -> dict[str, Path]:
    """Pages a person saved for this state's league: URL → the saved HTML file (``saved_pages/index.jsonl``).

    The last line for a URL wins. A line whose file is missing, or that names a file outside ``saved_pages/``, is
    left out.
    """
    saved_dir = state_dir / LEAGUE_SAVED_DIR
    index = saved_dir / "index.jsonl"
    pages: dict[str, Path] = {}
    if not index.is_file():
        return pages
    for line in index.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict) or not rec.get("url"):
            continue
        url = str(rec["url"])
        name = Path(str(rec.get("file") or f"{url_key(url)}.html")).name
        path = saved_dir / name
        if path.is_file():
            pages[url] = path
    return pages


def league_saved_urls(state_dir: Path) -> set[str]:
    """URLs a person already saved for this state's league (``saved_pages/index.jsonl``)."""
    return set(league_saved_pages(state_dir))


def _http_reason(status: object) -> str:
    return f"http {status}" if status not in (None, "", 0, "0") else "no response"


def league_tasks_from_cache(
    league_dir: Path = LEAGUE_CACHE_DIR, states: Iterable[str] | None = None
) -> list[SavedPageTask]:
    """One ``todo`` ``league`` task per league directory page that refused us (#2767).

    From each state's last league run: the league homepage when ``cities.json`` records ``homepage_http_<status>``,
    and every page in ``pages_index.json`` marked ``fetch_failed`` (a 403, 429 or dropped connection). A page a person
    already saved (``saved_pages/index.jsonl``) drops out. Ordered by state, then URL.
    """
    wanted = {s.strip().upper() for s in states} if states else None
    tasks: list[SavedPageTask] = []
    if not league_dir.is_dir():
        return tasks
    for state_dir in sorted(p for p in league_dir.iterdir() if p.is_dir() and len(p.name) == 2):
        st = state_dir.name.upper()
        if wanted is not None and st not in wanted:
            continue
        saved = league_saved_urls(state_dir)
        found: dict[str, str] = {}
        cities = _read_json(state_dir / "cities.json")
        base = str(cities.get("league_base_url") or "").strip()
        for err in cities.get("extraction_errors") or []:
            err = str(err)
            if base and err.startswith("homepage_http_"):
                found.setdefault(base, f"league homepage: {_http_reason(err.removeprefix('homepage_http_'))}")
        for page in _read_json(state_dir / "pages_index.json").get("pages") or []:
            if not isinstance(page, dict) or page.get("error") != "fetch_failed":
                continue
            url = str(page.get("url") or "").strip()
            if url:
                found.setdefault(url, f"league page: {_http_reason(page.get('http_status'))}")
        for url in sorted(found):
            if url.startswith(("http://", "https://")) and url not in saved:
                tasks.append(SavedPageTask(url=url, state_code=st, kind="league", reason=found[url]))
    return tasks


def import_league_html(
    state: str, url: str, html: str, *, league_dir: Path = LEAGUE_CACHE_DIR, saved_at: datetime
) -> Path:
    """File a saved league page as ``<ST>/saved_pages/<url key>.html`` and record it in ``saved_pages/index.jsonl``."""
    if is_bot_check(html):
        raise BotCheckPage(f"{url} is a bot-check page, not the directory")
    saved_dir = league_dir / state.strip().upper() / LEAGUE_SAVED_DIR
    saved_dir.mkdir(parents=True, exist_ok=True)
    dest = saved_dir / f"{url_key(url)}.html"
    dest.write_text(html, encoding="utf-8")
    record = {"url": url, "status": 200, "fetched_at": saved_at.isoformat(), "file": dest.name,
              "source": "saved_by_owner"}  # fmt: skip
    with (saved_dir / "index.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return dest


#: Words that name a government's official website, in a link or the text around it.
_OFFICIAL_SITE = re.compile(r"\bofficial\b.{0,60}\b(web\s?site|site|home\s?page)\b|\b(we|website|site) (have|has) moved\b", re.I)
#: Never a government's own website.
_NOT_A_GOVERNMENT_SITE = (
    "facebook.com", "twitter.com", "x.com", "instagram.com", "youtube.com", "youtu.be", "linkedin.com", "nextdoor.com",
    "tiktok.com", "google.com", "apple.com", "wikipedia.org", "godaddy.com", "sedo.com", "dan.com", "afternic.com",
    "hugedomains.com", "namecheap.com",
)


def _host(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""


def website_address(raw: str) -> str:
    """A person's typed address as a clean ``http(s)`` URL. Raises ``ValueError`` for anything that isn't a website."""
    url = (raw or "").strip()
    if url and "://" not in url:
        url = "https://" + url
    host = _host(url)
    if not url.lower().startswith(("http://", "https://")) or "." not in host or re.search(r"\s|@", url):
        raise ValueError("that isn't a website address")
    if any(host == d or host.endswith("." + d) for d in _NOT_A_GOVERNMENT_SITE):
        raise ValueError(f"{host} isn't a government's own website")
    return url


def official_site_pointer(html: str, page_url: str) -> str | None:
    """The other address a page names as the official website, or None (#5754).

    Only a small page counts (an old address left up to point the way), and only when it names exactly one other host.
    A full site whose footer mentions a partner's "official website" is not a pointer.
    """
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    links = soup.find_all("a", href=True)
    if len(links) > 15:
        return None
    here = _host(page_url)
    found: dict[str, str] = {}
    for a in links:
        words = " ".join(a.get_text(" ").split())
        if not _OFFICIAL_SITE.search(words):
            parent = a.parent.get_text(" ") if a.parent is not None and a.parent.name in ("p", "h1", "h2", "h3", "li") else ""
            if len(parent) > 200 or not _OFFICIAL_SITE.search(" ".join(parent.split())):
                continue
        try:
            url = website_address(urljoin(page_url, str(a["href"])))
        except ValueError:
            continue
        if _host(url) != here:
            found.setdefault(_host(url), url)
    return next(iter(found.values())) if len(found) == 1 else None


def import_government_html(state: str, url: str, html: str, *, site_dir: Path, saved_at: datetime) -> Path:
    """File a government's saved page as ``<ST>/<url key>.html`` with a line in ``<ST>/index.jsonl``."""
    if is_bot_check(html):
        raise BotCheckPage(f"{url} is a bot-check page, not the website")
    folder = site_dir / state.strip().upper()
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{url_key(url)}.html"
    dest.write_text(html, encoding="utf-8")
    record = {"url": url, "status": 200, "fetched_at": saved_at.isoformat(), "file": dest.name, "source": "saved_by_owner"}
    with (folder / "index.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return dest


def set_address(task: SavedPageTask, raw_url: str, *, now: datetime | None = None) -> SavedPageTask:
    """The person says the government's website is at ``raw_url``. Marks the task done."""
    if task.kind != "government_site":
        raise TaskStateError("only a government's website can be given another address")
    if task.status == "done":
        raise TaskStateError(f"{task.url} is already done")
    url = website_address(raw_url)
    if _host(url) == _host(task.url):
        raise ValueError("that is the address we already have")
    return replace(task, status="done", correct_url=url, submitted_at=now or datetime.now(UTC))


def submit(
    task: SavedPageTask,
    html: str,
    *,
    cache_dir: Path = CACHE_DIR,
    league_dir: Path = LEAGUE_CACHE_DIR,
    site_dir: Path = GOVERNMENT_CACHE_DIR,
    now: datetime | None = None,
) -> SavedPageTask:
    """File the pasted page as the cached copy of the task's URL and mark the task done.

    Refuses an empty page, an over-long one, and a page that is itself a bot check (nothing is written then). A
    skipped task may be submitted; a done one may not.
    """
    if task.status == "done":
        raise TaskStateError(f"{task.url} is already saved")
    page = (html or "").strip()
    if not page:
        raise ValueError("the pasted page is empty")
    if len(page) > MAX_PASTE_CHARS:
        raise ValueError(f"the pasted page is over {MAX_PASTE_CHARS:,} characters")
    if is_bot_check(page):
        raise BotCheckPage("this is the bot-check page, not the page itself: open it and wait until it loads")
    when = now or datetime.now(UTC)
    extra: dict = {}
    if task.kind == "government_site":
        dest = import_government_html(task.state_code, task.url, page, site_dir=site_dir, saved_at=when)
        extra = {
            "correct_url": official_site_pointer(page, task.url),
            "sources": tuple(detect_meeting_sources(page, task.url)),
        }
    elif task.kind == "league":
        dest = import_league_html(task.state_code, task.url, page, league_dir=league_dir, saved_at=when)
    else:
        dest = import_html(task.state_code, task.url, page, cache_dir=cache_dir, saved_at=when)
    links = extract_links(page, task.url)
    logger.info("{}: saved {} ({} links)", task.state_code, task.url, len(links))
    return replace(task, status="done", saved_path=str(dest), links_found=len(links), submitted_at=when, **extra)


def skip(task: SavedPageTask) -> SavedPageTask:
    if task.status != "todo":
        raise TaskStateError(f"only a task to do can be skipped; {task.url} is {task.status}")
    return replace(task, status="skipped")


def reopen(task: SavedPageTask) -> SavedPageTask:
    if task.status != "skipped":
        raise TaskStateError(f"only a skipped task can go back to the queue; {task.url} is {task.status}")
    return replace(task, status="todo")


# ----------------------------------------------------------------------------------------------------------------------
# Store
# ----------------------------------------------------------------------------------------------------------------------

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_saved_page_task (
    task_id bigserial PRIMARY KEY,
    url text NOT NULL UNIQUE,
    state_code text,
    kind text NOT NULL CHECK (kind IN ('state_directory', 'league', 'government_site')),
    reason text,
    status text NOT NULL DEFAULT 'todo' CHECK (status IN ('todo', 'done', 'skipped')),
    saved_path text,
    links_found int,
    created_at timestamptz NOT NULL DEFAULT now(),
    submitted_at timestamptz,
    jurisdiction_id text,
    correct_url text,
    other_url text
);
ALTER TABLE bronze.bronze_saved_page_task
    ADD COLUMN IF NOT EXISTS jurisdiction_id text,
    ADD COLUMN IF NOT EXISTS correct_url text,
    ADD COLUMN IF NOT EXISTS other_url text;
"""

#: One task per city, town or county whose own website refused the survey and that has no meetings with us, largest
#: first (task_id is the order they are shown in). The other address is offered to the person, never used by itself.
GOVERNMENT_TASKS_SQL = """
WITH blocked AS MATERIALIZED (
    SELECT DISTINCT ON (s.url) s.jurisdiction_id, s.url
    FROM bronze.bronze_jurisdiction_meeting_source s
    WHERE s.website_status = 'blocked' AND s.platform = 'none' AND s.url ~* '^https?://'
      AND NOT EXISTS (
          SELECT 1 FROM bronze.bronze_saved_page_task t WHERE t.url = s.url OR t.jurisdiction_id = s.jurisdiction_id
      )
    ORDER BY s.url, s.jurisdiction_id
),
new_place AS MATERIALIZED (
    SELECT b.url, j.jurisdiction_id, j.name, j.state_code, j.population,
           regexp_replace(lower(b.url), '^https?://(www\\.)?([^/:?#]+).*$', '\\2') AS host
    FROM blocked b
    JOIN public.jurisdictions j ON j.jurisdiction_id = b.jurisdiction_id
    WHERE j.jurisdiction_type IN ('city', 'town', 'county')
      AND NOT EXISTS (SELECT 1 FROM bronze.bronze_platform_meeting m WHERE m.jurisdiction_id = b.jurisdiction_id)
      AND NOT EXISTS (SELECT 1 FROM public.place_transcribed_meeting m WHERE m.jurisdiction_id = b.jurisdiction_id)
),
other AS (
    SELECT n.jurisdiction_id, min(w.website_url) AS url
    FROM new_place n
    JOIN intermediate.int_jurisdiction_websites w ON w.jurisdiction_id = n.jurisdiction_id
    WHERE regexp_replace(lower(w.website_url), '^https?://(www\\.)?([^/:?#]+).*$', '\\2') <> n.host
    GROUP BY n.jurisdiction_id
)
INSERT INTO bronze.bronze_saved_page_task (url, state_code, kind, reason, jurisdiction_id, other_url)
SELECT n.url, n.state_code, 'government_site', n.name || ': its website turned our reader away', n.jurisdiction_id, o.url
FROM new_place n
LEFT JOIN other o ON o.jurisdiction_id = n.jurisdiction_id
ORDER BY n.population DESC NULLS LAST, n.url
ON CONFLICT (url) DO NOTHING
"""

#: What a saved page links to, where the site survey keeps a place's meeting sources. The nightly portal reader
#: (``scrapers.platforms.run --known-sources``) reads that table.
SOURCE_SQL = """
INSERT INTO bronze.bronze_jurisdiction_meeting_source
    (jurisdiction_id, state_code, platform, url, media, found_on, website_status, surveyed_at)
VALUES (%s, %s, %s, %s, %s, %s, 'saved', %s)
ON CONFLICT (jurisdiction_id, platform, url) DO NOTHING
"""

_COLUMNS = (
    "task_id, url, state_code, kind, reason, status, saved_path, links_found, submitted_at, "
    "jurisdiction_id, correct_url, other_url"
)


def _row(r: tuple) -> SavedPageTask:
    task_id, url, state_code, kind, reason, status, saved_path, links_found, submitted_at, jid, correct, other = r
    return SavedPageTask(
        url=url,
        state_code=state_code,
        kind=kind,
        reason=reason,
        status=status,
        task_id=task_id,
        saved_path=saved_path,
        links_found=links_found,
        submitted_at=submitted_at,
        jurisdiction_id=jid,
        correct_url=correct,
        other_url=other,
    )


class TaskStore:
    """``bronze.bronze_saved_page_task`` over a psycopg2 connection. Creates the table if missing; never deletes."""

    def __init__(self, conn) -> None:
        self.conn = conn

    def ensure(self) -> None:
        with self.conn.cursor() as cur:
            cur.execute(DDL)
        self.conn.commit()

    def add(self, tasks: Iterable[SavedPageTask]) -> int:
        """Insert tasks whose URL isn't queued yet; a URL already queued keeps its status. Returns rows added."""
        added = 0
        with self.conn.cursor() as cur:
            for t in tasks:
                cur.execute(
                    "INSERT INTO bronze.bronze_saved_page_task (url, state_code, kind, reason) "
                    "VALUES (%s, %s, %s, %s) ON CONFLICT (url) DO NOTHING",
                    (t.url, t.state_code, t.kind, t.reason),
                )
                added += cur.rowcount
        self.conn.commit()
        return added

    def add_government_sites(self) -> int:
        """Queue the blocked government websites that aren't queued yet (#5754). Returns rows added."""
        with self.conn.cursor() as cur:
            cur.execute(GOVERNMENT_TASKS_SQL)
            added = cur.rowcount
        self.conn.commit()
        return added

    def get(self, task_id: int) -> SavedPageTask | None:
        with self.conn.cursor() as cur:
            cur.execute(f"SELECT {_COLUMNS} FROM bronze.bronze_saved_page_task WHERE task_id = %s", (task_id,))
            r = cur.fetchone()
        return _row(r) if r else None

    def next_todo(self, after: int = 0) -> SavedPageTask | None:
        """The first task to do after ``after``, wrapping round to the start."""
        with self.conn.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM bronze.bronze_saved_page_task WHERE status = 'todo' "
                "ORDER BY (task_id <= %s), task_id LIMIT 1",
                (after,),
            )
            r = cur.fetchone()
        return _row(r) if r else None

    def previous(self, before: int) -> SavedPageTask | None:
        """The task just before ``before``, whatever its status (for the Previous button)."""
        with self.conn.cursor() as cur:
            cur.execute(
                f"SELECT {_COLUMNS} FROM bronze.bronze_saved_page_task WHERE task_id < %s "
                "ORDER BY task_id DESC LIMIT 1",
                (before,),
            )
            r = cur.fetchone()
        return _row(r) if r else None

    def save(self, task: SavedPageTask) -> None:
        """Write a task's status and what its save yielded."""
        if task.task_id is None:
            raise ValueError("task has no task_id; add it to the store first")
        with self.conn.cursor() as cur:
            cur.execute(
                "UPDATE bronze.bronze_saved_page_task SET status = %s, saved_path = %s, links_found = %s, "
                "submitted_at = %s, correct_url = %s WHERE task_id = %s",
                (task.status, task.saved_path, task.links_found, task.submitted_at, task.correct_url, task.task_id),
            )
            if task.jurisdiction_id:
                for s in task.sources:
                    cur.execute(
                        SOURCE_SQL,
                        (task.jurisdiction_id, task.state_code, s.platform, s.url, s.media, FOUND_ON, task.submitted_at),
                    )
        self.conn.commit()

    def progress(self) -> dict[str, int]:
        with self.conn.cursor() as cur:
            cur.execute("SELECT status, count(*) FROM bronze.bronze_saved_page_task GROUP BY 1")
            counts = {s: int(n) for s, n in cur.fetchall()}
        out = {s: counts.get(s, 0) for s in ("todo", "done", "skipped")}
        out["total"] = sum(out.values())
        return out


def main(argv: list[str] | None = None) -> int:
    import psycopg2

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=("build", "progress"))
    ap.add_argument("--dsn", default=None, help="default: OPEN_NAVIGATOR_DATABASE_URL")
    ap.add_argument("--state", action="append", help="limit build to these states (repeatable)")
    ap.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    ap.add_argument("--league-dir", type=Path, default=LEAGUE_CACHE_DIR, help="league-of-cities cache (#2767)")
    ap.add_argument(
        "--kind", choices=("all", "government_site", "state_directory", "league"), default="all", help="which tasks to build"
    )
    args = ap.parse_args(argv)
    conn = psycopg2.connect(args.dsn or os.environ["OPEN_NAVIGATOR_DATABASE_URL"])
    try:
        store = TaskStore(conn)
        store.ensure()
        if args.command == "build":
            tasks = []
            if args.kind in ("all", "government_site"):
                logger.success("{} blocked government websites queued", store.add_government_sites())
            if args.kind in ("all", "state_directory"):
                tasks += tasks_from_cache(args.cache_dir, args.state)
            if args.kind in ("all", "league"):
                tasks += league_tasks_from_cache(args.league_dir, args.state)
            added = store.add(tasks)
            logger.success("{} pages need saving; {} new tasks queued", len(tasks), added)
        p = store.progress()
        logger.info("done {done} / skipped {skipped} / to do {todo} (of {total})", **p)
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
