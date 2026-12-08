"""TML directory parsers (#2520) against saved pages of city 1299 (Atlanta, Cass County) and one individual."""

from datetime import UTC, datetime
from pathlib import Path

from ingestion.tml import directory as d
from scrapers.tml import directory as crawl

FIX = Path(__file__).parent / "fixtures" / "tml"
NOW = datetime(2026, 12, 8, tzinfo=UTC)


def _read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def test_search_city_ids_deduped():
    ids = crawl.city_ids(_read("search-cass.html"))
    assert len(ids) == 9 and "1299" in ids and len(set(ids)) == len(ids)


def test_county_search_url():
    assert crawl.county_search_url("Cass").endswith(
        "search%5Bcounty%5D=Cass&search%5Btype%5D=county"
    )


def test_bot_check():
    assert crawl.is_bot_check("<title>Just a moment...</title>")
    assert not crawl.is_bot_check(_read("city-1299.html"))


def test_parse_city():
    c = d.parse_city(1299, _read("city-1299.html"), NOW)
    assert c["name"] == "City of Atlanta"
    assert c["county"] == "Cass" and c["state_code"] == "TX" and c["state"] == "Texas"
    assert c["website_url"] == "http://www.atlantatexas.org"
    assert c["phone"] == "(903) 796-2192"
    assert c["address"] == "PO Box 669 Atlanta, TX 75551-0669"
    assert c["population"] == 5638 and c["year_incorporated"] == 1872
    assert c["government_type"] == "Home Rule" and c["fiscal_year_start"] == "10/01"
    assert c["member_type"] == "Member City" and c["region"] == "15-Tyler-Longview Area"
    assert c["source_url"] == "https://directory.tml.org/profile/city/1299"


def test_parse_city_officials():
    off = d.parse_city_officials(_read("city-1299.html"))
    assert (109147, "Mayor", "Marshall James Brooks") in off
    assert (106378, "City Council, Dist 4", "Larry Breashears") in off
    assert len(off) == len(set(off)) >= 9
    assert crawl.individual_ids(_read("city-1299.html"))[0] == "109147"


def test_parse_individual():
    i = d.parse_individual(_read("individual-106378.html"))
    assert i == {
        "name": "Larry Breashears",
        "city": "City of Atlanta",
        "title": "City Council, Dist 4",
        "phone": "(903) 796-2192",
        "address": "PO Box 669 Atlanta, TX 75551-0669",
    }


def test_parse_cache(tmp_path):
    (tmp_path / "city").mkdir()
    (tmp_path / "individual").mkdir()
    (tmp_path / "city" / "1299.html").write_text(_read("city-1299.html"))
    (tmp_path / "individual" / "106378.html").write_text(
        _read("individual-106378.html")
    )
    cities, officials = d.parse_cache(tmp_path)
    assert len(cities) == 1
    keys = {(o["tml_individual_id"], o["title"]) for o in officials}
    assert len(keys) == len(officials)
    o = next(o for o in officials if o["tml_individual_id"] == 106378)
    assert o["name"] == "Larry Breashears" and o["phone"] == "(903) 796-2192"
