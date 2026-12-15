"""scrapers.officials.read_pages (#3052): one directory page to bronze_official_page_person rows, by rules in code.

Every page here is written for the test; no name, email or phone is a real person's.
"""

from __future__ import annotations

from datetime import datetime, timezone

from scrapers.officials import read_pages as rp

URL = "https://sampleton.gov/council"
JID = "sampleton_0100001"
AT = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)

PAGE = """<html><body><h1>City Council</h1>
<script type="application/ld+json">[
 {"@type":"Person","name":"Maria Lopez","jobTitle":"Mayor","email":"mlopez@sampleton.gov","telephone":"(205) 555-0101"},
 {"@type":"Person","name":"Tom Reed","jobTitle":"Council Member","email":"tomreed@gmail.com"},
 {"@type":"Person","name":"Ghost Person","jobTitle":"Council Member","email":"ghost@sampleton.gov"},
 {"@type":"Person","name":"Ann Wu","jobTitle":"Council Member","telephone":"(205) 555-0199"}
]</script>
<p>Mayor Maria Lopez, <a href="mailto:mlopez@sampleton.gov">mlopez@sampleton.gov</a>, (205) 555-0101</p>
<p>Council Member Tom Reed <a href="mailto:tomreed@gmail.com">Email Tom Reed</a></p>
<p>Council Member Ann Wu</p>
<p><a href="mailto:info@sampleton.gov">Jane Clerk</a></p>
</body></html>"""


def _rows(html: str = PAGE) -> dict[str, dict]:
    return {r["full_name"]: r for r in rp.page_people(html, URL, JID, AT)}


def test_rows_follow_the_bronze_contract():
    rows = rp.page_people(PAGE, URL, JID, AT)
    assert rows
    for r in rows:
        assert tuple(r) == rp.COLUMNS
        assert (
            r["jurisdiction_id"] == JID
            and r["source_url"] == URL
            and r["fetched_at"] == AT
        )
        assert r["extractor"].startswith("cms:")
    assert "PRIMARY KEY (jurisdiction_id, source_url, full_name)" in rp.CREATE_TABLE_SQL


def test_official_contact_is_kept_verbatim():
    maria = _rows()["Maria Lopez"]
    assert maria["title"] == "Mayor"
    assert maria["email"] == "mlopez@sampleton.gov"
    assert maria["phone"] == "(205) 555-0101"


def test_a_name_the_page_does_not_show_is_dropped():
    # Only in the page's markup, never in its visible text.
    assert "Ghost Person" not in _rows()


def test_personal_email_is_dropped_but_the_official_stays():
    tom = _rows()["Tom Reed"]
    assert tom["email"] is None
    assert tom["title"] == "Council Member"


def test_phone_not_on_the_page_is_dropped():
    # Ann Wu's phone is only in the markup; her title is on the page, so she stays without it.
    ann = _rows()["Ann Wu"]
    assert ann["phone"] is None
    assert ann["title"] == "Council Member"


def test_generic_mailbox_is_not_a_person_and_a_bare_name_is_dropped():
    assert "Jane Clerk" not in _rows()


def test_one_row_per_name_on_a_page():
    rows = rp.page_people(PAGE, URL, JID, AT)
    names = [r["full_name"] for r in rows]
    assert len(names) == len(set(names))


def test_personal_email_rule():
    assert rp.is_personal_email("someone@gmail.com")
    assert rp.is_personal_email("Someone@Yahoo.com")
    assert not rp.is_personal_email("clerk@sampleton.gov")
    assert not rp.is_personal_email("mayor@cityofsampleton.org")
    assert not rp.is_personal_email(None)


def test_empty_page_gives_no_rows():
    assert rp.page_people("", URL, JID, AT) == []


def test_names_titles_and_contacts_hidden_in_scripts_do_not_count():
    page = """<html><body><p>Council Member Bo Diaz</p>
    <script>var staff = {"name": "Cy Hidden", "email": "bo@sampleton.gov", "phone": "205-555-0177"};</script>
    <script type="application/ld+json">{"@type":"Person","name":"Bo Diaz","jobTitle":"Council Member",
      "email":"bo@sampleton.gov","telephone":"205-555-0177"}</script></body></html>"""
    rows = _rows(page)
    assert "Cy Hidden" not in rows
    assert rows["Bo Diaz"]["email"] is None
    assert rows["Bo Diaz"]["phone"] is None


def test_a_name_inside_a_longer_word_does_not_count():
    page = """<html><body><p>Mayor Joann Leeds</p>
    <script type="application/ld+json">{"@type":"Person","name":"Ann Lee","jobTitle":"Mayor"}</script></body></html>"""
    assert "Ann Lee" not in _rows(page)


def test_only_government_or_own_site_emails_are_kept():
    assert rp.is_official_email("clerk@sampleton.gov", URL)
    assert rp.is_official_email("clerk@ci.sampleton.al.us", URL)
    assert rp.is_official_email(
        "mayor@cityofsampleton.org", "https://www.cityofsampleton.org/council"
    )
    assert not rp.is_official_email(
        "mayor@reedlaw.com", "https://www.cityofsampleton.org/council"
    )
    assert not rp.is_official_email("someone@gmx.com", URL)
    assert not rp.is_official_email("someone@yahoo.co.uk", URL)
