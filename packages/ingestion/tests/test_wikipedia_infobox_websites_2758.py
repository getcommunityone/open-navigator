"""Parsing the infobox ``website =`` field (#2758)."""

import pytest
from ingestion.wikipedia.infobox_websites import parse_infobox_website


@pytest.mark.parametrize(
    ("text", "url"),
    [
        (
            "{{Infobox settlement\n| name = Haven Township\n| website = {{URL|https://www.haventwp.org/}}\n}}",
            "https://www.haventwp.org/",
        ),
        ("| website = {{url|newdoseytownship.com}}\n", "http://newdoseytownship.com"),
        (
            "| website = [http://sandstone.govoffice.com City of Sandstone]\n",
            "http://sandstone.govoffice.com",
        ),
        (
            "|website=https://oronocotownship-mn.gov/ <!-- official -->\n",
            "https://oronocotownship-mn.gov/",
        ),
        ("| website = vermilionlaketwp.org\n", "http://vermilionlaketwp.org"),
        (
            "| website = {{URL|1=stillwatertownshipmn.gov}}\n",
            "http://stillwatertownshipmn.gov",
        ),
    ],
)
def test_reads_url(text, url):
    assert parse_infobox_website(text)[1] == url


@pytest.mark.parametrize(
    "text",
    [
        "| website =\n| footnotes = x\n",  # empty: must not read the next line
        "| website = <!-- add -->\n",
        "| website = {{Official URL}}\n",  # reads Wikidata P856, which these places lack
        "{{Infobox settlement\n| name = X\n}}",
        "",
    ],
)
def test_no_url(text):
    assert parse_infobox_website(text)[1] is None
