"""#3136: the CMS Timely and Effective Care parser. The CSV is written for the test (not real hospitals)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from ingestion.cms import timely_care
from ingestion.cms.timely_care import (
    UPSERT,
    LayoutError,
    parse,
    parse_date,
    parse_int,
    read_csv_text,
    summarize,
)

CSV = (
    "﻿Facility ID,Facility Name,Address,City/Town,State,ZIP Code,County/Parish,Telephone Number,Condition,"
    "Measure ID,Measure Name,Score,Sample,Footnote,Start Date,End Date\n"
    "010001,TEST GENERAL HOSPITAL,1 TEST ST,TESTVILLE,AL,36301,TEST,(555) 555-0100,Emergency Department,"
    "OP_18b,Average time patients spent in the ED before leaving,158,1200,,04/01/2024,03/31/2025\n"
    "010001,TEST GENERAL HOSPITAL,1 TEST ST,TESTVILLE,AL,36301,TEST,(555) 555-0100,Emergency Department,"
    "OP_18c,Average time psychiatric patients spent in the ED,245,80,,04/01/2024,03/31/2025\n"
    "10002,TEST COUNTY HOSPITAL,2 TEST AVE,TESTTOWN,al,36302,TEST,(555) 555-0101,Emergency Department,"
    "OP_18b,Average time patients spent in the ED before leaving,Not Available,Not Available,5,04/01/2024,03/31/2025\n"
    "010001,TEST GENERAL HOSPITAL,1 TEST ST,TESTVILLE,AL,36301,TEST,(555) 555-0100,Sepsis Care,"
    "SEP_1,Sepsis care,60,100,,04/01/2024,03/31/2025\n"
    ",NO ID,,,,,,,Emergency Department,OP_18b,x,100,10,,04/01/2024,03/31/2025\n"
)
FETCHED = datetime(2026, 12, 16, tzinfo=UTC)


def _parse(text: str = CSV):
    records, fields = read_csv_text(text)
    return parse(
        records,
        fields,
        dataset_id="test-id",
        release_date="2026-10-29",
        source_url="https://data.cms.gov/provider-data/dataset/test-id",
        fetched_at=FETCHED,
    )


def test_keeps_only_er_time_rows_typed() -> None:
    rows = _parse()
    by = {(r.facility_id, r.measure_id): r for r in rows}
    assert set(by) == {("010001", "OP_18b"), ("010001", "OP_18c"), ("010002", "OP_18b")}
    r = by[("010001", "OP_18b")]
    assert r.minutes == 158 and r.sample == 1200 and r.state_code == "AL"
    assert (r.start_date, r.end_date) == (date(2024, 4, 1), date(2025, 3, 31))
    assert (
        r.dataset_id == "test-id"
        and r.release_date == "2026-10-29"
        and r.fetched_at == FETCHED
    )


def test_a_missing_figure_is_null_never_zero() -> None:
    r = next(r for r in _parse() if r.facility_id == "010002")
    assert r.minutes is None and r.score_raw == "Not Available" and r.footnote == "5"
    assert r.state_code == "AL"  # upper-cased


def test_summary() -> None:
    assert summarize(_parse()) == {
        "rows": 3,
        "hospitals": 2,
        "with_minutes": 2,
        "op_18b": 2,
    }


def test_api_snake_case_headers_work() -> None:
    records = [
        {
            "facility_id": "010001",
            "measure_id": "OP_18b",
            "score": "140",
            "start_date": "2024-04-01",
            "end_date": "2025-03-31T00:00:00",
            "state": "AL",
        }
    ]
    (row,) = parse(
        records,
        records[0].keys(),
        dataset_id="x",
        release_date=None,
        source_url="u",
        fetched_at=FETCHED,
    )
    assert row.minutes == 140 and row.end_date == date(2025, 3, 31)


def test_missing_score_column_stops() -> None:
    with pytest.raises(LayoutError, match="score_raw"):
        parse(
            [],
            ["Facility ID", "Measure ID", "End Date"],
            dataset_id="x",
            release_date=None,
            source_url="u",
        )


@pytest.mark.parametrize(
    ("raw", "n"),
    [
        ("158", 158),
        ("1,200", 1200),
        ("12.0", 12),
        ("Not Available", None),
        ("", None),
        ("12-15", None),
    ],
)
def test_parse_int(raw: str, n: int | None) -> None:
    assert parse_int(raw) == n


def test_parse_date() -> None:
    assert parse_date("03/31/2025") == date(2025, 3, 31)
    assert parse_date("2025-03-31") == date(2025, 3, 31)
    assert parse_date("Not Available") is None


def test_upsert_key() -> None:
    assert "ON CONFLICT (facility_id, measure_id, end_date)" in UPSERT


def test_dry_run_from_a_file_writes_nothing(tmp_path: Path, monkeypatch) -> None:
    p = tmp_path / "timely.csv"
    p.write_text(CSV, encoding="utf-8")

    def boom(*a, **k):  # pragma: no cover - must not be called
        raise AssertionError("dry run must not write")

    monkeypatch.setattr(timely_care, "write", boom)
    monkeypatch.setattr(timely_care, "download", boom)
    assert timely_care.main(["--file", str(p), "--dry-run"]) == 0
    assert timely_care.main(["--file", str(tmp_path / "missing.csv"), "--dry-run"]) == 2
