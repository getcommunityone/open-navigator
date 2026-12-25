"""How to ask a private foundation for money, from its latest Form 990-PF (#5230).

Part XIV line 2 of the form says who to write to, what to send, the deadlines and the restrictions, or has a ticked box
saying the foundation gives only to charities it chooses. The GivingTuesday datamarts leave that section out, so this
reads the filing itself, from the public data lake link ``bronze_990pf_grants`` already holds.

Only foundations on the funders list (``gold.funder_topic_state``) are read, one filing each: the newest we hold. Bronze
keeps the section whole, the contact's name included; ``foundation_application_info`` decides what is served.

Usage::

    python -m ingestion.givingtuesday.pf_application --dry-run
    python -m ingestion.givingtuesday.pf_application --limit 20
    python -m ingestion.givingtuesday.pf_application
"""

from __future__ import annotations

import argparse
import json
import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx
from loguru import logger

from ingestion.givingtuesday.efile import _elem_to_obj, _strip_ns
from ingestion.org_events.db import dsn
from ingestion.org_events.fetch import USER_AGENT

TABLE = "bronze.bronze_990pf_application_info"
#: Give up after this many failures in a row: the host is down or refusing.
MAX_FAILURES = 5

DDL = f"""
create table if not exists {TABLE} (
    foundation_ein text primary key,
    tax_year integer,
    source_url text not null,
    only_preselected boolean not null,
    application_info jsonb not null,
    fetched_at timestamptz not null default now()
)
"""

# The largest foundations by grants on the list go first, so a run that stops early has done the ones readers see most.
CANDIDATES_SQL = f"""
with funder as (
    select grantor_ein, sum(total_amount) as total from gold.funder_topic_state group by grantor_ein
),
latest as (
    select distinct on (g.filerein) g.filerein as ein, g.taxyear::integer as tax_year, g.url
    from bronze.bronze_990pf_grants g
    join funder f on f.grantor_ein = g.filerein
    where g.url like 'https://%%.xml'
    order by g.filerein, g.taxyear::integer desc, g.taxperend desc, g.url desc
)
select l.ein, l.tax_year, l.url
from latest l
join funder f on f.grantor_ein = l.ein
left join {TABLE} b on b.foundation_ein = l.ein
where b.source_url is distinct from l.url
order by f.total desc, l.ein
limit %(limit)s
"""

UPSERT_SQL = f"""
insert into {TABLE} (foundation_ein, tax_year, source_url, only_preselected, application_info, fetched_at)
values (%s, %s, %s, %s, %s, now())
on conflict (foundation_ein) do update set tax_year = excluded.tax_year, source_url = excluded.source_url,
    only_preselected = excluded.only_preselected, application_info = excluded.application_info, fetched_at = now()
"""


def parse_application_info(xml: bytes) -> tuple[bool, list[dict[str, Any]]] | None:
    """(box ticked, the application entries as printed), or None when the filing is not a Form 990-PF."""
    root = ET.fromstring(xml)
    form = next((e for e in root.iter() if _strip_ns(e.tag) == "IRS990PF"), None)
    if form is None:
        return None
    ticked = False
    entries: list[dict[str, Any]] = []
    for e in form.iter():
        tag = _strip_ns(e.tag)
        if tag == "OnlyContriToPreselectedInd":
            ticked = (e.text or "").strip().lower() in {"x", "1", "true"}
        elif tag == "ApplicationSubmissionInfoGrp":
            entry = _elem_to_obj(e)
            if isinstance(entry, dict):
                entries.append(entry)
    return ticked, entries


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--pause", type=float, default=0.5, help="Seconds between requests.")
    ap.add_argument("--dsn", default="")
    ap.add_argument("--dry-run", action="store_true", help="Count the filings to read and stop.")
    args = ap.parse_args(argv)

    import psycopg2

    with psycopg2.connect(dsn(args.dsn)) as conn, conn.cursor() as cur:
        cur.execute(DDL)
        conn.commit()
        cur.execute(CANDIDATES_SQL, {"limit": args.limit})
        rows = cur.fetchall()
        conn.commit()
        logger.info("{:,} filings to read", len(rows))
        if args.dry_run:
            return 0
        saved = failures = 0
        with httpx.Client(timeout=30.0, headers={"User-Agent": USER_AGENT}) as http:
            for i, (ein, tax_year, url) in enumerate(rows, 1):
                try:
                    resp = http.get(url)
                    if resp.status_code in (403, 429):
                        logger.error("The data lake refused ({}): stopping after {:,} filings", resp.status_code, saved)
                        return 1
                    resp.raise_for_status()
                    parsed = parse_application_info(resp.content)
                except (httpx.HTTPError, ET.ParseError) as err:
                    failures += 1
                    logger.warning("Filing {} unreadable ({})", url.rsplit("/", 1)[-1], type(err).__name__)
                    if failures >= MAX_FAILURES:
                        logger.error("{} failures in a row: stopping after {:,} filings", failures, saved)
                        return 1
                    continue
                failures = 0
                if parsed is None:
                    logger.warning("Filing {} is not a Form 990-PF", url.rsplit("/", 1)[-1])
                    continue
                cur.execute(UPSERT_SQL, (ein, tax_year, url, parsed[0], json.dumps(parsed[1])))
                conn.commit()
                saved += 1
                if i % 100 == 0:
                    logger.info("{:,}/{:,} read", i, len(rows))
                time.sleep(args.pause)
    logger.success("{:,} of {:,} filings saved", saved, len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
