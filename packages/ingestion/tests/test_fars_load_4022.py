"""FARS crash loader (#4022): reads only the crash-level file, refuses a file it doesn't recognise."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime

import pytest
from ingestion.fars import load as fars

HEADER = "STATE,STATENAME,ST_CASE,PEDS,COUNTY,CITYNAME,YEAR,MONTH,TWAY_ID,LATITUDE,LONGITUD,FATALS"
ROW = "13,Georgia,130001,1,63,FOREST PARK,2024,3,SR-85,33.6,-84.4,1"


def _zip(
    csv_text: str, name: str = "FARS2024NationalCSV/accident.csv", **extra
) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(name, csv_text)
        for n, body in extra.items():
            z.writestr(f"FARS2024NationalCSV/{n}.csv", body)
    return buf.getvalue()


def test_years():
    assert fars.parse_years("2020-2022") == [2020, 2021, 2022]
    assert fars.parse_years("2024, 2021") == [2021, 2024]
    for bad in ("24", "2024-2020", "1960", ""):
        with pytest.raises(ValueError):
            fars.parse_years(bad)


def test_reads_only_the_crash_file(monkeypatch):
    opened: list[str] = []
    real = zipfile.ZipFile.read

    def spy(self, name, *a, **k):
        opened.append(name)
        return real(self, name, *a, **k)

    monkeypatch.setattr(zipfile.ZipFile, "read", spy)
    data = _zip(f"{HEADER}\n{ROW}\n", person="AGE,SEX\n9,1\n")
    rows = fars.read_accidents(data, 2024)
    assert [r["ST_CASE"] for r in rows] == ["130001"]
    assert opened == ["FARS2024NationalCSV/accident.csv"]


def test_byte_order_mark_and_upper_case_name():
    data = _zip(f"﻿{HEADER}\n{ROW}\n", name="ACCIDENT.CSV")
    assert fars.read_accidents(data, 2024)[0]["STATE"] == "13"


@pytest.mark.parametrize(
    ("body", "why"),
    [
        ("STATE,ST_CASE\n13,1\n", "columns missing"),
        (f"{HEADER}\n", "no crash rows"),
        (f"{HEADER}\n{ROW.replace('2024', '2023')}\n", "other years"),
        (f"{HEADER}\n{ROW}\n{ROW}\n", "one number per crash"),
    ],
)
def test_refuses_an_unexpected_file(body, why):
    with pytest.raises(fars.FeedError, match=why):
        fars.read_accidents(_zip(body), 2024)


def test_refuses_what_is_not_a_zip():
    with pytest.raises(fars.FeedError, match="not a zip"):
        fars.read_accidents(b"<html>", 2024)


def test_bronze_row_keeps_the_source_row_and_its_link():
    rows = fars.read_accidents(_zip(f"{HEADER}\n{ROW}\n"), 2024)
    now = datetime(2026, 12, 16, tzinfo=UTC)
    (row,) = fars.bronze_rows(rows, year=2024, file_sha256="abc", seen_at=now)
    assert row[:2] == (2024, 130001)
    assert row[2].endswith("/FARS/2024/National/FARS2024NationalCSV.zip")
    assert json.loads(row[4])["TWAY_ID"] == "SR-85"
    assert row[5] is now and row[6] is now


class _Conn:
    """A connection that is also its own cursor, with ``listed`` rows in the last load."""

    def __init__(self, listed):
        self.listed = listed

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def cursor(self):
        return self

    def execute(self, sql, params=None):
        pass

    def fetchone(self):
        return (self.listed,)


def test_a_file_cut_short_is_not_loaded(monkeypatch):
    import psycopg2.extras

    sent: list[int] = []
    monkeypatch.setattr(
        psycopg2.extras,
        "execute_values",
        lambda cur, sql, rows, page_size: sent.append(len(rows)),
    )
    assert fars.load_year(_Conn(1000), 2024, [()] * 500, 0.9) is False
    assert sent == []
    assert fars.load_year(_Conn(1000), 2024, [()] * 950, 0.9) is True
    assert fars.load_year(_Conn(0), 2024, [()] * 5, 0.9) is True
    assert sent == [950, 5]
