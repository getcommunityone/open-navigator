"""#2709: job center geocoding rows (no live calls)."""

from ingestion.geocode.backfill_job_resources import (
    NOMINATIM_TARGETS_SQL,
    Target,
    census_rows,
    nominatim_row,
    rows_to_targets,
    state_name_to_code,
)
from ingestion.geocode.census_batch import CensusGeocodeResult
from ingestion.geocode.nominatim import NominatimResult

T = Target("ajc:1", "1 A St", "Mobile", "AL", "36601")


def test_targets_need_street_city_and_state():
    rows = [
        ("ajc:1", " 1 A St ", "Mobile", "AL", "36601-1"),
        ("ajc:2", None, "X", "AL", ""),
        ("ajc:3", "2 B", "Y", "", ""),
    ]
    [t] = rows_to_targets(rows)
    assert t.query_text == "1 A St, Mobile, AL 36601-1"
    assert t.to_census().zip_code == "36601"


def test_census_match_and_miss_are_recorded():
    rows = census_rows(
        [T],
        [
            CensusGeocodeResult("ajc:1", False, None, None, None),
            CensusGeocodeResult("zz", True, 1.0, 2.0, "x"),
        ],
    )
    assert rows == [
        ("ajc:1", T.query_text, None, None, "no_match", None, "census_batch")
    ]


def test_nominatim_keeps_a_match_only_in_the_same_state():
    ok = nominatim_row(T, NominatimResult(30.7, -88.0, "1 A St, Mobile", "Alabama"))
    assert ok[2:5] == (30.7, -88.0, "match") and ok[6] == "nominatim"
    bad = nominatim_row(T, NominatimResult(40.0, -80.0, "1 A St, Erie", "Pennsylvania"))
    assert bad[2] is None and bad[4] == "state_mismatch"
    assert nominatim_row(T, None)[4] == "no_match"


def test_nominatim_only_asks_census_misses_not_already_asked():
    assert (
        "geocode_source = 'census_batch'" in NOMINATIM_TARGETS_SQL
        and "'no_match'" in NOMINATIM_TARGETS_SQL
    )


def test_state_names():
    assert (
        state_name_to_code("Puerto Rico") == "PR"
        and state_name_to_code("nowhere") is None
    )
