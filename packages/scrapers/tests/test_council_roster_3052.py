"""scrapers.officials.roster (#3052): the members a governing body's page lists. Every name here is made up."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from scrapers.officials import read_pages as rp
from scrapers.officials import roster

URL = "https://www.sampleton.org/1213/City-Council"
AT = datetime(2026, 12, 30, tzinfo=UTC)

# The layout of a CivicPlus council page: a photo caption, a contact for the city manager, a list and a table.
CIVICPLUS = """<html><head><title>City Council | Sampleton, AL</title></head><body><nav><a href="/1">Mayor</a></nav>
<h1>City Council</h1><h2>Sampleton City Council (2025-2029)</h2>
<p>Left to Right: Maria Ashford, Mayor Grant Smithers, Beth Holter<br>Back Left to Right: Lyle Shelby Council President Pro Tem</p>
<p>All may be contacted by calling the City Manager at 205-555-0103 or emailing
<a href="mailto:manager@sampleton.org">manager@sampleton.org</a>.</p>
<h2>Members</h2><ul>
<li>Bill Prichett<br><strong>Position</strong>: Council President - Place 3<br><strong>Term End:</strong>11/01/2027</li>
<li>Lyle Shelby<br><strong>Position</strong>: Council President Pro Temp - Place 5<br><strong>Term End:&nbsp;</strong>11/01/2027</li>
<li>Beth Holter<br><strong>Position</strong>: Council Member - Place 4<br><strong>Term End</strong>: 11/05/2029</li></ul>
<table><thead><tr><th>Name</th><th>Title</th><th>Contact</th></tr></thead><tbody>
<tr><td>Bill Prichett</td><td>Council President</td><td>Email</td></tr>
<tr><td>Maria Ashford</td><td>Council Member</td><td>Email</td></tr></tbody></table></body></html>"""


def _page(body: str, heading: str = "City Council") -> str:
    return f"<html><head><title>{heading} | Sampleton</title></head><body><h1>{heading}</h1>{body}</body></html>"


def _found(html: str) -> dict[str, str]:
    return {m.name: m.title for m in roster.governing_body_members(html)}


def test_a_civicplus_council_page():
    assert _found(CIVICPLUS) == {
        "Bill Prichett": "Council President - Place 3",
        "Lyle Shelby": "Council President Pro Temp - Place 5",
        "Beth Holter": "Council Member - Place 4",
        "Maria Ashford": "Council Member",
    }


def test_the_page_reader_returns_the_members_and_no_photo_caption():
    rows = {r["full_name"]: r for r in rp.page_people(CIVICPLUS, URL, "sampleton_0100001", AT)}
    assert {"Bill Prichett", "Lyle Shelby", "Beth Holter", "Maria Ashford"} <= set(rows)
    bill = rows["Bill Prichett"]
    assert bill["title"] == "Council President - Place 3" and bill["office"] == "City Council"
    assert bill["extractor"] == rp.ROSTER_EXTRACTOR and bill["phone"] is None and bill["email"] is None
    assert not [n for n in rows if ":" in n], "a photo caption is not a person"


@pytest.mark.parametrize(
    "body",
    [
        "<p>Mayor Ann Leeds</p><p>Council Member Tom Reedy</p><p>Council Member Cal Woods, Jr.</p>",
        "<p>Ann Leeds, Mayor</p><p>Tom Reedy, Council Member, Ward 2</p><p>Cal Woods, Jr. - Councilman</p>",
        "<h3>Mayor</h3><p>Ann Leeds</p><h3>Council Member</h3><p>Tom Reedy</p><h3>Ward 3 Council Member</h3><p>Cal Woods, Jr.</p>",
        "<h3>Ann Leeds</h3><p>Mayor</p><h3>Tom Reedy</h3><p>Councilwoman at Large</p><h3>Cal Woods, Jr.</h3><p>Alderman, District 4</p>",
    ],
)
def test_common_layouts(body):
    names = {n.replace(",", "") for n in _found(_page(body))}
    assert {"Ann Leeds", "Tom Reedy"} <= names


@pytest.mark.parametrize(
    "heading", ["Youth City Council", "Arts Council", "City Council Agendas", "Planning Commission", "Council Honors Ann Leeds",
                "Parks and Recreation Board", "Former City Council Members", "Council of Governments"]
)
def test_other_pages_give_nobody(heading):
    body = "<p>Ann Leeds, Mayor</p><p>Tom Reedy, Council Member</p><p>Cal Woods, Council Member</p>"
    assert _found(_page(body, heading)) == {}


def test_fewer_than_three_people_is_not_a_roster():
    assert _found(_page("<p>Ann Leeds, Mayor</p><p>Tom Reedy, Council Member</p>")) == {}


def test_past_members_are_left_out():
    body = ("<p>Ann Leeds, Mayor</p><p>Tom Reedy, Council Member</p><p>Cal Woods, Council Member</p>"
            "<h2>Past Council Members</h2><p>Old Timer, Council Member</p>")
    assert set(_found(_page(body))) == {"Ann Leeds", "Tom Reedy", "Cal Woods"}


def test_staff_and_residents_are_not_members():
    body = ("<p>Ann Leeds, Mayor</p><p>Tom Reedy, Council Member</p><p>Cal Woods, Council Member</p>"
            "<p>Jane Clerkson, City Clerk</p><p>Sam Resident, Business Owner</p><p>City Hall, Mayor</p>")
    assert set(_found(_page(body))) == {"Ann Leeds", "Tom Reedy", "Cal Woods"}


def test_an_email_goes_only_to_the_member_it_names():
    body = """<p>Ann Leeds, Mayor <a href="mailto:aleeds@sampleton.org">Email</a></p>
    <p>Tom Reedy, Council Member</p><p>Cal Woods, Council Member</p><a href="mailto:council@sampleton.org">Email the council</a>"""
    got = {m.name: m.email for m in roster.governing_body_members(_page(body.replace(" <a", "</p><p><a", 1)))}
    assert got == {"Ann Leeds": "aleeds@sampleton.org", "Tom Reedy": None, "Cal Woods": None}


def test_the_council_is_found_through_the_government_page():
    home = '<a href="/1192/Government">Government</a><a href="/AgendaCenter">Agendas</a>'
    gov = """<a href="/1213/City-Council">City Council</a><a href="/AgendaCenter">City Council Agendas &amp; Minutes</a>
    <a href="https://other.org/council">City Council</a><a href="/1224/Planning-Commission">Planning Commission</a>"""
    base = "https://www.sampleton.org"
    assert roster.council_links(home, base) == []
    assert roster.government_menu_links(home, base) == [f"{base}/1192/Government"]
    assert roster.council_links(gov, f"{base}/1192/Government") == [f"{base}/1213/City-Council"]


def test_seats_before_names_and_contacts_after_them():
    body = """<p>Mayor Jas Evanson</p><p>District 1 \u2013 Council Member Hal Hutton</p><p>District 2 - Council Member Jim Bakerly</p>
    <p>Tony Alvarez, Deputy Mayor \u2013 555-555-0100 \u2013 talvarez@sampleton.org</p>"""
    assert _found(_page(body, "Town Council")) == {
        "Jas Evanson": "Mayor", "Hal Hutton": "District 1 \u2013 Council Member", "Jim Bakerly": "District 2 - Council Member",
        "Tony Alvarez": "Deputy Mayor",
    }


def test_a_board_listed_by_district():
    body = "<h3>Sher Watkinson</h3><p>District 1</p><h3>Roy Vandermeer</h3><p>District 2</p><h3>Lee McDonnell</h3><p>District 3</p>"
    assert _found(_page(body, "Board of Supervisors")) == {"Sher Watkinson": "District 1", "Roy Vandermeer": "District 2",
                                                          "Lee McDonnell": "District 3"}


def test_an_officials_page_gives_elected_seats_not_staff():
    body = ("<p>Ann Leeds, Mayor</p><p>Tom Reedy, Trustee</p><p>Cal Woods, Trustee</p><p>Jane Clerkson, Clerk</p>"
            "<p>Rob Roads, Highway Superintendent</p>")
    assert set(_found(_page(body, "Elected Officials"))) == {"Ann Leeds", "Tom Reedy", "Cal Woods"}


def test_another_committees_chair_is_not_a_council_member():
    body = ("<p>Ann Leeds, President</p><p>Tom Reedy, Vice President</p><p>Cal Woods, Commissioner</p>"
            "<h3>Recreation Committee</h3><p>Pat Parkson, Chair</p>")
    assert "Pat Parkson" not in _found(_page(body, "Board of Commissioners"))


@pytest.mark.parametrize("label, followed", [("Elected Officials", True), ("Navigate to Town Board & Staff", True), ("Commissioners", True),
                                             ("Board of Supervisors (BOS)", True), ("Board of Elections", False), ("Library Board", False),
                                             ("Boards & Commissions", False), ("Town Council Meeting Minutes", False)])
def test_which_menu_links_are_followed(label, followed):
    html = f'<a href="/page">{label.replace("&", "&amp;")}</a>'
    assert bool(roster.council_links(html, "https://www.sampleton.org/")) is followed


def test_a_member_named_two_ways_is_one_person():
    body = ("<p>Ken Dohertson</p><p>District 1</p><p>Bill Truman</p><p>District 3</p><p>Joe Tisdale</p><p>District 5</p>"
            "<p>Joseph Tisdale</p><p>District 5 - Commissioner</p>")
    assert set(_found(_page(body, "County Commission"))) == {"Ken Dohertson", "Bill Truman", "Joseph Tisdale"}


def test_a_bare_president_on_a_general_officials_page_is_left_out():
    body = "<p>Ann Leeds, Mayor</p><p>Tom Reedy, Trustee</p><p>Cal Woods, Trustee</p><p>Nan Tipton, President</p>"
    assert "Nan Tipton" not in _found(_page(body, "Village Officials"))
