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
    d = parse_detail(page)
    assert {k: d[k] for k in ("website", "county", "population")} == {
        "website": "http://www.ci.ada.mn.us",
        "county": "Norman",
        "population": 1610,
    }


def test_detail_without_website():
    d = parse_detail(_page("<a href='' target='_blank'><strong></strong></a>"))
    assert {k: d[k] for k in ("website", "county", "population")} == {
        "website": None,
        "county": "Jackson",
        "population": 104,
    }
    assert d["email"] == "clerk@x.mn"  # the city office's address (#2774)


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


def test_office_contact_2774():
    page = (
        '<span id="lblOrgName">Erhard</span>'
        '<span id="lblPhone">(218) 842-5201       </span>'
        '<span id="lblFax">(218) 842-5202</span>'
        "<span id=\"lblEmail\"><a href='mailto:erhardcity@prtel.com'><strong>erhardcity@prtel.com</strong></a></span>"
        '<span id="lblAddrLine1">PO Box 96</span><span id="lblAddrLine2"></span>'
        '<span id="lblZip">56534-0096</span>'
        '<span id="lblHours"></span>'
        '<span id="lblMeetings">Times: 2nd Monday</span>'
    )
    d = parse_detail(page)
    assert d["phone"] == "(218) 842-5201"
    assert d["fax"] == "(218) 842-5202"
    assert d["email"] == "erhardcity@prtel.com"
    assert d["address"] == "PO Box 96, Erhard, MN 56534-0096"
    assert d["hours"] is None
    assert d["council_meeting"] == "Times: 2nd Monday"


def test_office_contact_empty_email_2774():
    d = parse_detail(
        "<span id=\"lblEmail\"><a href='mailto:'><strong></strong></a></span>"
    )
    assert d["email"] is None and d["address"] is None
