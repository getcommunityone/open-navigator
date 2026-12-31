"""#5913: reading archive.org's copy of the mayoral election results, on a made-up page in the real page's layout."""

from __future__ import annotations

from datetime import date

import pytest

from scrapers.uscm.election_winners import copy_time, copy_url, parse_results

PAGE = """<table>
<tr><th>City</th><th>Current Mayor</th><th>Population</th><th>Election Date</th><th>Winner/Notes</th></tr>
<tr><td colspan="5"><hr/></td></tr>
<tr class="state"><td><b>Georgia</b></td></tr>
<tr><td>Alphaville</td><td>Ada Example</td><td>44,000</td><td>11/03/2026</td><td>Ben  Example</td></tr>
<tr><td>Betatown (GA)</td><td>Cy Example</td><td>31,000</td><td>11/03/2026</td><td>Runoff: Cy Example vs. Dee Example 12/1</td></tr>
<tr><td>Gammaton</td><td>Eli Example</td><td>31,000</td><td>TBD</td><td></td></tr>
<tr class="state"><td><b>Atlantis</b></td></tr>
<tr><td>Deepburg</td><td>Flo Example</td><td>31,000</td><td>11/03/2026</td><td>Gus Example</td></tr>
<tr class="state"><td><b>District of Columbia</b></td></tr>
<tr><td>Washington</td><td>Hal Example</td><td>702,250</td><td>12/08/2026</td><td></td></tr>
</table>"""


def test_each_city_gets_its_state_date_and_winner():
    rows = [(r.state_code, r.municipality_name, r.election_date, r.winner_raw) for r in parse_results(PAGE)]
    assert rows == [
        ("GA", "Alphaville", date(2026, 11, 3), "Ben Example"),
        ("GA", "Betatown", date(2026, 11, 3), "Runoff: Cy Example vs. Dee Example 12/1"),
        ("DC", "Washington", date(2026, 12, 8), None),
    ]


def test_a_page_without_the_table_gives_nothing():
    assert parse_results("<html><p>Blocked</p></html>") == []


def test_the_copy_is_named_by_its_time():
    assert copy_url("20261112051531").startswith("https://web.archive.org/web/20261112051531id_/https://www.usmayors.org/")
    assert copy_time("20261112051531").isoformat() == "2026-11-12T05:15:31+00:00"
    with pytest.raises(ValueError):
        copy_url("latest")
