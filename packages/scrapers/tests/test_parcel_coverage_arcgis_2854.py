"""Parcel publish coverage table and the ArcGIS dry run (#2854). No network, no upload."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pytest
from scrapers.parcels import arcgis, coverage

STATES = [
    {"state_code": "AL", "state": "Alabama", "statewide_status": "no", "statewide_url": "",
     "license_url": "", "republish_allowed": "unknown"},
    {"state_code": "WI", "state": "Wisconsin", "statewide_status": "yes", "statewide_url": "https://example.gov/wi",
     "license_url": "https://example.gov/wi/terms", "republish_allowed": "yes"},
    {"state_code": "TX", "state": "Texas", "statewide_status": "yes", "statewide_url": "https://example.gov/tx",
     "license_url": "", "republish_allowed": "no"},
    {"state_code": "OH", "state": "Ohio", "statewide_status": "yes", "statewide_url": "https://example.gov/oh",
     "license_url": "", "republish_allowed": "maybe"},
]  # fmt: skip


def _by_code(rows):
    return {(r["state_code"], r["county_fips"]): r for r in rows}


def test_statewide_rows_and_reasons() -> None:
    rows = _by_code(coverage.build_rows(STATES))
    assert rows[("AL", "")]["blocked_reason"] == coverage.NO_STATEWIDE
    assert rows[("WI", "")]["blocked_reason"] == ""
    assert rows[("WI", "")]["source_url"] == "https://example.gov/wi"
    assert rows[("TX", "")]["blocked_reason"] == coverage.NOT_ALLOWED
    assert rows[("OH", "")]["republish_allowed"] == "unknown"  # anything else reads as unknown
    assert rows[("OH", "")]["blocked_reason"] == coverage.NOT_CHECKED


def test_regenerate_keeps_what_a_person_filled_in_and_county_rows() -> None:
    existing = [
        {"state_code": "WI", "county_fips": "", "arcgis_item_id": "abc123", "published_at": "2027-01-20"},
        {"state_code": "TX", "county_fips": "", "blocked_reason": "asked the comptroller; no reply"},
        {"state_code": "AL", "county_fips": "01125", "state": "Alabama", "source_url": "https://example.gov/tusc",
         "republish_allowed": "yes", "blocked_reason": ""},
        {"state_code": "ZZ", "county_fips": "99999"},  # no such state: dropped
    ]  # fmt: skip
    rows = _by_code(coverage.build_rows(STATES, existing))
    assert rows[("WI", "")]["arcgis_item_id"] == "abc123"
    assert rows[("WI", "")]["published_at"] == "2027-01-20"
    assert rows[("TX", "")]["blocked_reason"] == "asked the comptroller; no reply"
    assert rows[("AL", "01125")]["source_url"] == "https://example.gov/tusc"
    assert ("ZZ", "99999") not in rows


def test_generated_reason_refreshes_when_the_source_changes() -> None:
    existing = [{"state_code": "OH", "county_fips": "", "blocked_reason": coverage.NOT_CHECKED}]
    states = [dict(STATES[3], republish_allowed="yes")]
    (row,) = coverage.build_rows(states, existing)
    assert row["blocked_reason"] == ""


def test_csv_has_the_contract_columns_and_one_row_per_key() -> None:
    text = coverage.to_csv(coverage.build_rows(STATES))
    reader = csv.DictReader(io.StringIO(text))
    assert tuple(reader.fieldnames or ()) == coverage.COLUMNS
    keys = [(r["state_code"], r["county_fips"]) for r in reader]
    assert len(keys) == len(set(keys)) == 4


def test_markdown_table_counts_and_links() -> None:
    md = coverage.to_markdown(coverage.build_rows(STATES))
    assert md.startswith("4 rows: 0 published on ArcGIS Online; republishing allowed 1, not allowed 1, not checked 2.")
    assert "| Wisconsin (WI) | statewide | [layer](https://example.gov/wi) | [terms](https://example.gov/wi/terms) | yes | no | — |" in md


def test_splice_doc_needs_markers() -> None:
    doc = f"before\n{coverage.DOC_START}\nold\n{coverage.DOC_END}\nafter\n"
    out = coverage.splice_doc(doc, "NEW\n")
    assert "old" not in out and "NEW" in out and out.startswith("before") and out.endswith("after\n")
    with pytest.raises(ValueError):
        coverage.splice_doc("no markers", "x")


def test_checked_in_seed_and_doc_are_current() -> None:
    assert coverage.main(["--check"]) == 0


# --- ArcGIS dry run ---------------------------------------------------------


def _parcels(tmp_path: Path, republish: str) -> Path:
    path = tmp_path / "parcels.geojson"
    feature = {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-87.5, 33.2]},
        "properties": {"PARCELID": "63-01", "SITUS_ADDR": "1 Main St", "ACRES": 2.5, "OWNER": "Jane Doe", "VALUE": 1},
    }
    path.write_text(json.dumps({"type": "FeatureCollection", "features": [feature]}), encoding="utf-8")
    sidecar = {
        "esri_endpoint": "https://example.gov/arcgis/rest/services/Parcels/MapServer/0",
        "fetched_at": "2026-12-16T10:00:00+00:00",
        "license_status": "public domain",
        "license_url": "https://example.gov/terms",
        "republish_allowed": republish,
    }
    (tmp_path / "parcels.geojson.source.json").write_text(json.dumps(sidecar), encoding="utf-8")
    return path


def test_dry_run_keeps_only_public_fields_and_credits_the_source(tmp_path: Path) -> None:
    item = arcgis.plan(_parcels(tmp_path, "yes"), "Test parcels")
    assert item["feature_count"] == 1
    props = item["features"][0]["properties"]
    assert set(props) <= set(arcgis.PUBLISHED_FIELDS)
    assert "OWNER" not in json.dumps(item) and "Jane Doe" not in json.dumps(item)
    assert props["source"].startswith("https://example.gov/arcgis")
    assert props["fetched_at"] == "2026-12-16T10:00:00+00:00"
    assert "https://example.gov/terms" in item["description"]
    assert "not Regrid data" in item["description"]


def test_dry_run_refuses_an_uncleared_source(tmp_path: Path) -> None:
    path = _parcels(tmp_path, "unknown")
    with pytest.raises(arcgis.NotPublishableError):
        arcgis.plan(path, "x")
    assert arcgis.main(["--input", str(path), "--item-title", "x", "--dry-run"]) == 1


def test_without_dry_run_nothing_is_uploaded(tmp_path: Path) -> None:
    path = _parcels(tmp_path, "yes")
    assert arcgis.main(["--input", str(path), "--item-title", "x"]) == 2


def test_dry_run_cli_writes_the_public_copy(tmp_path: Path) -> None:
    path = _parcels(tmp_path, "yes")
    out = tmp_path / "out" / "public.geojson"
    assert arcgis.main(["--input", str(path), "--item-title", "x", "--dry-run", "--output", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert set(data["features"][0]["properties"]) == {"parcel_id", "situs_address", "acreage", "source", "fetched_at"}
