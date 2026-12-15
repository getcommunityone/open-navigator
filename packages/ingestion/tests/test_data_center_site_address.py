"""Data center site addresses, looked up once (#3482). Test-only values: nothing here is served."""

from ingestion.data_centers import site_address as sa


def test_building_address_reads_in_ordinary_capitals() -> None:
    assert sa.building_address("90 JERSEY AVENUE", "NEW BRUNSWICK") == "90 Jersey Avenue, New Brunswick"
    assert sa.building_address("425 2ND STREET SOUTH", None) == "425 2nd Street South"
    assert sa.building_address("  ", "HOOVER") is None


def test_a_home_is_never_a_site_address() -> None:
    assert sa.building_address("12 ELM STREET", "HOOVER", "Residential") is None
    assert sa.building_address("1 DATA WAY", "HOOVER", "Industrial") == "1 Data Way, Hoover"


def test_nominatim_gives_the_street_and_town_never_a_house_number() -> None:
    body = {"address": {"house_number": "12", "road": "Elm Street", "town": "Hoover", "state": "Alabama"}}
    assert sa.nominatim_address(body) == "Elm Street, Hoover"
    assert sa.nominatim_address({"address": {"road": "County Road 5"}}) == "County Road 5"
    assert sa.nominatim_address({"address": {"town": "Hoover"}}) is None


def test_reverse_params_name_the_point_and_the_contact_only_when_set() -> None:
    p = sa.reverse_params(33.4, -86.8, None)
    assert p["lat"] == "33.400000" and p["lon"] == "-86.800000" and p["format"] == "jsonv2" and "email" not in p
    assert sa.reverse_params(33.4, -86.8, "ops@example.test")["email"] == "ops@example.test"


class _Resp:
    def __init__(self, code: int) -> None:
        self.status_code = code


class _Fetcher:
    def __init__(self, code: int) -> None:
        self.code = code

    def get_api(self, url, params=None):
        return _Resp(self.code)

    def sleep(self, s):
        raise AssertionError("a 403 or 429 stops at once, no retry")


def test_a_403_or_429_stops_the_run() -> None:
    for code in (403, 429):
        try:
            sa.reverse(_Fetcher(code), 33.4, -86.8, None)
        except sa.LookupStopped:
            continue
        raise AssertionError(f"HTTP {code} should stop the run")
