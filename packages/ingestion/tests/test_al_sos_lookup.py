from datetime import UTC, datetime
from pathlib import Path

from ingestion.al_sos.lookup import office_id, to_rows
from scrapers.al_sos.lookup import parse_county_slugs, parse_entries

FIX = Path(__file__).parent / "fixtures" / "al_sos"


def test_county_page_parse():
    rows = parse_entries((FIX / "county_autauga.html").read_text(), "county")
    titles = [r["office_title"] for r in rows]
    assert "Sheriff" in titles and "Judge of Probate" in titles
    jp = next(r for r in rows if r["office_title"] == "Judge of Probate")
    assert jp["name"] == "Kim Kervin"
    assert jp["county"] == "Autauga"
    assert jp["physical_address"].startswith("176 W Fifth Street")
    assert jp["phone"] == "(334) 361-3728"
    bor = next(r for r in rows if r["office_title"] == "Board of Registrars")
    assert bor["name"] is None


def test_aggregate_page_parse():
    rows = parse_entries((FIX / "probate_judges.html").read_text(), "probate-judges")
    assert len(rows) == 2
    assert rows[0]["county"] == "Autauga"
    assert rows[0]["office_title"] == "Judge of Probate"
    assert rows[0]["name"] == "Kim Kervin"
    assert rows[1]["name"] == "Harry D'Olive Jr."


def test_county_slugs():
    slugs = parse_county_slugs((FIX / "counties.html").read_text())
    assert slugs == ["autauga", "baldwin", "barbour"]


def test_office_id_stable_and_unique():
    e = {
        "page": "bor",
        "office_title": "X",
        "county": "A",
        "physical_address": "1 Main",
    }
    assert office_id(e) == office_id(dict(e))
    assert office_id(e) != office_id({**e, "county": "B"})
    rows = to_rows([e, dict(e)], datetime.now(UTC))
    assert len(rows) == 1
