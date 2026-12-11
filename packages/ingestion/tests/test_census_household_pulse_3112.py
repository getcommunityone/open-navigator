"""Household Pulse state-table parser (#3112): small inline grids, no network."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from ingestion.census import household_pulse as hp

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)


def _grid(total):
    return [
        ["Housing Table 1b. Last Month's Payment Status for Renter-Occupied Housing Units, by Select Characteristics: Alabama"],
        ["Source: U.S. Census Bureau Household Pulse Survey, Cycle 09."],
        ["Note: experimental"],
        ["Total Population 18 Years and Older in Renter-Occupied Housing Units"],
        ["Select characteristics", "Total", "Caught up", "Caught up", "Caught up"],
        [None, None, "Yes", "No", "Did not report"],
        ["Total", *total],
        ["Age "],
        ["    18 - 24", "5", "5", "-", "-"],
    ]


def test_to_number():
    assert hp.to_number("1,234.5") == 1234.5
    assert hp.to_number("-") is None and hp.to_number(None) is None and hp.to_number("") is None


def test_parse_table_reads_total_row():
    t = hp.parse_table(_grid(["100", "60", "30", "-"]), hp.TABLES["housing1b"]["columns"])
    assert t["universe"].startswith("Total Population 18 Years")
    assert t["cells"]["yes"]["value"] == "60" and t["cells"]["no"]["value"] == "30"
    assert t["cells"]["did_not_report"]["value"] == "-"


def test_parse_table_rejects_shifted_columns():
    grid = _grid(["100", "60", "30", "-"])
    grid[5] = [None, None, "No", "Yes", "Did not report"]
    with pytest.raises(ValueError):
        hp.parse_table(grid, hp.TABLES["housing1b"]["columns"])


def test_table_records_skip_us_and_pair_se():
    est = {"US": _grid(["1", "1", "0", "0"]), "AL": _grid(["100", "60", "30", "-"])}
    se = {"US": _grid(["1", "1", "0", "0"]), "AL": _grid(["8", "7", "5", "-"])}
    recs = hp.table_records("housing1b", est, se, "u", "u_se", NOW)
    assert {r["area_label"] for r in recs} == {"AL"} and len(recs) == 4
    no = next(r for r in recs if r["column_key"] == "no")
    assert (no["estimate"], no["se"], no["cycle"]) == (30.0, 5.0, "hps-4.2-cycle-09")
    dnr = next(r for r in recs if r["column_key"] == "did_not_report")
    assert dnr["estimate"] is None and dnr["estimate_raw"] == "-"


def test_quality_records_take_cycle_9_column():
    grids = {"Appendix A1": [
        [None, "Table A1."], [None, "STATE", "MEASURE", "CYCLE 8", "CYCLE 9"], [None, "Alabama"],
        [None, "Alabama", "Sample Size", "18,519", "18,519"],
        [None, "Alabama", "Number of Respondents", "903", "791"],
        [None, "Alabama", "Weighted Response Rate", "5.1%", "4.2%"],
    ]}
    recs = hp.quality_records(grids, "u", NOW)
    assert {(r["column_key"], r["estimate"]) for r in recs} == {("sample_size", 18519.0), ("number_of_respondents", 791.0)}
