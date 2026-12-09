"""#2739: other official lists of local-government websites become state-directory link rows. No network."""

from __future__ import annotations

from datetime import UTC, datetime

from ingestion.state_directories.alt_sources import SOURCES, ny_rows, source_rows

NY_CSV = """SWIS Code,Type Code,Type,County Name,City Name,Town Name,Village Name,2nd County,Website,Municipality,GNIS ID,State FIPS,County Code,County FIPS
010100,2,City,Albany,Albany,,,,http://www.albanyny.org,Albany,978659,36,001,36001
012000,3,Town,Albany,,Bethlehem,,,www.townofbethlehem.org,Bethlehem,978736,36,001,36001
012001,4,Village,Albany,,,Altamont,,,Altamont,978672,36,001,36001
010000,1,County,Albany,,,,,http://www.albanycounty.com,Albany,974099,36,001,36001
"""
WHEN = datetime(2026, 12, 9, tzinfo=UTC)


def test_ny_rows_name_the_place_and_its_class():
    rows = ny_rows(NY_CSV, "https://data.ny.gov/x.csv", WHEN)
    by_anchor = {r["anchor_text"]: r for r in rows}
    assert set(by_anchor) == {"City of Albany", "Town of Bethlehem"}  # no website: Altamont; counties not listed
    assert by_anchor["Town of Bethlehem"]["link_url"] == "http://www.townofbethlehem.org"
    assert by_anchor["City of Albany"]["link_host"] == "www.albanyny.org"
    assert by_anchor["Town of Bethlehem"]["source_gnis_id"] == "978736"  # #2747: matched on GNIS, not name
    assert all(r["state_code"] == "NY" and r["page_url"] == "https://data.ny.gov/x.csv" for r in rows)


def test_html_source_keeps_off_site_links_only():
    src = next(s for s in SOURCES if s.state == "ND")
    html = (
        "<html><body><a href='https://www.bismarcknd.gov/'>Bismarck</a>"
        "<a href='/government/other'>Other</a></body></html>"
    )
    rows = source_rows(src, html, WHEN)
    assert [(r["anchor_text"], r["link_url"]) for r in rows] == [("Bismarck", "https://www.bismarcknd.gov/")]
    assert rows[0]["source_gnis_id"] is None
