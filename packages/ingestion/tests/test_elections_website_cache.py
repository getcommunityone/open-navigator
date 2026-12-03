"""#1635: offline tests for replaying cached website-election scrapes."""
from __future__ import annotations

import json
from pathlib import Path

from ingestion.elections.website_cache import (
    WEBSITE_SOURCE_NAME,
    ReplayCounts,
    iter_rows,
    newest_file_per_jurisdiction,
    rows_from_payload,
)
from ingestion.openstates.sync_elections_to_c1 import make_ocd_id

_PAYLOAD = {
    "jurisdiction_id": "navajo_04017",
    "state_code": "AZ",
    "jurisdiction_name": "Navajo County",
    "scraped_at": "2026-05-27T22:45:08+00:00",
    "elections": [
        {"name": "General Election", "election_date": "2026-11-03", "source_url": "https://x.gov/e"}
    ],
    "candidacies": [{"office": "Sheriff", "person_name": "Jane Doe", "source_url": "https://x.gov/c"}],
    "ballot_measures": [{"title": "Prop 1", "summary": "Roads", "source_url": "https://x.gov/m"}],
}


def test_rows_mirror_legacy_shaping_and_keys():
    rows = rows_from_payload(_PAYLOAD, batch_id="b", fallback_jid="ignored")
    kinds = [r["record_type"] for r in rows]
    assert kinds == ["election", "candidacy", "ballot_measure"]

    election = rows[0]
    expected_eid = make_ocd_id("election", "general election|2026-11-03|navajo_04017")
    assert election["ocd_id"] == expected_eid
    assert election["election_date"] == "2026-11-03"
    assert election["election_status"] == "scraped"
    assert election["source_name"] == WEBSITE_SOURCE_NAME
    assert election["ocd_jurisdiction_id"] == "navajo_04017"

    candidacy = rows[1]
    assert candidacy["ocd_id"] == make_ocd_id(
        "candidacy", f"{expected_eid}|sheriff|jane doe|https://x.gov/c".lower()
    )
    assert candidacy["raw_row"]["election_id"] == expected_eid
    assert candidacy["candidate_status"] == "candidate"

    measure = rows[2]
    assert measure["ocd_id"] == make_ocd_id("ballotmeasure", f"{expected_eid}|prop 1")


def test_placeholder_election_when_only_candidacies():
    payload = {**_PAYLOAD, "elections": [], "ballot_measures": []}
    rows = rows_from_payload(payload, batch_id="b", fallback_jid="x")
    assert [r["record_type"] for r in rows] == ["election", "candidacy"]
    assert rows[0]["raw_row"] == {"placeholder": True, "jurisdiction_id": "navajo_04017"}
    assert rows[0]["ocd_id"] == make_ocd_id("election", "navajo_04017|website_election_placeholder")


def test_unparseable_election_date_is_dropped_not_invented():
    payload = {**_PAYLOAD, "elections": [{"name": "Primary", "election_date": "next spring"}]}
    rows = rows_from_payload(payload, batch_id="b", fallback_jid="x")
    assert rows[0]["election_date"] is None


def test_newest_file_per_jurisdiction(tmp_path: Path):
    names = [
        "navajo_04017_elections_website_20260527T224507Z.json",
        "navajo_04017_elections_website_20260527T224508Z.json",
        "mohave_04015_elections_website_20260101T000000Z.json",
    ]
    paths = [tmp_path / n for n in names]
    picked = newest_file_per_jurisdiction(paths)
    assert [c.jurisdiction_id for c in picked] == ["mohave_04015", "navajo_04017"]
    assert picked[1].timestamp == "20260527T224508Z"


def test_iter_rows_reads_cache_tree_and_filters_states(tmp_path: Path):
    d = tmp_path / "AZ" / "county" / "navajo_04017" / "_downloads" / "website_elections"
    d.mkdir(parents=True)
    (d / "navajo_04017_elections_website_20260527T224508Z.json").write_text(json.dumps(_PAYLOAD))
    counts = ReplayCounts()
    rows = list(iter_rows(tmp_path, {"AZ"}, "b", counts))
    assert counts.files == 1 and len(rows) == 3
    assert counts.by_type == {"election": 1, "candidacy": 1, "ballot_measure": 1}
    assert list(iter_rows(tmp_path, {"GA"}, "b", ReplayCounts())) == []
