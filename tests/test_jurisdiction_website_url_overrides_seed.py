"""Contract checks for dbt_project/seeds/jurisdiction_website_url_overrides.csv.

The seed feeds ``intermediate.int_jurisdiction_websites`` as ``website_source = 'override'``,
which ranks first in the meeting crawler's homepage candidates
(``WEBSITE_SOURCE_PRIORITY_ORDER_SQL``).
"""

from __future__ import annotations

import csv
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = ROOT / "dbt_project" / "seeds" / "jurisdiction_website_url_overrides.csv"


def _rows() -> list[dict[str, str]]:
    with SEED_PATH.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_override_rows_are_well_formed_and_unique() -> None:
    rows = _rows()
    assert rows, "seed is empty"
    pairs = [(r["jurisdiction_id"].strip(), r["website_url"].strip()) for r in rows]
    assert len(pairs) == len(set(pairs)), "duplicate (jurisdiction_id, website_url) pair"
    for jid, url in pairs:
        assert jid, "blank jurisdiction_id"
        parsed = urlparse(url)
        assert parsed.scheme == "https" and parsed.netloc, f"{jid}: not an absolute https URL: {url!r}"


def test_appling_county_lists_its_real_county_domain() -> None:
    """#3829: Appling's commissioners roster lives on applingcountyga.org (?page_id=1464).

    Without this row the crawl only tried www.baxley.org and applingcounty.gov, so the
    roster page was never a crawl candidate.
    """
    hosts = {
        urlparse(r["website_url"].strip()).netloc.lower()
        for r in _rows()
        if r["jurisdiction_id"].strip() == "appling_13001"
    }
    assert "applingcountyga.org" in hosts


def test_a_town_gets_its_own_site_not_a_same_name_town_s() -> None:
    """The Dec 25 list put Wood County's Seneca on Crawford County's, and the Town of Almond on the village inside it."""
    sites = {r["jurisdiction_id"].strip(): urlparse(r["website_url"].strip()).hostname for r in _rows()}
    assert sites["seneca_5514172575"] == "townofsenecawoodcowi.gov"
    assert "seneca_5502372500" not in sites
    assert sites["almond_3600301451"] == "www.townofalmondny.gov"
    assert "almond_3601440" not in sites
