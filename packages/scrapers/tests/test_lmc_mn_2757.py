"""League of Minnesota Cities directory parsing (#2757). Only website, county and population are read."""

from scrapers.leagueofcities.lmc_mn import parse_detail, parse_results

ROW = """<tr><td><span class="headline">{label}:</span></td><td>
    <span id="{sid}">{value}</span></td></tr>"""


def _page(site: str, county: str = "Jackson<br>", pop: str = "104") -> str:
    return "".join(
        [
            ROW.format(
                label="Email",
                sid="lblEmail",
                value="<a href='mailto:clerk@x.mn'><strong>clerk@x.mn</strong></a>",
            ),
            ROW.format(label="Web Site", sid="lblWebSite", value=site),
            ROW.format(label="Address", sid="lblAddrLine1", value="PO Box 97"),
            ROW.format(label="County", sid="lblCounty", value=county),
            ROW.format(label="Population", sid="lblPopulation", value=pop),
        ]
    )


def test_detail_with_website():
    page = _page(
        "<a href='http://www.ci.ada.mn.us' target='_blank'><strong>www.ci.ada.mn.us</strong></a>",
        "Norman<br>",
        "1,610",
    )
    assert parse_detail(page) == {
        "website": "http://www.ci.ada.mn.us",
        "county": "Norman",
        "population": 1610,
    }


def test_detail_without_website_reads_nothing_else():
    d = parse_detail(_page("<a href='' target='_blank'><strong></strong></a>"))
    assert d == {"website": None, "county": "Jackson", "population": 104}
    assert "clerk" not in str(d)


def test_detail_bare_domain_in_text():
    assert (
        parse_detail(_page("<a href=''><strong>adamsmn.com</strong></a>"))["website"]
        == "http://adamsmn.com"
    )


def test_results():
    page = "<a href='citydetail.aspx?city=17045'>Ada</a> <a href=\"citydetail.aspx?city=21982\">Adams</a>"
    assert parse_results(page) == [
        ("Ada", "https://mylmc.lmc.org/cms/cities/citydetail.aspx?city=17045"),
        ("Adams", "https://mylmc.lmc.org/cms/cities/citydetail.aspx?city=21982"),
    ]
