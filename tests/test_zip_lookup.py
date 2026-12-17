"""#2927: a ZIP resolves without a question when one answer holds 95% of its people; otherwise one question per layer.

Rows are synthetic overlap rows shaped like ``zip_jurisdiction_overlap``; no database.
"""

from __future__ import annotations

import pytest

from api.zip_lookup import normalize_zip, resolve_zip


def _row(layer: str, jid: str, name: str, share: float, zcta: str = "35401") -> dict:
    return {"zcta": zcta, "layer": layer, "jurisdiction_id": jid, "name": name, "population_share": share}


def test_whole_zip_resolves_every_layer_without_a_question() -> None:
    body = resolve_zip(
        "35401",
        [
            _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.99),
            _row("place", "tuscaloosa_01125", "Tuscaloosa County (unincorporated)", 0.01),
            _row("county", "tuscaloosa_01125", "Tuscaloosa County", 1.0),
            _row("school_district", "tuscaloosa_0103360", "Tuscaloosa City Schools", 0.97),
        ],
    )
    assert body["questions"] == []
    assert [(r["layer"], r["jurisdiction_id"]) for r in body["resolved"]] == [
        ("place", "tuscaloosa_0177256"),
        ("county", "tuscaloosa_01125"),
        ("school_district", "tuscaloosa_0103360"),
    ]


def test_partly_inside_city_limits_asks_one_question_for_place_only() -> None:
    body = resolve_zip(
        "35405",
        [
            _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.62, "35405"),
            _row("place", "tuscaloosa_01125", "Tuscaloosa County (unincorporated)", 0.38, "35405"),
            _row("county", "tuscaloosa_01125", "Tuscaloosa County", 1.0, "35405"),
        ],
    )
    assert [r["layer"] for r in body["resolved"]] == ["county"]
    assert body["questions"] == [
        {
            "layer": "place",
            "choices": [
                {"jurisdiction_id": "tuscaloosa_0177256", "name": "Tuscaloosa", "label": "Tuscaloosa", "state_code": None,
                 "population_share": 0.62},
                {
                    "jurisdiction_id": "tuscaloosa_01125",
                    "name": "Tuscaloosa County (unincorporated)",
                    "label": "Tuscaloosa County (unincorporated)",
                    "state_code": None,
                    "population_share": 0.38,
                },
            ],
        }
    ]


def test_multi_city_zip_lists_each_city_and_drops_slivers() -> None:
    body = resolve_zip(
        "35476",
        [
            _row("place", "northport_0155200", "Northport", 0.55, "35476"),
            _row("place", "tuscaloosa_0177256", "Tuscaloosa", 0.40, "35476"),
            _row("place", "coker_0116336", "Coker", 0.045, "35476"),
            _row("place", "lake_view_0141384", "Lake View", 0.005, "35476"),
        ],
    )
    (q,) = body["questions"]
    assert [c["name"] for c in q["choices"]] == ["Northport", "Tuscaloosa", "Coker"]


def test_exactly_95_percent_resolves() -> None:
    body = resolve_zip("35401", [_row("county", "a", "A", 0.95), _row("county", "b", "B", 0.05)])
    assert body["resolved"] == [{"layer": "county", "jurisdiction_id": "a", "name": "A", "state_code": None}]


def test_never_fewer_than_two_choices() -> None:
    body = resolve_zip("35401", [_row("place", "a", "A", 0.94), _row("place", "b", "B", 0.004)])
    assert [c["jurisdiction_id"] for c in body["questions"][0]["choices"]] == ["a", "b"]


def test_special_district_layers_follow_base_layers_and_rows_for_other_zips_are_ignored() -> None:
    body = resolve_zip(
        "35401",
        [
            _row("special_district:water", "w1", "Water Authority", 1.0),
            _row("county", "c", "County", 1.0),
            _row("county", "other", "Other County", 1.0, zcta="99999"),
            _row("place", "zero", "Nobody", 0.0),
        ],
    )
    assert [r["layer"] for r in body["resolved"]] == ["county", "special_district:water"]
    assert body["questions"] == []


def test_no_rows_is_empty_not_invented() -> None:
    assert resolve_zip("35401", []) == {"zip": "35401", "resolved": [], "questions": []}


@pytest.mark.parametrize(("raw", "want"), [("35401", "35401"), (" 35401 ", "35401"), ("35401-1234", "35401")])
def test_normalize_zip(raw: str, want: str) -> None:
    assert normalize_zip(raw) == want


@pytest.mark.parametrize("raw", ["3540", "354011", "abcde", "", "35401-12"])
def test_normalize_zip_refuses(raw: str) -> None:
    with pytest.raises(ValueError):
        normalize_zip(raw)
