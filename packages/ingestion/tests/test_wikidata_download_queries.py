"""#2728: the bulk queries return only joinable places and counties."""

from ingestion.wikidata.download import (
    county_bulk_by_state_sparql,
    municipality_bulk_by_state_sparql,
)


def _required(query: str) -> list[str]:
    """Triple patterns outside OPTIONAL blocks."""
    return [ln.strip() for ln in query.splitlines() if ln.strip().startswith("?item") and "OPTIONAL" not in ln]


def test_city_query_requires_fips_place_code():
    q = municipality_bulk_by_state_sparql("MS")
    req = _required(q)
    assert "?item wdt:P774 ?fips ." in req
    assert any("wdt:P131+ wd:Q1494" in ln for ln in req)
    assert "OPTIONAL { ?item wdt:P774" not in q


def test_county_query_requires_fips_county_code_not_a_class():
    q = county_bulk_by_state_sparql("MS")
    req = _required(q)
    assert "?item wdt:P882 ?fips ." in req
    assert any("wdt:P131 wd:Q1494" in ln for ln in req)
    assert not any("wdt:P31" in ln for ln in req)
