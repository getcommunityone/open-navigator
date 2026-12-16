"""#1260: the county presidential and RUCC bronze loaders parse their files as published and refuse a changed layout.

The rows below are synthetic fixtures shaped like the two source files; the numbers are made up for the test only.
"""

from __future__ import annotations

import pytest
from ingestion.elections import county_president as cp
from ingestion.usda import rucc

PRES = """year,state,state_po,county_name,county_fips,office,candidate,party,candidatevotes,totalvotes,version,mode
2020,ALABAMA,AL,AUTAUGA,1001,US PRESIDENT,CANDIDATE A,DEMOCRAT,100,300,20250712,TOTAL
2024,ALABAMA,AL,AUTAUGA,1001,US PRESIDENT,CANDIDATE B,DEMOCRAT,110,320,20250712,TOTAL
2024,ALABAMA,AL,AUTAUGA,1001,US PRESIDENT,CANDIDATE C,REPUBLICAN,200,320,20250712,TOTAL
2024,GEORGIA,GA,APPLING,13001.0,US PRESIDENT,CANDIDATE B,DEMOCRAT,40,90,20250712,ELECTION DAY
2024,GEORGIA,GA,APPLING,13001.0,US PRESIDENT,CANDIDATE B,DEMOCRAT,"1,005",90,20250712,EARLY
2024,MAINE,ME,UOCAVA,NA,US PRESIDENT,CANDIDATE B,DEMOCRAT,7,9,20250712,TOTAL
"""


def test_county_president_keeps_only_the_chosen_years_as_published() -> None:
    rows = cp.parse_csv(PRES, years=[2024], source_file="countypres.csv")
    assert len(rows) == 5
    assert {r.year for r in rows} == {2024}
    first = rows[0]
    assert (
        first.state_po,
        first.county_fips,
        first.party,
        first.candidatevotes,
        first.totalvotes,
    ) == (
        "AL",
        "01001",
        "DEMOCRAT",
        110,
        320,
    )
    assert first.source_url == cp.SOURCE_URL and first.source_file == "countypres.csv"


def test_county_president_keeps_every_vote_mode_and_pads_fips() -> None:
    rows = cp.parse_csv(PRES, years=[2024], source_file="f.csv")
    ga = [r for r in rows if r.state_po == "GA"]
    assert [r.mode for r in ga] == ["ELECTION DAY", "EARLY"]
    assert {r.county_fips for r in ga} == {"13001"}
    assert ga[1].candidatevotes == 1005


def test_county_president_na_fips_is_none_not_invented() -> None:
    me = [
        r
        for r in cp.parse_csv(PRES, years=[2024], source_file="f.csv")
        if r.state_po == "ME"
    ]
    assert me[0].county_fips is None


def test_county_president_several_years() -> None:
    rows = cp.parse_csv(PRES, years=[2020, 2024], source_file="f.csv")
    assert {r.year for r in rows} == {2020, 2024}


def test_county_president_refuses_a_changed_layout() -> None:
    with pytest.raises(ValueError, match="missing columns"):
        cp.parse_csv("year,state,votes\n2024,AL,1\n", years=[2024], source_file="f.csv")


@pytest.mark.parametrize(
    "raw,want",
    [
        ("1001", "01001"),
        ("1001.0", "01001"),
        ("56045", "56045"),
        ("", None),
        ("NA", None),
        ("2938000", None),
        ("abc", None),
    ],
)
def test_county_fips(raw, want) -> None:
    assert cp.county_fips(raw) == want


RUCC_LONG = """FIPS,State,County_Name,Attribute,Value
01001,AL,Autauga County,Population_2020,1000
01001,AL,Autauga County,RUCC_2023,2
01001,AL,Autauga County,Description,"Metro - Counties in metro areas of 250,000 to 1 million population"
1003,AL,Baldwin County,Population_2020,2000
1003,AL,Baldwin County,RUCC_2023,3
1003,AL,Baldwin County,Description,"Metro - Counties in metro areas of fewer than 250,000 population"
02999,AK,Bad Code Borough,RUCC_2023,12
"""

RUCC_WIDE = """FIPS,State,County_Name,Population_2020,RUCC_2023,Description
01001,AL,Autauga County,"1,000",2,Metro
35013,NM,Doña Ana County,3000,3,Metro
"""


def test_rucc_long_layout_merges_one_row_per_county() -> None:
    rows = rucc.parse_csv(RUCC_LONG, source_file="r.csv")
    assert [r.county_fips for r in rows] == ["01001", "01003", "02999"]
    a = rows[0]
    assert (a.state, a.county_name, a.population_2020, a.rucc_2023) == (
        "AL",
        "Autauga County",
        1000,
        2,
    )
    assert a.description.startswith("Metro - Counties in metro areas of 250,000")
    assert rows[1].rucc_2023 == 3


def test_rucc_out_of_range_code_is_none() -> None:
    bad = rucc.parse_csv(RUCC_LONG, source_file="r.csv")[2]
    assert bad.rucc_2023 is None
    assert bad.population_2020 is None


def test_rucc_wide_layout() -> None:
    rows = rucc.parse_csv(RUCC_WIDE, source_file="r.csv")
    assert [(r.county_fips, r.population_2020, r.rucc_2023) for r in rows] == [
        ("01001", 1000, 2),
        ("35013", 3000, 3),
    ]
    assert rows[1].county_name == "Doña Ana County"
    assert rows[0].source_url == rucc.SOURCE_URL


def test_rucc_refuses_an_unknown_layout() -> None:
    with pytest.raises(ValueError, match="neither the long nor the wide"):
        rucc.parse_csv(
            "FIPS,State,County_Name,Code\n01001,AL,Autauga,2\n", source_file="r.csv"
        )
    with pytest.raises(ValueError, match="missing"):
        rucc.parse_csv("GEOID,RUCC_2023\n01001,2\n", source_file="r.csv")


class _Cur:
    def __init__(self, log):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return None

    def execute(self, sql, params=None):
        self.log.append((sql.strip().split()[0], params))


class _Conn:
    def __init__(self):
        self.log: list = []
        self.committed = False

    def cursor(self):
        return _Cur(self.log)

    def commit(self):
        self.committed = True


def test_replace_years_deletes_those_years_then_inserts() -> None:
    conn = _Conn()
    rows = cp.parse_csv(PRES, years=[2024], source_file="f.csv")
    assert cp.replace_years(conn, rows, [2024]) == 5
    verbs = [v for v, _ in conn.log]
    assert verbs[0] == "CREATE" and verbs[1] == "DELETE" and verbs.count("INSERT") == 5
    assert conn.log[1][1] == ([2024],)
    assert conn.committed


def test_rucc_upsert_writes_each_county() -> None:
    conn = _Conn()
    assert rucc.upsert(conn, rucc.parse_csv(RUCC_WIDE, source_file="r.csv")) == 2
    assert [v for v, _ in conn.log].count("INSERT") == 2
    assert conn.committed
