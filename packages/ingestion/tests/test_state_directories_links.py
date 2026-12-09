from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

from ingestion.state_directories.links import page_rows
from ingestion.state_directories.names import normalize_name
from scrapers.state_directories.crawl import is_bot_check
from scrapers.state_directories.parse import Link, extract_links, looks_directory_like

FIX = Path(__file__).parent / "fixtures" / "state_directories"
HTML = (FIX / "page.html").read_text()


def test_extract_links_absolute_cleaned_and_skips_mailto():
    links = {
        link.url: link.text
        for link in extract_links(HTML, "https://dir.example.gov/lists/")
    }
    assert links["https://cityoffoley.gov/"] == "City of Foley"
    assert links["https://dir.example.gov/lists/counties.html"] == "Counties"
    assert links["https://town.example.org/"] == "Town of X"
    assert not any(u.startswith("mailto") for u in links)


def test_page_rows_keep_offsite_only():
    rows = page_rows("AL", "https://dir.example.gov/lists/", HTML, datetime.now(UTC))
    hosts = {urlsplit(r["link_url"]).hostname for r in rows}
    assert hosts >= {"www.baldwincountyal.gov"}
    assert "dir.example.gov" not in hosts
    assert all(r["state_code"] == "AL" and r["link_host"] for r in rows)


def test_directory_heuristic():
    assert looks_directory_like(Link("https://x.gov/counties", "Counties"))
    assert looks_directory_like(Link("https://x.gov/p/b", "B"))
    assert not looks_directory_like(
        Link("https://x.gov/files/county.pdf", "County list")
    )
    assert not looks_directory_like(Link("https://x.gov/about", "About us"))


def test_bot_check_detection():
    assert is_bot_check("<title>Just a moment...</title>")
    assert not is_bot_check("<html>" + "county " * 20000 + "</html>")


def test_normalize_name():
    assert normalize_name("Baldwin County") == ("baldwin", "county")
    assert normalize_name("County of Baldwin") == ("baldwin", "county")
    assert normalize_name("City of Foley") == ("foley", "city")
    assert normalize_name("Foley") == ("foley", None)
    assert normalize_name("Town of St. Mary's") == ("stmarys", "city")
    assert normalize_name("Lincoln Parish") == ("lincoln", "county")
    assert normalize_name("Anchorage Borough") == ("anchorage", None)
    # #2747: a township is a county subdivision, never the same-named city
    assert normalize_name("Afton Township") == ("afton", "township")
    assert normalize_name("Township of Ocean") == ("ocean", "township")
    assert normalize_name("Clinton Charter Township") == ("clinton", "township")
