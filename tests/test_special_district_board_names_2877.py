"""#2877: the seed of usual special district board names is well formed and says what the Census report says."""
import csv
import re
from pathlib import Path

SEED = Path(__file__).parents[1] / "dbt_project/seeds/special_district_board_names.csv"
ROWS = list(csv.DictReader(SEED.open()))


def _names(state: str, code: str, district: str) -> set[str]:
    """The usual names a district matches, as the model matches them (Postgres \\m and \\M are word boundaries)."""
    return {
        r["body_name"] for r in ROWS
        if r["state_code"] == state and code in r["function_codes"].split("|")
        and re.search(re.sub(r"\\[mM]", r"\\b", r["name_pattern"]), district, re.I)
    }


def test_one_row_per_state_functions_and_words():
    keys = [(r["state_code"], r["function_codes"], r["name_pattern"]) for r in ROWS]
    assert len(keys) == len(set(keys))


def test_rows_are_well_formed():
    for r in ROWS:
        assert re.fullmatch(r"[A-Z]{2}", r["state_code"]), r
        assert re.fullmatch(r"\d{2}(\|\d{2})*", r["function_codes"]), r
        assert r["body_name"].startswith("Board of "), r
        assert r["report_heading"].strip(), r


def test_names_the_report_gives():
    assert _names("CO", "24", "Aspen Fire Protection District") == {"Board of Directors"}
    assert _names("NY", "24", "Barnard Fire District") == {"Board of Fire Commissioners"}
    assert _names("IA", "88", "Polk Soil and Water Conservation District") == {"Board of Commissioners"}
    assert _names("CA", "52", "Altadena Library District") == {"Board of Trustees"}


def test_no_usual_name_where_the_report_gives_none_or_several():
    # Arizona calls it only "a board"; Illinois park districts have trustees or commissioners.
    assert _names("AZ", "24", "Daisy Mountain Fire District") == set()
    assert _names("IL", "61", "Champaign Park District") == set()
