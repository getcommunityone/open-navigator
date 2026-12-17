"""#244: the city-or-county answer, checked against the live Census Geocoder at addresses near city limits.

Marked ``live``: it runs only with ``RUN_LIVE_TESTS=1`` (conftest.py), because it calls the Census Geocoder. Every address
is a public building (a city hall, a township office, a casino, a mall), never a home. The expected answers are what
Census returned on 2026-12-16; a failure means Census boundaries moved or our layer rule broke, so read the message.

    RUN_LIVE_TESTS=1 python -m pytest -q tests/test_governing_body_live_244.py
"""

from __future__ import annotations

import asyncio

import pytest

from api.routes import governing_body as gb

pytestmark = pytest.mark.live

# (address, basis, governing body's Census name, its GEOID, county GEOID)
CASES = [
    # Tuscaloosa and Northport face each other across the Black Warrior River: two cities, one county.
    ("2201 University Blvd, Tuscaloosa, AL 35401", "incorporated_place", "Tuscaloosa city", "0177256", "01125"),
    ("3500 McFarland Blvd, Northport, AL 35476", "incorporated_place", "Northport city", "0155200", "01125"),
    # The Strip has a Las Vegas address but sits outside the city's limits: Clark County governs it.
    ("495 S Main St, Las Vegas, NV 89101", "incorporated_place", "Las Vegas city", "3240000", "32003"),
    ("3600 S Las Vegas Blvd, Las Vegas, NV 89109", "county", "Clark County", "32003", "32003"),
    # Township governments, outside every incorporated place. Okemos is a census-designated place, not a government,
    # so the township governs, never "Okemos".
    ("2525 Rochester Rd, Cranberry Township, PA 16066", "town_or_township", "Cranberry township", "4201916920", "42019"),
    ("5151 Marsh Rd, Okemos, MI 48864", "town_or_township", "Meridian charter township", "2606553140", "26065"),
    # Cities in the two other states checked.
    ("124 Halsey St, Newark, NJ 07102", "incorporated_place", "Newark city", "3451000", "34013"),
    ("6600 France Ave S, Edina, MN 55435", "incorporated_place", "Edina city", "2718188", "27053"),
]


def _answers() -> dict[str, tuple]:
    async def go() -> dict[str, tuple]:
        out: dict[str, tuple] = {}
        for address, *_ in CASES:
            match = await gb.census_match(address)
            assert match, f"Census found no match for {address!r}"
            basis, governing, county = gb.pick_bodies(match.get("geographies") or {})
            out[address] = (
                basis,
                governing and governing.get("NAME"),
                governing and governing.get("GEOID"),
                county and county.get("GEOID"),
            )
            await asyncio.sleep(1.0)  # one request at a time, slowly (AGENTS.md, scraping)
        return out

    return asyncio.run(go())


@pytest.fixture(scope="module")
def answers() -> dict[str, tuple]:
    return _answers()


@pytest.mark.parametrize(("address", "basis", "name", "geoid", "county_geoid"), CASES, ids=[c[0] for c in CASES])
def test_governing_body_near_city_limits(answers, address, basis, name, geoid, county_geoid) -> None:
    assert answers[address] == (basis, name, geoid, county_geoid)
