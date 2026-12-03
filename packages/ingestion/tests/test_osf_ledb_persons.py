"""#1655: offline tests for the OSF LEDB persons loader."""
from __future__ import annotations

import math
import re
from pathlib import Path

from ingestion.osf import ledb_persons as lp

_SOURCE = {
    "ledb_candid": 12345.0,
    "full_name": "Jane Q Doe",
    "firstname": "Jane",
    "lastname": "Doe",
    "fips": "0107000",
    "geo_name": "Birmingham",
    "state_abb": "AL",
    "office_consolidated": "City Council",
    "year": 2019.0,
    "month": 8.0,
    "district": "3",
    "contest": "Council District 3",
    "votes": 1234.0,
    "vote_share": 0.51,
    "n_winners": 1.0,
    "winner": "win",
    "incumbent": float("nan"),
    "ballotpedia_url": "https://ballotpedia.org/Jane_Doe",
    "prob_black": 0.7,
    "race_est": "black",
    "prob_female": 0.9,
    "gender_est": "F",
    "prob_democrat": 0.8,
    "pid_est": "D",
    "contributor.cfscore": -1.2,
    "bonica.cid": "cand123",
}


def test_sensitive_columns_are_never_kept():
    row = lp.shape_row(_SOURCE)
    assert set(row) == set(lp.KEPT_COLUMNS) | {"row_key"}
    assert not (lp.EXCLUDED_SENSITIVE & set(row))
    assert not (lp.EXCLUDED_SENSITIVE & set(lp.KEPT_COLUMNS))


def test_ddl_has_no_sensitive_column():
    ddl = lp._DDL.lower()
    for col in lp.EXCLUDED_SENSITIVE:
        assert re.search(rf"^\s*{re.escape(col.lower())}\s", ddl, re.MULTILINE) is None


def test_types_and_nan_handling():
    row = lp.shape_row(_SOURCE)
    assert row["year"] == 2019 and row["month"] == 8
    assert row["votes"] == 1234.0 and row["incumbent"] is None
    assert row["state_abb"] == "AL"
    assert not any(isinstance(v, float) and math.isnan(v) for v in row.values())


def test_row_key_is_stable_and_value_sensitive():
    a = lp.shape_row(_SOURCE)["row_key"]
    assert a == lp.shape_row(dict(_SOURCE))["row_key"]
    assert a != lp.shape_row({**_SOURCE, "votes": 1235.0})["row_key"]
    # sensitive columns don't influence the key (they're not stored)
    assert a == lp.shape_row({**_SOURCE, "race_est": "white"})["row_key"]


def test_staging_reads_only_kept_columns():
    stg = Path(__file__).resolve().parents[3] / "dbt_project/models/staging/stg_osf_ledb__person.sql"
    if not stg.exists():
        return
    text = stg.read_text()
    for col in ("ledb_candid", "full_name", "firstname", "lastname", "geo_name", "state_abb", "year"):
        assert col in text and col in lp.KEPT_COLUMNS
    for col in lp.EXCLUDED_SENSITIVE:
        assert col not in text


def test_read_records_from_csv(tmp_path: Path):
    p = tmp_path / "ledb_candidatelevel.csv"
    p.write_text("ledb_candid,full_name,race_est,year\n1,Ann Lee,asian,2020\n")
    rows = lp.shape_all(lp.read_records(p))
    assert len(rows) == 1 and rows[0]["full_name"] == "Ann Lee" and "race_est" not in rows[0]
