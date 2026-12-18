"""#2110: rechecking passing locations for upcoming measures, offline with a fake fetcher and temp dirs."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from ingestion.ballot_locations.find import HostBlocked, Page
from ingestion.ballot_locations.watch import (
    main,
    measure_key,
    nearest_year,
    passing_scopes,
    upcoming_measures,
    watch_scope,
)

LOC = "https://sos.example.gov/ballot-measures"
TODAY = date(2026, 12, 16)
PAGE = (
    "<html><body><h1>Ballot measures</h1>"
    "<h2>November 3, 2026 general election</h2><p>Amendment 3: property tax relief for seniors.</p>"
    "<h2>Past measures</h2><p>Amendment 1 (2024): agricultural land tax.</p>"
    "<p>Amendment 2 was decided in the November 2022 election.</p>"
    "<h2>2027 special election</h2><p>Question 1: school bonds.</p>"
    "</body></html>"
)
VALIDATION = {
    "scope": "state:ZZ",
    "passes_bar": True,
    "location": LOC,
    "results": [
        {
            "key": "a1",
            "title": "Agricultural land tax",
            "label": "Amendment 1",
            "year": 2024,
        }
    ],
}


def fake(url: str) -> Page:
    return Page(url, 200, PAGE) if url == LOC else Page(url, 404, "")


def test_lists_only_upcoming_unknown_measures_with_evidence() -> None:
    r = watch_scope(VALIDATION, fake, TODAY)
    assert r is not None and r["scope"] == "state:ZZ" and r["location"] == LOC
    got = {m["key"]: m for m in r["measures"]}
    assert set(got) == {"amendment-3-2026", "question-1-2027"}
    a3 = got["amendment-3-2026"]
    assert (
        a3["label"] == "Amendment 3"
        and a3["election_year"] == 2026
        and a3["url"] == LOC
    )
    assert "property tax relief" in a3["passage"]
    assert a3["new"] is True and a3["first_seen"] == a3["last_seen"]


def test_a_label_with_no_year_or_a_past_year_is_not_guessed() -> None:
    assert upcoming_measures("Measure A would fund parks.", LOC, 2026) == []
    # A page date is not an election.
    assert (
        upcoming_measures("Amendment 3 on taxes. Updated 2026. © 2026", LOC, 2026) == []
    )
    assert upcoming_measures("Proposition 9 passed in 2024.", LOC, 2026) == []


def test_the_nearest_year_decides_not_any_year_in_the_passage() -> None:
    text = "Amendment 1 (2024) is listed below the 2026 election calendar."
    assert nearest_year(text, 0, len("Amendment 1")) == 2024
    assert upcoming_measures(text, LOC, 2026) == []


def test_a_known_past_measure_is_left_out() -> None:
    text = "2026 election: Amendment 3 on taxes."
    known = {measure_key("amendment", "3", 2026)}
    assert upcoming_measures(text, LOC, 2026, known) == []


def test_a_plural_type_word_is_not_a_label() -> None:
    assert upcoming_measures("2026 ballot measures and questions", LOC, 2026) == []


def test_prose_and_years_are_not_labels() -> None:
    for text in (
        "This measure to fund roads goes to voters in November 2026.",
        "The issue is on the 2026 ballot.",
        "Issue 2026 results for the November 2026 election.",
    ):
        assert upcoming_measures(text, LOC, 2026) == [], text


def test_letters_and_aliases_normalize() -> None:
    got = upcoming_measures(
        "For the 2026 ballot, Prop 50 and Measure B are certified.", LOC, 2026
    )
    assert [(m["key"], m["label"]) for m in got] == [
        ("proposition-50-2026", "Proposition 50"),
        ("measure-b-2026", "Measure B"),
    ]


def test_first_seen_is_kept_and_new_only_for_new_measures() -> None:
    previous = {
        "measures": [
            {"key": "amendment-3-2026", "first_seen": "2026-12-01T06:00:00+00:00"}
        ]
    }
    r = watch_scope(VALIDATION, fake, TODAY, previous)
    got = {m["key"]: m for m in r["measures"]}
    assert got["amendment-3-2026"]["first_seen"] == "2026-12-01T06:00:00+00:00"
    assert got["amendment-3-2026"]["new"] is False
    assert got["question-1-2027"]["new"] is True


def test_an_unreadable_page_keeps_the_earlier_list() -> None:
    def timeout(url: str) -> Page:
        raise TimeoutError("read timed out")

    assert watch_scope(VALIDATION, timeout, TODAY) is None
    gone = {**VALIDATION, "location": "https://sos.example.gov/gone"}
    assert watch_scope(gone, fake, TODAY) is None
    assert (
        watch_scope(
            VALIDATION, lambda u: Page(u, 200, "<html><body> </body></html>"), TODAY
        )
        is None
    )


def test_a_blocked_site_is_not_asked_again_and_other_scopes_go_on(
    tmp_path: Path,
) -> None:
    vdir, out = tmp_path / "validation", tmp_path / "upcoming"
    other = "https://elections.example.org/measures"
    _write(vdir, "state_ZZ.json", VALIDATION)
    _write(
        vdir,
        "state_ZY.json",
        {**VALIDATION, "scope": "state:ZY", "location": LOC + "?b"},
    )
    _write(
        vdir, "state_ZX.json", {**VALIDATION, "scope": "state:ZX", "location": other}
    )
    asked: list[str] = []

    def fetch(url: str) -> Page:
        asked.append(url)
        if "sos.example.gov" in url:
            raise HostBlocked("HTTP 429")
        return Page(url, 200, PAGE)

    args = [
        "--validation-dir",
        str(vdir),
        "--out-dir",
        str(out),
        "--today",
        "2026-12-16",
    ]
    assert main(args, fetcher_factory=lambda urls: fetch) == 1
    assert (
        sum("sos.example.gov" in u for u in asked) == 1
    )  # stopped after the first 429
    assert (out / "state_ZX.json").exists() and not (out / "state_ZZ.json").exists()


def _write(d: Path, name: str, data: dict) -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(json.dumps(data), encoding="utf-8")


def test_only_passing_scopes_are_checked(tmp_path: Path) -> None:
    vdir = tmp_path / "validation"
    _write(vdir, "state_ZZ.json", VALIDATION)
    _write(
        vdir,
        "state_YY.json",
        {"scope": "state:YY", "passes_bar": False, "location": None},
    )
    assert [r["scope"] for r in passing_scopes(vdir)] == ["state:ZZ"]


def test_main_writes_the_upcoming_file_and_keeps_it_on_a_failed_rerun(
    tmp_path: Path,
) -> None:
    vdir, out = tmp_path / "validation", tmp_path / "upcoming"
    _write(vdir, "state_ZZ.json", VALIDATION)
    args = [
        "--validation-dir",
        str(vdir),
        "--out-dir",
        str(out),
        "--today",
        "2026-12-16",
    ]
    assert main(args, fetcher_factory=lambda urls: fake) == 0
    saved = json.loads((out / "state_ZZ.json").read_text())
    assert {m["key"] for m in saved["measures"]} == {
        "amendment-3-2026",
        "question-1-2027",
    }

    def blocked(url: str) -> Page:
        raise HostBlocked("HTTP 403")

    assert main(args, fetcher_factory=lambda urls: blocked) == 1
    assert json.loads((out / "state_ZZ.json").read_text()) == saved


def test_dry_run_fetches_nothing(tmp_path: Path) -> None:
    vdir = tmp_path / "validation"
    _write(vdir, "state_ZZ.json", VALIDATION)

    def never(urls):
        raise AssertionError("dry run must not build a fetcher")

    assert (
        main(
            [
                "--validation-dir",
                str(vdir),
                "--out-dir",
                str(tmp_path / "o"),
                "--dry-run",
            ],
            never,
        )
        == 0
    )
    assert not (tmp_path / "o").exists()
