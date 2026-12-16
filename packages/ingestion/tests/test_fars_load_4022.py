"""ingestion.fars.load (#4022): the FARS crash file into bronze. No network, no database: zips built in memory.

Rows are test-only stand-ins in a made-up state, not real crashes.
"""

from __future__ import annotations

import io
import json
import zipfile
from datetime import UTC, datetime

import pytest
from ingestion.fars import load

HEADER = "STATE,STATENAME,ST_CASE,COUNTY,COUNTYNAME,CITY,CITYNAME,MONTH,DAY,HOUR,FATALS,PEDS,LATITUDE,LONGITUD,TWAY_ID\n"
ROWS = (
    "99,Testland,990001,1,Test County (1),10,Testville,3,14,17,1,0,33.5000000,-86.8000000,US-1\n"
    "99,Testland,990002,1,Test County (1),0,NOT APPLICABLE,7,2,23,2,1,77.7777000,777.7777000,CR-5\n"
)


def _zip(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return buf.getvalue()


def test_source_url_is_nhtsa_national_csv() -> None:
    assert load.source_url(2024) == (
        "https://static.nhtsa.gov/nhtsa/downloads/FARS/2024/National/FARS2024NationalCSV.zip"
    )


@pytest.mark.parametrize(
    ("text", "years"),
    [("2024", [2024]), ("2020-2024", [2020, 2021, 2022, 2023, 2024]), ("2022, 2020", [2020, 2022])],
)
def test_parse_years(text: str, years: list[int]) -> None:
    assert load.parse_years(text) == years


@pytest.mark.parametrize("text", ["", "1970", "2024-2020", "3000", "abc"])
def test_parse_years_refuses_bad_input(text: str) -> None:
    with pytest.raises(ValueError):
        load.parse_years(text)


def test_reads_only_the_crash_file_wherever_it_sits() -> None:
    data = _zip(
        {
            "FARS2024NationalCSV/ACCIDENT.CSV": (HEADER + ROWS).encode(),
            "FARS2024NationalCSV/person.csv": b"ST_CASE,AGE,SEX\n990001,40,1\n",
        }
    )
    assert load.crash_csv_bytes(data).startswith(b"STATE,")


@pytest.mark.parametrize(
    "members",
    [{"person.csv": b"x"}, {"a/accident.csv": b"x", "b/accident.csv": b"y"}],
)
def test_zip_without_exactly_one_crash_file_is_refused(members: dict[str, bytes]) -> None:
    with pytest.raises(load.FeedError):
        load.crash_csv_bytes(_zip(members))


def test_not_a_zip_is_refused() -> None:
    with pytest.raises(load.FeedError):
        load.crash_csv_bytes(b"<html>not found</html>")


def test_parse_rows_keeps_every_crash_and_trims() -> None:
    rows = load.parse_rows((HEADER + ROWS).encode())
    assert [r["ST_CASE"] for r in rows] == ["990001", "990002"]
    assert rows[0]["CITYNAME"] == "Testville"
    # The sentinels stay as the source gave them; staging turns 77.7777 and the like into null.
    assert rows[1]["LATITUDE"] == "77.7777000"


def test_parse_rows_reads_windows_1252_and_lowercase_headers() -> None:
    data = (HEADER.lower() + "99,Testland,990003,1,Test County,5,Cañon,1,1,1,1,0,33.1,-86.1,X\n").encode("cp1252")
    rows = load.parse_rows(data)
    assert rows[0]["CITYNAME"] == "Cañon"


def test_missing_columns_are_refused() -> None:
    with pytest.raises(load.FeedError, match="LATITUDE"):
        load.parse_rows(b"ST_CASE,STATE,COUNTY,MONTH,FATALS,LONGITUD\n1,1,1,1,1,1\n")


def test_no_rows_is_refused() -> None:
    with pytest.raises(load.FeedError):
        load.parse_rows(HEADER.encode())


def test_bronze_rows_key_finality_and_record() -> None:
    at = datetime(2026, 12, 16, tzinfo=UTC)
    rows = load.parse_rows((HEADER + ROWS + ROWS.splitlines()[0] + "\n").encode())
    out = load.bronze_rows(rows, year=2024, file_sha256="abc", loaded_at=at, final_through=2023)
    assert len(out) == 2  # a repeated ST_CASE keeps one row
    year, case, is_final, url, sha, record, loaded_at = out[0]
    assert (year, case, is_final, sha, loaded_at) == (2024, "990001", False, "abc", at)
    assert url == load.source_url(2024)
    assert json.loads(record)["FATALS"] == "1"
    final = load.bronze_rows(rows, year=2023, file_sha256="abc", loaded_at=at, final_through=2023)
    assert final[0][2] is True


def test_dry_run_reads_cached_zip_and_writes_nothing(tmp_path, monkeypatch) -> None:
    load.cache_path(tmp_path, 2023).write_bytes(_zip({"accident.csv": (HEADER + ROWS).encode()}))

    def no_network(*_a, **_k):
        raise AssertionError("no download in this test")

    monkeypatch.setattr(load, "download", no_network)
    assert load.main(["--years", "2023", "--no-download", "--dry-run", "--cache-dir", str(tmp_path)]) == 0


def test_missing_cache_is_an_error(tmp_path) -> None:
    assert load.main(["--years", "2023", "--no-download", "--dry-run", "--cache-dir", str(tmp_path)]) == 2


def test_create_sql_keys_on_year_and_case() -> None:
    assert "PRIMARY KEY (crash_year, st_case)" in load.CREATE_SQL
    assert "ON CONFLICT (crash_year, st_case)" in load.UPSERT_SQL


def test_a_blocked_download_exits_cleanly(tmp_path, monkeypatch) -> None:
    def blocked(_cache_dir, year):
        raise load.FeedError(f"{load.source_url(year)} answered 403; stopping")

    monkeypatch.setattr(load, "download", blocked)
    assert load.main(["--years", "2023", "--dry-run", "--cache-dir", str(tmp_path)]) == 5


def test_download_writes_through_a_part_file(tmp_path, monkeypatch) -> None:
    import httpx

    data = _zip({"accident.csv": (HEADER + ROWS).encode()})
    real_client = httpx.Client

    def client(**kw):
        kw.pop("headers", None)
        return real_client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=data)), **kw)

    monkeypatch.setattr(httpx, "Client", client)
    path = load.download(tmp_path, 2023)
    assert path.read_bytes() == data
    assert not list(tmp_path.glob("*.part"))
