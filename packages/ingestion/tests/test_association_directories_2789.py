"""Wisconsin Towns Association and NYCOM directory parsing, and exact Census GEOID resolution (#2789)."""

from ingestion.leagueofcities.assoc_common import GeoidIndex, norm_name
from ingestion.leagueofcities.nycom import parse_detail, parse_list
from ingestion.leagueofcities.wisctowns import parse_table, to_league_rows

WI_ROWS = [
    ("county", "Adams County", "55001", None),
    ("county", "Green County", "55045", None),
    ("township", "Adams", "5500100300", None),
    ("township", "Adams", "5504500325", None),
    ("township", "McMillan", "5507347000", None),
    ("county", "Marathon County", "55073", None),
    ("municipality", "Adell", "5500300", "47"),
]


def test_parse_wi_table():
    page = (
        "<table><tr><th>Town Name</th><th>County</th><th>Website URL</th></tr>"
        "<tr><td>Abrams</td><td>Oconto</td><td><a href='//www.townofabrams.com\n'>www.townofabrams.com</a></td></tr>"
        "<tr><td>Adams</td><td>Green</td><td>www.adamstownshipwi.com</td></tr></table>"
    )
    assert parse_table(page) == [
        {
            "town": "Abrams",
            "county": "Oconto",
            "website": "https://www.townofabrams.com",
        },
        {
            "town": "Adams",
            "county": "Green",
            "website": "https://www.adamstownshipwi.com",
        },
    ]


def test_same_named_towns_resolve_by_county():
    idx = GeoidIndex(WI_ROWS)
    assert idx.township_in_county("Adams", "Adams") == "5500100300"
    assert idx.township_in_county("Adams", "Green") == "5504500325"
    assert idx.township_in_county("Adams", "Dane") is None  # county unknown: no guess
    assert idx.township_in_county("Mc Millan", "Marathon") == "5507347000"


def test_village_rows_and_league_format():
    idx = GeoidIndex(WI_ROWS)
    rows = to_league_rows(
        [
            {
                "town": "Vil Of Adell",
                "county": "Sheboygan",
                "website": "https://adell.example",
            },
            {
                "town": "Adams",
                "county": "Green",
                "website": "https://www.adamstownshipwi.com",
            },
        ],
        idx,
    )
    assert (rows[0]["name"], rows[0]["municipality_type"], rows[0]["census_geoid"]) == (
        "Village of Adell",
        "village",
        "5500300",
    )
    assert (rows[1]["name"], rows[1]["census_geoid"], rows[1]["source_detail"]) == (
        "Town of Adams",
        "5504500325",
        "Green County",
    )


def test_ambiguous_municipality_is_not_guessed():
    idx = GeoidIndex(
        [("municipality", "Salem", "1", "47"), ("municipality", "Salem", "2", "47")]
    )
    assert idx.municipality("Village of Salem", "47") is None


def test_norm_name():
    assert (
        norm_name("Town of Mt. Pleasant") == norm_name("Mount Pleasant") == "mtpleasant"
    )
    assert norm_name("Lagrange") == norm_name("La Grange")


def test_parse_nycom_list_and_detail():
    page = (
        "<tr><th>Municipality</th><th>Type</th><th>Population</th><th>County</th></tr>"
        '<tr><td><a href="/about/city-village-directory/municipality?muni=2">Village of Shoreham</a></td>'
        "<td>VILLAGE</td><td>561</td><td>Suffolk County</td></tr>"
    )
    assert parse_list(page) == [
        {
            "name": "Village of Shoreham",
            "type": "VILLAGE",
            "population": 561,
            "county": "Suffolk County",
            "muni_id": "2",
            "url": "https://www.nycom.org/about/city-village-directory/municipality?muni=2",
        }
    ]
    detail = """<ul class="uk-list muni-details">
    <li class="label_website"><span>Website:</span> <a href="http://www.shorehamvillage.org" target="_blank">www.shorehamvillage.org</a></li>
    <li class="street"><span>Address:</span> <div>
        PO Box 389<br>
        80 Woodville Road<br>        Shoreham, NY 11786-0389</div></li>
    <li class="label_phone"><span>Phone:</span> (631) 821-0680</li>
    <li class="label_fax"><span>Fax:</span> (631) 821-4102</li></ul>"""
    assert parse_detail(detail) == {
        "website": "http://www.shorehamvillage.org",
        "address": "PO Box 389, 80 Woodville Road, Shoreham, NY 11786-0389",
        "phone": "(631) 821-0680",
        "fax": "(631) 821-4102",
    }


def test_county_home_page_is_not_a_town_site():
    from ingestion.leagueofcities.wisctowns import county_page_for_town

    assert county_page_for_town("https://www.co.pierce.wi.us", "Salem")
    assert county_page_for_town(
        "https://www.co.pierce.wi.us/government/municipal", "Ellsworth"
    )
    assert county_page_for_town("https://www.bayfieldcounty.wi.gov", "Barksdale")
    assert not county_page_for_town("https://dunncountywi.gov/townofgrant", "Grant")
    assert not county_page_for_town("https://www.co.dunn.wi.us/sandcreek", "Sand Creek")
    assert not county_page_for_town(
        "https://www.townofadamsjacksoncountywi.com", "Adams"
    )
    assert not county_page_for_town("https://www.co.menominee.wi.us", "Menominee")
