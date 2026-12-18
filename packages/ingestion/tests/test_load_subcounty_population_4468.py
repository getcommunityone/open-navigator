"""Census population estimates for towns and cities: keys match our geoids, unknown stays unknown (#4468)."""

from __future__ import annotations

import pytest
from ingestion.census.load_subcounty_population import population_rows

HEADER = (
    "SUMLEV,STATE,COUNTY,PLACE,COUSUB,CONCIT,PRIMGEO_FLAG,FUNCSTAT,NAME,STNAME,"
    "ESTIMATESBASE2020,POPESTIMATE2020,POPESTIMATE2024,POPESTIMATE2025"
)


def _csv(tmp_path, *lines, header=HEADER):
    path = tmp_path / "sub-est2025.csv"
    path.write_text("\n".join([header, *lines]) + "\n", encoding="latin-1")
    return path


def test_towns_and_cities_get_the_geoids_our_jurisdictions_carry(tmp_path):
    path = _csv(
        tmp_path,
        "040,01,000,00000,00000,00000,0,A,Alabama,Alabama,5025437,5032962,5163055,5193088",
        "061,9,1,00000,190,00000,0,A,Andover town,Connecticut,3151,3150,3200,3210",
        "162,1,000,124,00000,00000,0,A,Abbeville city,Alabama,2355,2355,2391,2378",
        "157,01,001,00124,00000,00000,0,A,Abbeville city (pt.),Alabama,10,10,10,10",
    )
    rows = population_rows(path, 2025, "https://example.test/sub-est2025.csv")
    by_level = {r[1]: r for r in rows}
    assert set(by_level) == {"061", "162"}
    town = by_level["061"]
    assert town[2] == "0900100190" and town[3] == "Andover town" and town[6] == 3210
    city = by_level["162"]
    assert city[2] == "0100124" and city[6] == 2378 and city[8] == 2355


def test_an_empty_estimate_is_unknown_never_zero(tmp_path):
    path = _csv(
        tmp_path,
        "061,09,001,00000,00190,00000,0,A,Andover town,Connecticut,3151,3150,3200,",
    )
    (row,) = population_rows(path, 2025, "u")
    assert row[6] is None


def test_a_file_without_the_vintage_column_is_refused(tmp_path):
    path = _csv(tmp_path, header=HEADER.replace(",POPESTIMATE2025", ""))
    with pytest.raises(ValueError, match="POPESTIMATE2025"):
        population_rows(path, 2025, "u")
