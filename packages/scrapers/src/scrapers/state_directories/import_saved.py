"""Add a state directory page that a person saved in their own browser to the crawl cache (#2555).

Some state hosts refuse automated requests (403 over the VPN and from the home line). We don't get past that
with a browser identity or a headless browser (AGENTS.md, "Scraping"). The owner can open the public page in their
own browser and save it ("Webpage, HTML only"); this module files it under
``data/cache/state_directories/<ST>/<sha1-of-url>.html`` with an ``index.jsonl`` record, so
``python -m ingestion.state_directories.links`` loads its links like any crawled page.

    python -m scrapers.state_directories.import_saved --state TN \\
        --url https://www.tn.gov/directory/county-city-web-sites.html --file ~/Downloads/page.html
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from scrapers.state_directories.crawl import (
    CACHE_DIR,
    append_index,
    is_bot_check,
    url_key,
)


def import_saved(state: str, url: str, file: Path, cache_dir: Path = CACHE_DIR) -> Path:
    """Copy a saved page into the cache and record it. Refuses a saved bot-check page."""
    state = state.strip().upper()
    if len(state) != 2:
        raise ValueError(f"state must be a 2-letter code, got {state!r}")
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"url must be the page's original http(s) address, got {url!r}")
    return import_html(state, url, file.read_text(errors="replace"), file, cache_dir)


def import_html(
    state: str,
    url: str,
    html: str,
    file: Path | None = None,
    cache_dir: Path = CACHE_DIR,
    *,
    saved_at: datetime | None = None,
) -> Path:
    """File ``html`` as the cached copy of ``url``.

    ``file`` (the owner's saved copy) dates it; a page pasted into the save-a-page queue (#2767) has no file and passes
    ``saved_at`` instead.
    """
    state = state.strip().upper()
    if is_bot_check(html):
        raise ValueError(f"{file or url} is a bot-check page, not the directory")
    state_dir = cache_dir / state
    state_dir.mkdir(parents=True, exist_ok=True)
    dest = state_dir / f"{url_key(url)}.html"
    dest.write_text(html)
    if saved_at is None:
        saved_at = datetime.fromtimestamp(file.stat().st_mtime, UTC) if file else datetime.now(UTC)
    append_index(
        state_dir,
        {"url": url, "status": 200, "fetched_at": saved_at.isoformat(), "depth": 0, "source": "saved_by_owner"},
    )
    return dest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state", required=True)
    ap.add_argument("--url", required=True, help="the page's original address")
    ap.add_argument("--file", required=True, type=Path)
    args = ap.parse_args(argv)
    dest = import_saved(args.state, args.url, args.file.expanduser())
    logger.success("{}: filed {} as {}", args.state.upper(), args.url, dest.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
