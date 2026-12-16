"""Organization extraction modules (#1090): no LLM, no DB."""

from __future__ import annotations

import pytest
from ingestion.organizations import _common as c
from ingestion.organizations import from_ballot_measures as fm
from ingestion.organizations import from_bills as fb

BILL = {
    "bill_uid": "b1",
    "state_code": "AL",
    "title": "An act relating to data centers; Acme Power, Inc. tax abatement",
    "subject": ["Taxation", "Energy"],
    "latest_action_description": "Referred to committee",
}
MEASURE = {
    "measure_id": "m1",
    "state_code": "OH",
    "measure_title": "Issue 5: Lease to Globex Corporation",
    "summary_text": "Authorizes leasing city land to Globex Corporation for a plant.",
}


def fake(text: str) -> list[c.Candidate]:
    out = []
    if "Acme Power, Inc." in text:
        out.append(
            c.Candidate(
                "Acme Power, Inc.", "Acme Power, Inc. tax abatement", "corporation"
            )
        )
    if "Globex" in text:
        out.append(
            c.Candidate(
                "Globex Corporation",
                "leasing city land to Globex Corporation",
                "corporation",
            )
        )
    out.append(
        c.Candidate("Hallucinated LLC", "Hallucinated LLC signed a deal", "corporation")
    )
    return out


@pytest.mark.parametrize(
    "raw,norm",
    [
        ("Acme Power, Inc.", "acme power"),
        ("Foo Co., Inc.", "foo"),
        ("  Globex   Corporation ", "globex"),
        ("Smith & Sons LLC", "smith sons"),
        ("Inc", "inc"),
        ("", ""),
    ],
)
def test_normalize(raw, norm):
    assert c.normalize_org_name(raw) == norm


def test_bill_rows():
    text = fb.build_source_text(BILL)
    assert "Taxation; Energy" in text and "Referred" in text
    rows = fb.extract_rows(BILL, fake, "m")
    assert [
        (r.source_id, r.org_name, r.org_name_normalized, r.span_text) for r in rows
    ] == [("b1", "Acme Power, Inc.", "acme power", "Acme Power, Inc. tax abatement")]
    assert rows[0].state_code == "AL" and rows[0].model_name == "m"


def test_measure_rows():
    rows = fm.extract_rows(MEASURE, fake)
    assert len(rows) == 1 and rows[0].org_name_normalized == "globex"
    assert rows[0].source_id == "m1"


def test_verify_drops_hallucination_and_name_outside_span():
    text = "Acme Corp. gets a grant."
    good = c.Candidate("Acme Corp.", "Acme Corp. gets a grant")
    bad_span = c.Candidate("Acme Corp.", "Acme Corp. gets a loan")
    bad_name = c.Candidate("Beta LLC", "gets a grant")
    assert c.verify_spans(text, [good, bad_span, bad_name]) == [good]


def test_upsert_conflict_keys():
    sql = c.upsert_sql(fb.TABLE, fb.KEY_COL)
    assert "ON CONFLICT (bill_uid, org_name_normalized) DO UPDATE" in sql
    assert "ON CONFLICT (measure_id, org_name_normalized)" in c.upsert_sql(
        fm.TABLE, fm.KEY_COL
    )
    ddl = c.create_table_sql(fm.TABLE, fm.KEY_COL)
    assert "PRIMARY KEY (measure_id, org_name_normalized)" in ddl
    assert "bronze.bronze_organizations_from_ballot_measures" in ddl


def test_paid_gate():
    import argparse

    p = argparse.ArgumentParser()
    c.add_cli_args(p)
    assert c.check_paid_gate(p.parse_args([])) is False
    assert c.check_paid_gate(p.parse_args(["--apply", "--yes-paid"])) is True
    with pytest.raises(SystemExit):
        c.check_paid_gate(p.parse_args(["--apply"]))
    with pytest.raises(NotImplementedError):
        c.default_llm_extractor("x")
