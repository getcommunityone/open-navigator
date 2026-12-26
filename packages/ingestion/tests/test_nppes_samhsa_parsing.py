"""Fixture tests for the NPPES dentist and SAMHSA treatment facility parsers (no network)."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime

import pytest
from ingestion.nppes import dentists as nppes
from ingestion.samhsa import treatment_facilities as samhsa


def _row(**kw):
    base = {c: "" for c in nppes.REQUIRED}
    base.update(
        {
            "NPI": "1234567890",
            "Entity Type Code": "2",
            "Provider Organization Name (Legal Business Name)": "SMILE DENTAL LLC",
            nppes.PRACTICE_COLS["street"]: "1 MAIN ST",
            nppes.PRACTICE_COLS["city"]: "TUSCALOOSA",
            nppes.PRACTICE_COLS["state_code"]: "al",
            nppes.PRACTICE_COLS["zip"]: "354011234",
            nppes.TAXONOMY_COLS[0]: "122300000X",
        }
    )
    base.update(kw)
    return base


def test_dental_org_kept_practice_only():
    rec = nppes.to_bronze(_row())
    assert rec["npi"] == "1234567890"
    assert rec["practice_zip"] == "35401" and rec["practice_state_code"] == "AL"
    assert rec["organization_name"] == "SMILE DENTAL LLC"
    assert rec["practice_city"] == "Tuscaloosa"
    assert not any("mail" in k for k in rec)


def test_individual_name_not_kept():
    rec = nppes.to_bronze(
        _row(**{"Entity Type Code": "1", "Provider Last Name (Legal Name)": "DOE"})
    )
    assert rec["organization_name"] is None
    assert "DOE" not in json.dumps(rec)


def test_non_dental_deactivated_and_foreign_dropped():
    assert nppes.to_bronze(_row(**{nppes.TAXONOMY_COLS[0]: "207Q00000X"})) is None
    assert nppes.to_bronze(_row(**{"NPI Deactivation Date": "01/01/2020"})) is None
    assert (
        nppes.to_bronze(
            _row(
                **{
                    "NPI Deactivation Date": "01/01/2020",
                    "NPI Reactivation Date": "02/02/2021",
                }
            )
        )
        is not None
    )
    assert nppes.to_bronze(_row(**{nppes.PRACTICE_COLS["country"]: "CA"})) is None


def test_any_taxonomy_slot_counts():
    rec = nppes.to_bronze(
        _row(
            **{
                nppes.TAXONOMY_COLS[0]: "207Q00000X",
                nppes.TAXONOMY_COLS[1]: "1223G0001X",
            }
        )
    )
    assert rec["taxonomy_codes"] == ["1223G0001X"]


def test_iter_dentists_streams_zip(tmp_path):
    header = [*nppes.REQUIRED, "Provider Organization Name (Legal Business Name)"]
    import csv

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=header)
    w.writeheader()
    w.writerow(_row())
    w.writerow(_row(NPI="1111111111", **{nppes.TAXONOMY_COLS[0]: "207Q00000X"}))
    z = tmp_path / "n.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("npidata_pfile_20050523-20261102.csv", buf.getvalue())
    out = list(nppes.iter_dentists(z))
    assert [r["npi"] for r, _ in out] == ["1234567890"] and out[0][1] == 1


def test_samhsa_key_distinguishes_listing_type():
    r = {
        "name1": "A",
        "street1": "1 X",
        "city": "C",
        "state": "AL",
        "zip": "35401",
        "phone": "1",
        "typeFacility": "MH",
    }
    assert samhsa.facility_key(r) != samhsa.facility_key({**r, "typeFacility": "SA"})
    assert samhsa.facility_key(r) == samhsa.facility_key({**r})


def test_samhsa_bronze_rows_drop_irow_and_dedupe():
    r = {
        "_irow": 1,
        "name1": "A",
        "city": "C",
        "state": "AL",
        "zip": "35401",
        "services": [],
        "typeFacility": "SA",
    }
    rows = samhsa.bronze_rows(
        [r, {**r, "_irow": 2}], file_sha256="x", seen_at=datetime.now(UTC)
    )
    assert len(rows) == 1 and "_irow" not in json.loads(rows[0][3])


def test_samhsa_validate_rejects_changed_shape():
    with pytest.raises(samhsa.FeedError):
        samhsa.validate_rows([{"foo": 1}])
    with pytest.raises(samhsa.FeedError):
        samhsa.validate_rows([])
