"""Unit tests for #3376: Elementor flip-box (Bulloch), Elementor image-box + profile_url dedupe (Berrien),
and CivicPlus board-officer retention in scrapers.discovery.contacts_bundle (Banks).
"""

from __future__ import annotations

from scrapers.discovery.contact_extract_from_html import (
    dedupe_structured_contact_rows,
    extract_elementor_flip_box_contacts_from_html,
    extract_structured_contacts_from_html,
)
from scrapers.discovery.contacts_bundle import _is_probable_non_person_contact, build_contacts_bundle


def test_elementor_flip_box_extracts_commissioner_roster_and_email() -> None:
    html = """
    <div class="elementor-flip-box" tabindex="0">
      <div class="elementor-flip-box__layer elementor-flip-box__front">
        <h3 class="elementor-flip-box__layer__title">David Bennett</h3>
        <div class="elementor-flip-box__layer__description">Chairman</div>
      </div>
      <div class="elementor-flip-box__layer elementor-flip-box__back">
        <a class="elementor-flip-box__button" href="mailto:dbennett@bullochcounty.net">Email David</a>
      </div>
    </div>
    <div class="elementor-flip-box" tabindex="0">
      <div class="elementor-flip-box__layer elementor-flip-box__front">
        <h3 class="elementor-flip-box__layer__title">Ray Mosley</h3>
        <div class="elementor-flip-box__layer__description">District 1 Seat A</div>
      </div>
      <div class="elementor-flip-box__layer elementor-flip-box__back">
        <a class="elementor-flip-box__button" href="mailto:rmosley@bullochcounty.net">Email Ray</a>
      </div>
    </div>
    """
    rows = extract_elementor_flip_box_contacts_from_html(html, "https://bullochcounty.net/commissioners/")
    assert len(rows) == 2
    assert rows[0]["person_name"] == "David Bennett"
    assert rows[0]["title_or_role"] == "Chairman"
    assert rows[0]["email"] == "dbennett@bullochcounty.net"
    assert rows[1]["person_name"] == "Ray Mosley"
    assert rows[1]["email"] == "rmosley@bullochcounty.net"

    # Wired into extract_structured_contacts_from_html as well.
    full = extract_structured_contacts_from_html(html, "https://bullochcounty.net/commissioners/")
    emails = {r.get("email") for r in full}
    assert {"dbennett@bullochcounty.net", "rmosley@bullochcounty.net"} <= emails


def test_elementor_image_box_preserves_district_title_and_shared_page_profile_url() -> None:
    page_url = "https://berriencountygeorgia.com/commissioners/"
    html = """
    <div class="elementor-image-box-wrapper">
      <div class="elementor-image-box-content">
        <h3 class="elementor-image-box-title">John Nugent</h3>
        <p class="elementor-image-box-description">District 1</p>
      </div>
    </div>
    <div class="elementor-image-box-wrapper">
      <div class="elementor-image-box-content">
        <h3 class="elementor-image-box-title">Ronnie Gaskins</h3>
        <p class="elementor-image-box-description">District 2</p>
      </div>
    </div>
    """
    rows = extract_structured_contacts_from_html(html, page_url)
    # Simulate a staff row and both commissioners sharing source_page_url as profile_url.
    for r in rows:
        r["source_page_url"] = page_url
        r["profile_url"] = page_url
    rows.append(
        {
            "person_name": "Jenny Taylor",
            "title_or_role": "Accounts Payable",
            "email": "ap@berriencountyga.gov",
            "source_page_url": page_url,
            "profile_url": page_url,
            "extraction_method": "brochure_contact_card",
        }
    )
    deduped = dedupe_structured_contact_rows(rows)
    by_name = {r["person_name"]: r for r in deduped if r.get("person_name")}
    assert by_name["John Nugent"]["title_or_role"] == "District 1"
    assert by_name["Ronnie Gaskins"]["title_or_role"] == "District 2"
    assert by_name["Jenny Taylor"]["email"] == "ap@berriencountyga.gov"


def test_contacts_bundle_keeps_board_chairs_on_civicplus_hcard_pages() -> None:
    chair = {
        "person_name": "Taylor Griffith",
        "title_or_role": "Chairman",
        "email": "chairman@co.banks.ga.us",
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": "https://www.bankscountyga.org/1227/Board-of-Commissioners",
    }
    elec_chair = {
        "person_name": "Anne Moon",
        "title_or_role": "Chairperson",
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": "https://www.bankscountyga.org/1234/Board-of-Elections",
    }
    staff_noise = {
        "person_name": "Jane Doe",
        "title_or_role": "Administrative Assistant",
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": "https://www.bankscountyga.org/1227/Board-of-Commissioners",
    }
    assert _is_probable_non_person_contact(chair) is False
    assert _is_probable_non_person_contact(elec_chair) is False
    assert _is_probable_non_person_contact(staff_noise) is True

    bundle = build_contacts_bundle(
        jurisdiction_id="banks_13011",
        state="GA",
        homepage_url="https://www.bankscountyga.org",
        scraped_at="2026-12-15T00:00:00+00:00",
        scrape_batch_id="test",
        structured_contacts=[chair, elec_chair, staff_noise],
        contact_profile_images=[],
    )
    names = {r["person_name"] for r in bundle["contacts"]}
    assert names == {"Taylor Griffith", "Anne Moon"}
