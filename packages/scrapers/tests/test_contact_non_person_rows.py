"""The contact extractor's last pass on person names (#1746): fix or drop rows whose name is not a person."""
from __future__ import annotations

import pytest
from scrapers.discovery.contact_extract_from_html import (
    _parse_html,
    clean_non_person_contact_rows,
    extract_civicplus_commission_member_list_contacts_from_html,
)


def _one(**row):
    out = clean_non_person_contact_rows([row])
    return out[0] if out else None


@pytest.mark.parametrize(
    "name",
    [
        "WEBSITE:",
        "FOR IMMEDIATE RELEASE:",
        "government-clipart-transparent-1.png",
        "Regular Monthly Meeting 10/08/2024",
        "Meetings",
        "Board Profile",
        "District 2: VACANT",
    ],
)
def test_a_label_file_name_or_meeting_title_is_dropped(name):
    assert _one(person_name=name, title_or_role="Commissioner") is None


def test_a_cleared_row_stays_as_an_office_contact_when_its_email_is_its_own():
    row = _one(person_name="Contact:", email="clerk@county.gov", title_or_role="County Clerk")
    assert row == {"person_name": None, "email": "clerk@county.gov", "title_or_role": "County Clerk"}


def test_a_cleared_row_is_dropped_when_another_row_has_its_email():
    rows = clean_non_person_contact_rows(
        [
            {"person_name": "Meetings", "email": "bill@example.org"},
            {"person_name": "Bill Cooper", "email": "bill@example.org"},
        ]
    )
    assert [r["person_name"] for r in rows] == ["Bill Cooper"]


def test_term_and_appointment_tails_are_cut_from_the_name():
    assert _one(person_name="Jessica Burton Term Expires: December 31, 2025")["person_name"] == "Jessica Burton"
    assert _one(person_name="Jim Litchford, Appointment of the Constitutional Officers")["person_name"] == "Jim Litchford"


def test_a_role_read_as_the_name_swaps_with_a_person_title():
    row = _one(person_name="Chairman", title_or_role="Taylor Griffith")
    assert (row["person_name"], row["title_or_role"]) == ("Taylor Griffith", "Chairman")


@pytest.mark.parametrize("title", ["Commissioner District 2", "Vice Chair", "Place 3", "At-Large Member"])
def test_a_role_is_not_swapped_with_another_role_or_seat(title):
    row = _one(person_name="Chairman", title_or_role=title)
    assert (row["person_name"], row["title_or_role"]) == ("Chairman", title)


@pytest.mark.parametrize("name", ["Taylor Griffith", "J.R. Smith", "Mary \"Teeny\" Allison", "Anne-Marie Moon"])
def test_real_names_are_kept(name):
    assert _one(person_name=name, title_or_role="Commissioner")["person_name"] == name


def test_the_shared_parse_is_one_tree_per_page():
    html = "<html><body><p>x</p></body></html>"
    assert _parse_html(html) is _parse_html(html)


def test_a_commissioner_heading_does_not_read_a_list_from_another_section():
    """Ben Hill County (#1746): a "Commissioner" heading, then another heading, then the meeting list."""
    html = """
    <div><h5>Commissioner</h5><p>Mike Dinnerman</p></div>
    <div><h3>Meetings</h3><ul><li>Regular Monthly Meeting</li><li>Adopt Hazard Mitigation Plan</li></ul></div>
    """
    assert extract_civicplus_commission_member_list_contacts_from_html(html, "https://example.gov/meetings/") == []


def test_a_members_heading_still_reads_its_own_list():
    html = """
    <h2>Members</h2><div><ul><li>Kevin Morris - District 1</li><li>Tommy Edwards - District 2</li></ul></div>
    """
    rows = extract_civicplus_commission_member_list_contacts_from_html(html, "https://example.gov/93/County-Commission")
    assert [r["person_name"] for r in rows] == ["Kevin Morris", "Tommy Edwards"]
