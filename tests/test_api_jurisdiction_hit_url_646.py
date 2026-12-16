"""#646: a jurisdiction search hit links to the place page Places uses, never /jurisdictions/{geoid} (no route)."""

from __future__ import annotations

from test_api_special_district_search_2873 import _run

_ROW = {
    "name": "Tuscaloosa", "type": "city", "state_code": "AL", "state": "Alabama", "county": None,
    "geoid": "0177256", "population": 110602, "latitude": 33.2, "longitude": -87.5, "website_url": None,
    "jurisdiction_id": "tuscaloosa_0177256", "district_function_code": None, "district_function": None,
    "is_tracked": True, "tracked_rank": 0, "score": 1.0,
}


def test_hit_with_geoid_links_to_place_meetings(monkeypatch):
    _, out = _run(monkeypatch, rows=[_ROW], query="Tuscaloosa", limit=1)
    assert out[0].url == "/jurisdiction/0177256/meetings"


def test_hit_without_geoid_opens_places_search_for_its_name(monkeypatch):
    _, out = _run(monkeypatch, rows=[{**_ROW, "geoid": None, "name": "St. Mary's"}], query="St. Mary", limit=1)
    assert out[0].url == "/jurisdictions?q=St.%20Mary%27s"
