"""NCES EDGE public school geocodes (#4222): the headerless pipe file parses to text records. No network."""

from __future__ import annotations

import zipfile
from datetime import UTC, datetime

from ingestion.nces import school_geocodes as sg

NOW = datetime(2026, 12, 18, tzinfo=UTC)
GOOD = (
    "010000500870|0100005|Albertville Middle School|01|600 E Alabama Ave|Albertville|AL|35950|01|01095|"
    "Marshall County|32|34.260200|-86.206200|10700|Albertville, AL|2|290|Huntsville-Decatur-Albertville, AL-TN|"
    "0104|01026|01009|2024-2025"
)


def test_parse_keeps_text_and_skips_bad_rows():
    short = "123|only|three"
    no_id = "|" + GOOD.split("|", 1)[1]
    recs = sg.parse_txt(f"{GOOD}\n{short}\n{no_id}\n", "u", NOW)
    assert len(recs) == 1
    r = recs[0]
    assert (r["ncessch"], r["lat"], r["lon"], r["cnty"], r["schoolyear"]) == (
        "010000500870",
        "34.260200",
        "-86.206200",
        "01095",
        "2024-2025",
    )
    assert r["source_url"] == "u" and r["fetched_at"] == NOW
    assert set(sg.ALL_COLS) == set(r)


def test_empty_field_is_null():
    parts = GOOD.split("|")
    parts[14] = ""  # CBSA
    r = sg.parse_txt("|".join(parts), "u", NOW)[0]
    assert r["cbsa"] is None


def test_read_zip_strips_bom(tmp_path):
    p = tmp_path / sg.ZIP_NAME
    with zipfile.ZipFile(p, "w") as z:
        z.writestr(sg.TXT_NAME, "\ufeff" + GOOD + "\n")
    assert sg.parse_txt(sg.read_zip(p), "u", NOW)[0]["ncessch"] == "010000500870"


def test_columns_match_the_release():
    assert (
        len(sg.COLUMNS) == 23
        and sg.COLUMNS[0] == "NCESSCH"
        and sg.COLUMNS[-1] == "SCHOOLYEAR"
    )
    assert "PRIMARY KEY (schoolyear, ncessch)" in sg.DDL[1]


def test_quoted_name_with_a_pipe():
    parts = GOOD.split("|")
    parts[2] = '"Impact | Salish Sea Elementary"'
    r = sg.parse_txt("|".join(parts), "u", NOW)[0]
    assert r["name"] == "Impact | Salish Sea Elementary" and r["lat"] == "34.260200"
