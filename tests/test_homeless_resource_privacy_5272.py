"""Unit tests for private shelter location withholding rules (#5272).

Uses synthetic placeholder names only — never real domestic violence shelter names,
addresses, or coordinates.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = REPO_ROOT / "dbt_project" / "models" / "marts" / "homeless_resource.sql"
#: The words themselves, shared with nearby_place (#5848).
TERMS_PATH = REPO_ROOT / "dbt_project" / "macros" / "private_shelter_terms.sql"


def _extract_withhold_regex() -> re.Pattern[str]:
    sql = MODEL_PATH.read_text(encoding="utf-8")
    uses = r"t\.txt\s*~\*\s*'\{\{ private_shelter_terms\(\) \}\}'\s*\)\s*as\s+location_withheld_direct"
    assert re.search(uses, sql), (
        "homeless_resource.sql no longer withholds a location by the private shelter terms"
    )
    m = re.search(
        r"-#\}\s*(\S.*?)\s*\{%- endmacro",
        TERMS_PATH.read_text(encoding="utf-8"),
        re.DOTALL,
    )
    assert m, "Could not find the terms in private_shelter_terms.sql"
    pg_pat = m.group(1).replace("''", "'")
    py_pat = pg_pat.replace(r"\m", r"\b").replace(r"\M", r"\b")
    return re.compile(py_pat, re.IGNORECASE)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Example Domestic Violence Shelter", True),
        ("Example Domestic Abuse Hotline", True),
        ("Example Battered Women Shelter", True),
        ("Example Family Violence Center", True),
        ("Example Safe House", True),
        ("Example Safehouse", True),
        ("Example Intimate Partner Violence Services", True),
        ("Example Sexual Assault Crisis Center", True),
        ("Example Rape Crisis Line", True),
        ("Example DV Shelter", True),
        ("Example Women's Crisis Center", True),
        ("Example Women’s Crisis Center", True),
        ("Example Violence Centers", True),
        ("Example City Food Pantry", False),
        ("Example Homeless Day Shelter", False),
        ("Example Family Emergency Shelter", False),
    ],
)
def test_private_shelter_pattern_matches_expected_terms(
    text: str, expected: bool
) -> None:
    pat = _extract_withhold_regex()
    assert bool(pat.search(text)) is expected


def test_location_withheld_propagates_across_normalized_name_city_state() -> None:
    sql = MODEL_PATH.read_text(encoding="utf-8")
    assert "withheld_keys" in sql
    assert "location_withheld_direct" in sql
    assert "wk.state_code = tr.state_code" in sql
    assert "wk.city_key = tr.city_key" in sql
    assert "wk.name_key = tr.name_key" in sql
    assert "location_withheld::boolean" in sql
