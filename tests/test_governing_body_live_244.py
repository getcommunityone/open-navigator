"""#244: the city-or-county answer, checked against the live Census Geocoder at points near city limits.

Marked ``live``: it runs only with ``RUN_LIVE_TESTS=1`` (conftest.py), because it calls the Census Geocoder. Every point
is a public building (a city hall, a township office, a casino, a mall), never a home. The expected answers are what
Census returned on 2026-12-16; a failure means Census boundaries moved or our layer rule broke, so read the message.

    RUN_LIVE_TESTS=1 python -m pytest -q tests/test_governing_body_live_244.py
"""

from __future__ import annotations

import asyncio

import pytest

from api.routes import governing_body as gb

pytestmark = pytest.mark.live

# (latitude, longitude, basis, governing body's Census name, its GEOID, county GEOID)
CASES = [
    # Tuscaloosa and Northport face each other across the Black Warrior River: two cities, one county.
    (33.2105, -87.5656, "incorporated_place", "Tuscaloosa city", "0177256", "01125"),
    (33.2401, -87.5925, "incorporated_place", "Northport city", "0155200", "01125"),
    # The Strip has a Las Vegas address but sits outside the city's limits: Clark County governs it.
    (36.1671, -115.1493, "incorporated_place", "Las Vegas city", "3240000", "32003"),
    (36.1137, -115.1729, "county", "Clark County", "32003", "32003"),
    # Township governments, outside every incorporated place. Okemos is a census-designated place, not a government,
    # so the township governs, never "Okemos".
    (40.6988, -80.1097, "town_or_township", "Cranberry township", "4201916920", "42019"),
    (42.7291, -84.4132, "town_or_township", "Meridian charter township", "2606553140", "26065"),
    # Cities in the two other states checked.
    (40.7382, -74.1724, "incorporated_place", "Newark city", "3451000", "34013"),
    (44.8835, -93.3292, "incorporated_place", "Edina city", "2718188", "27053"),
]


def _answers() -> dict[tuple[float, float], tuple]:
    async def go() -> dict[tuple[float, float], tuple]:
        out: dict[tuple[float, float], tuple] = {}
        for latitude, longitude, *_ in CASES:
            areas = await gb.census_point(latitude, longitude)
            assert areas, f"Census found no area at {latitude}, {longitude}"
            basis, governing, county = gb.pick_bodies(areas)
            out[(latitude, longitude)] = (
                basis,
                governing and governing.get("NAME"),
                governing and governing.get("GEOID"),
                county and county.get("GEOID"),
            )
            await asyncio.sleep(1.0)  # one request at a time, slowly (AGENTS.md, scraping)
        return out

    return asyncio.run(go())


@pytest.fixture(scope="module")
def answers() -> dict[tuple[float, float], tuple]:
    return _answers()


@pytest.mark.parametrize(("latitude", "longitude", "basis", "name", "geoid", "county_geoid"), CASES, ids=[c[3] for c in CASES])
def test_governing_body_near_city_limits(answers, latitude, longitude, basis, name, geoid, county_geoid) -> None:
    assert answers[(latitude, longitude)] == (basis, name, geoid, county_geoid)
