"""Parser tests for the CivicPatch Civic-Data loader (#2480). No database."""
from __future__ import annotations

import json
from pathlib import Path

from ingestion.civicpatch import civic_data as cd

ROOT = Path(__file__).parent / "fixtures" / "civicpatch"


def test_jurisdiction_and_org_join():
    orgs = cd.parse_organizations(ROOT, cd.parse_jurisdictions(ROOT))
    by_id = {o["organization_id"]: o for o in orgs}
    o = by_id["ocd-organization/f04989eb-24f5-57f7-b20c-ef8c74c9ccf1"]
    assert o["jurisdiction_name"] == "County of Anderson"
    assert o["division_id"] == "ocd-division/country:us/state:tx/county:anderson"
    assert (o["tier"], o["state_code"]) == ("county", "TX")
    assert o["jurisdiction_website"] == "http://www.co.anderson.tx.us/"


def test_membership_keeps_text_dates_and_sources():
    ms = {m["membership_id"]: m for m in cd.parse_memberships(ROOT)}
    tx = ms["anderson-tx-county-commissioner-chapin"]
    assert tx["end_date"] == "2029" and tx["seat"] == "Precinct 1" and tx["how_seated"] == "elected"
    assert json.loads(tx["sources"])[0]["retrieved"] == "2026-09-01"
    ma = ms["abington-ma-assessor-sam-lee"]
    assert ma["start_date"] == "2023-05-01"  # unquoted YAML date kept as text
    assert ma["end_date"] == "2026"  # unquoted YAML int kept as text
    assert ma["tier"] == "municipal"


def test_people_keep_verification_and_drop_candidacies_and_bad_files():
    people = {p["person_id"]: p for p in cd.parse_people(ROOT)}
    assert len(people) == 2  # broken.yaml skipped
    p = people["ocd-person/3485680c-8c5a-53fd-9269-e432748867f4"]
    assert json.loads(p["verification"])["status"] == "machine-extracted"
    assert json.loads(p["contact"])["phone"] == "903-555-0100"
    assert "candidacies" not in json.loads(p["raw"])


def test_dry_run_counts_and_no_db(monkeypatch):
    monkeypatch.delenv("OPEN_NAVIGATOR_DATABASE_URL", raising=False)
    counts = cd.run(ROOT, dry_run=True)
    assert counts == {"jurisdictions": 2, "organizations": 2, "memberships": 2, "people": 2}


def test_dedupe_last_wins():
    assert cd._dedupe([{"k": 1, "v": "a"}, {"k": 1, "v": "b"}], "k") == [{"k": 1, "v": "b"}]
