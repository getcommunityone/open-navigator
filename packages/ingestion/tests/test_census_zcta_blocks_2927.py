"""Census 2020 block loader (#2927): file parsing only, no network or DB."""

from __future__ import annotations

import io
import zipfile

from ingestion.census import zcta_blocks as zb


def _baf_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("BlockAssign_ST01_AL_INCPLACE_CDP.txt",
                   "﻿BLOCKID|PLACEFP\n010010201001000|77256\n010010201001001|\n")
        z.writestr("BlockAssign_ST01_AL_SDUNI.txt", "BLOCKID|DISTRICT\n010010201001000|03390\n010010201001001|03390\n")
        z.writestr("BlockAssign_ST01_AL_MCD.txt", "BLOCKID|COUNTYFP|COUSUBFP\n010010201001000|001|90171\n")
        z.writestr("BlockAssign_ST01_AL_VTD.txt", "BLOCKID|COUNTYFP|DISTRICT\n010010201001000|001|0001\n")
    return buf.getvalue()


def test_parse_baf_reads_place_school_and_county_subdivision_only():
    out = zb.parse_baf(_baf_zip())
    assert out["010010201001000"] == {"place_fips": "77256", "sd_unified": "03390", "cousub_fips": "90171"}
    assert out["010010201001001"] == {"place_fips": None, "sd_unified": "03390"}  # outside any place


def test_parse_pl_builds_block_geoids():
    rows = [["P1_001N", "state", "county", "tract", "block"], ["108", "10", "001", "040100", "1000"]]
    assert zb.parse_pl(rows) == {"100010401001000": 108}


def test_read_state_zcta_keeps_largest_land_part(tmp_path):
    (tmp_path / "state_01.tsv").write_text(
        "010010201001000\t36067\t500\n"
        "010010201001000\t36066\t900\n"  # same block in two ZCTAs: the larger part wins
        "010010201001001\t\t0\n"  # no ZCTA (water or empty land)
    )
    assert zb.read_state_zcta(tmp_path, "01") == {"010010201001000": "36066", "010010201001001": None}
    assert zb.read_state_zcta(tmp_path, "02") == {}


def test_state_rows_join_every_source():
    rows = zb.state_rows(
        "01",
        {"010010201001000": "36066"},
        {"010010201001000": {"place_fips": "77256", "sd_unified": "03390"}},
        {"010010201001000": 42, "010010201001002": 0},
    )
    assert rows[0] == ("010010201001000", "01", "001", "36066", "77256", None, "03390", None, None, 42, 2020)
    assert rows[1][0] == "010010201001002" and rows[1][3] is None and rows[1][9] == 0
    assert len(rows[0]) == len(zb.COLS)


def test_split_rel_by_state_streams_to_state_files(tmp_path):
    rel = tmp_path / "rel.txt"
    rel.write_text(
        "﻿OID_ZCTA5_20|GEOID_ZCTA5_20|GEOID_TABBLOCK_20|AREALAND_PART\n"
        "1|36066|010010201001000|900\n"
        "|||\n"
        "2|19701|100010401001000|10\n"
    )
    out = tmp_path / "split"
    zb.split_rel_by_state(rel, out)
    assert (out / "state_01.tsv").read_text() == "010010201001000\t36066\t900\n"
    assert (out / "state_10.tsv").read_text() == "100010401001000\t19701\t10\n"
    assert (out / "_done").exists()
