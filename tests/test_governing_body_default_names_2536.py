"""#2536: the seed of usual governing body names covers every place and holds one name per state, type and form."""
import csv
from pathlib import Path

SEED = Path(__file__).parents[1] / "dbt_project/seeds/governing_body_default_names.csv"
ROWS = list(csv.DictReader(SEED.open()))


def test_one_name_per_state_type_and_form():
    keys = [(r["state_code"], r["jurisdiction_type"], r["government_form"]) for r in ROWS]
    assert len(keys) == len(set(keys))
    assert all(r["body_name"].strip() for r in ROWS)


def test_every_type_has_a_name_for_any_state():
    fallback = {r["jurisdiction_type"] for r in ROWS if r["state_code"] == "US" and not r["government_form"]}
    assert fallback == {"county", "city", "town", "school_district"}


def test_names_the_issue_gives():
    name = {(r["state_code"], r["jurisdiction_type"], r["government_form"]): r["body_name"] for r in ROWS}
    assert name["TX", "county", ""] == "Commissioners Court"
    assert name["TX", "school_district", ""] == "Board of Trustees"
    # Louisiana parishes have a police jury or a parish council, so the usual name takes no side.
    assert name["LA", "county", ""] == "Parish Governing Body"
