"""#2110: the known-answer harness, offline with a fake fetcher and temp dirs."""

from __future__ import annotations

import json
from pathlib import Path

from ingestion.ballot_locations.find import Page
from ingestion.ballot_locations.matching import MeasureCase
from ingestion.ballot_locations.validate import (
    load_candidates,
    main,
    row_to_case,
    validate_scope,
    write_validation,
)

GOOD = "https://sos.example.gov/2024-measures"
BAD = "https://sos.example.gov/about"
HTML = {
    GOOD: "<html><body><h1>2024 Ballot Measures</h1><p>Amendment 1: agricultural land tax. Question 2 "
    "on judges.</p></body></html>",
    BAD: "<html><body>About our office, 2024.</body></html>",
}
CANDS = [{"url": BAD, "rank": 1}, {"url": GOOD, "rank": 2}]
HIT = {
    "key": "a1",
    "title": "Agricultural land tax",
    "year": 2024,
    "label": "Amendment 1",
}
HIT2 = {"key": "q2", "title": "Judges", "year": 2024, "label": "Question 2"}
MISS = {
    "key": "p9",
    "title": "Marijuana legalization",
    "year": 2024,
    "label": "Proposition 9",
}


def fake(url: str) -> Page:
    return Page(url, 200, HTML[url]) if url in HTML else Page(url, 404, "")


def _cases(*ds: dict) -> list[MeasureCase]:
    return [MeasureCase(d["key"], d["title"], d["year"], d.get("label")) for d in ds]


def test_pass_case_chooses_best_page() -> None:
    r = validate_scope("state:AL", _cases(HIT, HIT2), CANDS, fake)
    assert r["passes_bar"] and r["status"] == "found" and r["location"] == GOOD
    assert r["recall"] == 1.0 and r["results"][0]["matched"]
    assert (
        "Amendment 1" in r["results"][0]["passage"] and r["results"][0]["url"] == GOOD
    )


def test_miss_case_recorded() -> None:
    r = validate_scope("state:AL", _cases(HIT, MISS), CANDS, fake)
    miss = next(x for x in r["results"] if x["key"] == "p9")
    assert not miss["matched"] and miss["url"] is None and miss["passage"] is None


def test_below_bar_is_not_found() -> None:
    r = validate_scope("state:AL", _cases(HIT, MISS), CANDS, fake)
    assert r["recall"] == 0.5 and not r["passes_bar"]
    assert r["status"] == "not found" and r["location"] is None


def test_unfetchable_pages_and_no_cases() -> None:
    r = validate_scope("state:AL", [], CANDS, fake)
    assert not r["passes_bar"] and r["cases"] == 0
    r = validate_scope(
        "state:AL", _cases(HIT), [{"url": "https://x.gov/none", "rank": 1}], fake
    )
    assert not r["passes_bar"] and r["pages_checked"][0]["fetched"] is False


def test_output_file_shape(tmp_path: Path) -> None:
    r = validate_scope("state:AL", _cases(HIT), CANDS, fake)
    p = write_validation(r, tmp_path)
    assert p.name == "state_AL.json"
    d = json.loads(p.read_text())
    for k in (
        "scope",
        "validated_at",
        "bar",
        "passes_bar",
        "cases",
        "recall",
        "precision",
        "results",
        "location",
    ):
        assert k in d
    assert set(d["results"][0]) >= {"key", "matched", "url", "passage"}


def test_row_to_case_mapping() -> None:
    c = row_to_case(
        {
            "bronze_id": 7,
            "state_code": "AL",
            "election_year": "2024",
            "measure_title": " Tax ",
            "ballot_label": "Amendment 1",
        }
    )
    assert c == MeasureCase("AL-2024-7", "Tax", 2024, "Amendment 1")
    assert row_to_case({"election_year": None, "measure_title": "x"}) is None
    assert row_to_case({"election_year": "2024"}) is None


def test_main_dry_run_and_full_run(tmp_path: Path) -> None:
    cdir, odir = tmp_path / "c", tmp_path / "o"
    cdir.mkdir()
    (cdir / "state_AL.json").write_text(json.dumps(CANDS))
    cf = tmp_path / "cases.json"
    cf.write_text(json.dumps([HIT, HIT2]))
    args = [
        "--scope",
        "state:AL",
        "--cases-file",
        str(cf),
        "--candidates-dir",
        str(cdir),
        "--out-dir",
        str(odir),
    ]

    def boom(_urls):
        raise AssertionError("dry run must not fetch")

    assert main([*args, "--dry-run"], fetcher_factory=boom) == 0
    assert not odir.exists()
    assert main(args, fetcher_factory=lambda _u: fake) == 0
    assert json.loads((odir / "state_AL.json").read_text())["passes_bar"]
    assert load_candidates("state:AL", cdir)[0]["rank"] == 1
