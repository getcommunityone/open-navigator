"""#2678: help-resource geocoding rows."""

from ingestion.geocode.backfill_homeless_resources import (
    TARGETS_SQL,
    Target,
    result_rows,
    rows_to_targets,
)
from ingestion.geocode.census_batch import CensusGeocodeResult


def test_rows_become_targets_with_a_query_text():
    [t] = rows_to_targets([("hsd:1", " 12 Main St ", "Calera", "AL", "35040")])
    assert t.address == "12 Main St"
    assert t.query_text == "12 Main St, Calera, AL 35040"
    assert t.to_census().zip_code == "35040"


def test_match_keeps_the_point_and_no_match_is_recorded_without_one():
    targets = [
        Target("a", "1 A St", "X", "AL", ""),
        Target("b", "2 B St", "Y", "AL", ""),
    ]
    results = [
        CensusGeocodeResult("a", True, 33.1, -86.7, "1 A ST, X, AL"),
        CensusGeocodeResult("b", False, None, None, None),
        CensusGeocodeResult("zzz", True, 1.0, 2.0, "not ours"),
    ]
    rows = result_rows(targets, results)
    assert rows == [
        ("a", "1 A St, X, AL", 33.1, -86.7, "match", "1 A ST, X, AL", "census_batch"),
        ("b", "2 B St, Y, AL", None, None, "no_match", None, "census_batch"),
    ]


def test_withheld_locations_are_never_targets():
    assert "location_withheld" in TARGETS_SQL
    assert "NOT coalesce(r.location_withheld, false)" in TARGETS_SQL


def test_private_or_non_addresses_are_never_targets():
    assert "not disclosed" in TARGETS_SQL and "confidential" in TARGETS_SQL
