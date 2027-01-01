"""Read archive.org's newest copy of a government's website when the site itself won't answer us (#5964).

Run: ``python -m ingestion.jurisdiction_urls.archive_copy [--limit N] [--dry-run] [--titles FILE]``

Many governments refuse automated visits or drop the connection. Once the VPN and the home line have both been tried
(``check --read-page``, then ``--home-line``), the last place to look is the Internet Archive. A recent copy that names the
place, by the same proof as a page we read ourselves, shows the address is that government's.

A copy isn't a visit. The row is saved with ``source = 'archive_named'`` (or ``archive_read`` when the copy proves nothing) and
``error = 'archive_copy: <date of the copy>'``, so it never counts as an address that worked, and whoever uses it can say how
old it is. One request at a time; a 403 or 429 from archive.org stops the run.
"""

from __future__ import annotations

import argparse
import csv
import re
import time
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
from core_lib.http import USER_AGENT
from dotenv import load_dotenv
from loguru import logger
from sqlalchemy import text

from ingestion.jurisdiction_urls.check import (
    BLOCK_STATUSES,
    GOVERNMENT_HOST,
    PAGE_READ,
    TABLE,
    Candidate,
    CheckResult,
    host_of,
    names_its_place,
    normalize_url,
    page_words,
    taken_over,
    write_batch,
)

ARCHIVE_NAMED, ARCHIVE_READ = "archive_named", "archive_read"
ASK = "https://web.archive.org/web/{today}id_/{url}"
#: an older copy may show a site somebody else holds by now
MAX_AGE = timedelta(days=183)
SECONDS_BETWEEN = 1.0
SAVE_EVERY = 25
COPY = re.compile(r"/web/(\d{8})\d*(?:id_)?/(.+)$")


def load_unanswered(engine) -> list[Candidate]:
    """The website each place shows, when its last check was refused or cut off. The largest places come first.

    A government name that refuses us (403) is known to be up, so only its silence needs a copy.
    """
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "WITH last AS (SELECT DISTINCT ON (jurisdiction_id, site) jurisdiction_id, site, status_code, error, source "
                "FROM (SELECT *, regexp_replace(lower(url), '^https?://(www\\.)?|/+$', '', 'g') AS site "
                f"FROM {TABLE} WHERE checked_at > now() - make_interval(days => 30)) AS c "
                "ORDER BY jurisdiction_id, site, checked_at DESC) "
                "SELECT j.jurisdiction_id, j.website_url, j.display_name, j.jurisdiction_type, last.status_code "
                "FROM public.jurisdictions AS j JOIN last ON last.jurisdiction_id = j.jurisdiction_id "
                "AND last.site = regexp_replace(lower(j.website_url), '^https?://(www\\.)?|/+$', '', 'g') "
                f"WHERE coalesce(last.source, '') NOT IN ('{ARCHIVE_NAMED}', '{ARCHIVE_READ}') "
                "AND (last.status_code IN (401, 403, 406, 429, 503) OR (last.status_code IS NULL "
                "AND last.error ~ '^(timeout|ConnectError|RemoteProtocolError|ReadError)')) "
                "ORDER BY j.population DESC NULLS LAST, j.jurisdiction_id"
            )
        ).all()
    return [
        Candidate(jid, normalize_url(url), PAGE_READ, name or "", kind or "")
        for jid, url, name, kind, status in rows
        if normalize_url(url) and not (status and GOVERNMENT_HOST.search(host_of(normalize_url(url))))
    ]


def judge(cand: Candidate, resp: httpx.Response, today: date) -> tuple[CheckResult, str]:
    """What archive.org's answer proves, and the copy's title."""
    found = COPY.search(str(resp.url))
    copied = datetime.strptime(found[1], "%Y%m%d").date() if found else None
    title, source, error = "", ARCHIVE_READ, "archive_copy: none"
    if resp.status_code == 200 and copied:
        title, error = page_words(resp.text)[0], f"archive_copy: {copied}"
        why = taken_over(resp.text)
        if why:
            error = f"taken_over: {why} (archive_copy: {copied})"
        elif today - copied <= MAX_AGE and names_its_place(resp.text, cand.name, cand.kind):
            source = ARCHIVE_NAMED
    return CheckResult(
        cand.jurisdiction_id, cand.url, datetime.now(UTC), resp.status_code, found[2] if found else None, error, source
    ), title


def read_copies(cands, client: httpx.Client, save, today: date, pause: float = SECONDS_BETWEEN) -> dict[tuple[str, str], str]:
    titles: dict[tuple[str, str], str] = {}
    pending: list[CheckResult] = []
    seen: Counter[str] = Counter()
    for n, cand in enumerate(cands, 1):
        try:
            resp = client.get(ASK.format(today=f"{today:%Y%m%d}", url=cand.url))
        except (httpx.HTTPError, httpx.InvalidURL) as exc:  # archive.org's trouble, not the site's: nothing is saved, so a later run asks again
            seen[type(exc).__name__] += 1
        else:
            if resp.status_code in BLOCK_STATUSES and not COPY.search(str(resp.url)):
                logger.warning("archive.org answered {}: stopping after {:,}", resp.status_code, n - 1)
                break
            if resp.status_code == 429:
                logger.warning("archive.org asked us to slow down: stopping after {:,}", n - 1)
                break
            row, title = judge(cand, resp, today)
            titles[(cand.jurisdiction_id, cand.url)] = title
            seen[row.source] += 1
            pending.append(row)
        if len(pending) >= SAVE_EVERY:
            save(pending)
            pending = []
        if n % 250 == 0:
            logger.info("{:,} asked: {}", n, dict(seen))
        time.sleep(pause)
    if pending:
        save(pending)
    logger.success("Asked archive.org about {:,} websites: {}", sum(seen.values()), dict(seen))
    return titles


def main(argv: list[str] | None = None) -> None:
    from core_lib.db import get_sync_engine
    from scrapers.net.public_dns import public_dns_transport

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--limit", type=int, help="ask about at most N websites")
    p.add_argument("--dry-run", action="store_true", help="read but write nothing")
    p.add_argument("--titles", type=Path, metavar="FILE", help="save each copy's title as CSV")
    args = p.parse_args(argv)
    load_dotenv(Path(__file__).resolve().parents[5] / ".env")
    engine = get_sync_engine()
    cands = load_unanswered(engine)[: args.limit]
    logger.info("{:,} websites didn't answer us", len(cands))
    save = (lambda rows: None) if args.dry_run else (lambda rows: write_batch(engine, rows))
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=30, transport=public_dns_transport()
    ) as client:
        titles = read_copies(cands, client, save, datetime.now(UTC).date())
    if args.titles:
        with args.titles.open("w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["jurisdiction_id", "url", "title"])
            out.writerows([*key, title] for key, title in titles.items())


if __name__ == "__main__":
    main()
