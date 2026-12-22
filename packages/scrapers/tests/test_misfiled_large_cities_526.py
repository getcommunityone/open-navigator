"""Three large cities' own channels are filed under the city, not a same-named place in another state (#526)."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

SEED = Path(__file__).resolve().parents[3] / "dbt_project" / "seeds" / "youtube_channel_attribution_override.csv"


@pytest.mark.parametrize(
    ("channel_id", "jurisdiction_id", "state_code"),
    [
        ("UCeWD_XkeL2Hz2iLMAffHpaw", "lewisville_4842508", "TX"),
        ("UCbOkz_e8N4rIFiZkmWTkf8g", "murfreesboro_4751560", "TN"),
        ("UCuibjMb1CoCGoWc11bO6AKA", "dearborn_2621000", "MI"),
    ],
)
def test_channel_is_filed_under_the_large_city(channel_id: str, jurisdiction_id: str, state_code: str) -> None:
    with SEED.open(newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["channel_id"] == channel_id]
    assert [(r["video_id"], r["jurisdiction_id"], r["state_code"]) for r in rows] == [("", jurisdiction_id, state_code)]
