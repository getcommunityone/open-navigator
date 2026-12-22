"""CMS Hospital General Information loader (#2623): parsing only, no network or database."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from ingestion.cms.hospitals import LayoutError, parse, read_csv_text, yes_no

SAMPLE = (
    '"Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number",'
    '"Hospital Type","Hospital Ownership","Emergency Services","Meets criteria for birthing friendly designation",'
    '"Hospital overall rating"\n'
    "010001,SOUTHEAST HEALTH MEDICAL CENTER,1108 ROSS CLARK CIRCLE,DOTHAN,AL,36301,HOUSTON,(334) 793-8701,"
    "Acute Care Hospitals,Government - Hospital District or Authority,Yes,Y,4\n"
    "10005,MARSHALL MEDICAL CENTERS,2505 U S HIGHWAY 431 NORTH,BOAZ,al,35957,MARSHALL,(256) 593-8310,"
    "Acute Care Hospitals,Voluntary non-profit - Private,No,,Not Available\n"
    ",NO ID HOSPITAL,1 MAIN ST,NOWHERE,AL,35000,X,,Critical Access Hospitals,,Yes,,\n"
    "45A001,LETTERED CCN,1 A ST,AUSTIN,TX,78701,TRAVIS,,Psychiatric,,,,\n"
)
FETCHED = datetime(2026, 12, 18, tzinfo=UTC)


def _rows():
    recs, names = read_csv_text(SAMPLE)
    return parse(
        recs,
        names,
        dataset_id="xubh-q36u",
        release_date="2026-10-26",
        source_url="https://x",
        fetched_at=FETCHED,
    )


def test_one_row_per_ccn_padded_and_upper_cased():
    rows = _rows()
    assert [r.facility_id for r in rows] == [
        "010001",
        "010005",
        "45A001",
    ]  # the row with no CCN is left out


def test_fields_kept_as_published():
    r = _rows()[0]
    assert r.facility_name == "SOUTHEAST HEALTH MEDICAL CENTER"
    assert (r.city, r.state_code, r.zip_code, r.county_parish) == (
        "DOTHAN",
        "AL",
        "36301",
        "HOUSTON",
    )
    assert r.phone == "(334) 793-8701" and r.hospital_type == "Acute Care Hospitals"
    assert r.emergency_services is True and r.emergency_services_raw == "Yes"
    assert r.overall_rating_raw == "4"


def test_state_upper_cased_and_unknown_flags_stay_unknown():
    rows = _rows()
    assert rows[1].state_code == "AL" and rows[1].emergency_services is False
    assert rows[2].emergency_services is None  # blank: unknown, never guessed


def test_yes_no():
    assert (
        yes_no("Yes") is True
        and yes_no("N") is False
        and yes_no("Not Available") is None
        and yes_no(None) is None
    )


def test_a_file_without_the_key_columns_is_refused():
    recs, names = read_csv_text('"Name","State"\nA,AL\n')
    with pytest.raises(LayoutError):
        parse(recs, names, dataset_id="x", release_date=None, source_url="u")
