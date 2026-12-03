"""#1653: the postal-codes loader must write to the bronze schema, never public."""
from __future__ import annotations

import re
from pathlib import Path

import ingestion.census.postal_codes as pc


def test_every_sql_statement_names_the_bronze_schema():
    src = Path(pc.__file__).read_text(encoding="utf-8")
    bare = re.findall(r"\b(?:EXISTS|ON|TABLE|INTO)\s+bronze_jurisdictions_postal_codes\b", src)
    assert bare == [], f"unqualified table references: {bare}"
    assert src.count("bronze.bronze_jurisdictions_postal_codes") >= 6


def test_create_statement_targets_bronze():
    assert "bronze.bronze_jurisdictions_postal_codes" in str(pc._CREATE_TABLE_SQL)
