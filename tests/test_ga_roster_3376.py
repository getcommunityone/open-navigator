"""Roster rows #3376 lost: photo captions, flip boxes, and a CivicPlus board chair."""

from scrapers.discovery.contact_extract_from_html import (
    extract_structured_contacts_from_html,
)
from scrapers.discovery.contacts_bundle import is_probable_non_person_contact


def test_elementor_image_box_keeps_district_as_the_role() -> None:
    html = """
    <div class="elementor-image-box-wrapper">
      <div class="elementor-image-box-content">
        <h3 class="elementor-image-box-title">John Nugent</h3>
        <p class="elementor-image-box-description">District 1</p>
      </div>
    </div>
    """
    rows = extract_structured_contacts_from_html(
        html, "https://berriencountygeorgia.com/commissioners/"
    )
    john = next(r for r in rows if r.get("person_name") == "John Nugent")
    assert str(john.get("title_or_role") or "").lower() == "district 1"


def test_elementor_flip_box_pairs_the_name_with_the_mailto() -> None:
    html = """
    <div class="elementor-flip-box">
      <div class="elementor-flip-box__front">
        <h3 class="elementor-flip-box__layer__title">David Bennett</h3>
        <div class="elementor-flip-box__layer__description">Chairman</div>
      </div>
      <div class="elementor-flip-box__back">
        <a href="mailto:dbennett@bullochcounty.net">Email David</a>
      </div>
    </div>
    <div class="elementor-flip-box">
      <div class="elementor-flip-box__front">
        <h3 class="elementor-flip-box__layer__title">Nick Newkirk</h3>
        <div class="elementor-flip-box__layer__description">District 2</div>
      </div>
      <div class="elementor-flip-box__back">
        <a href="mailto:%20nnewkirk@bullochcounty.net">Email Nick</a>
      </div>
    </div>
    """
    url = "https://bullochcounty.net/commissioners/"
    rows = extract_structured_contacts_from_html(html, url)
    by_email = {str(r.get("email") or ""): r for r in rows}
    assert by_email["dbennett@bullochcounty.net"]["person_name"] == "David Bennett"
    assert by_email["dbennett@bullochcounty.net"]["title_or_role"] == "Chairman"
    assert by_email["nnewkirk@bullochcounty.net"]["person_name"] == "Nick Newkirk"


def test_civicplus_board_page_keeps_a_chair_and_drops_the_office_card() -> None:
    page = "https://www.bankscountyga.org/1227/Board-of-Commissioners"
    chair = {
        "person_name": "Taylor Griffith",
        "title_or_role": "Chairman",
        "email": "chairman@co.banks.ga.us",
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": page,
    }
    office = {
        "person_name": "Board of Commissioners",
        "title_or_role": None,
        "email": None,
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": page,
    }
    elections = {
        "person_name": "Anne Moon",
        "title_or_role": "Chairperson",
        "email": None,
        "extraction_method": "civicplus_staff_directory_hcard",
        "source_page_url": "https://www.bankscountyga.org/1302/Board-of-Elections",
    }
    assert is_probable_non_person_contact(chair) is False
    assert is_probable_non_person_contact(elections) is False
    assert is_probable_non_person_contact(office) is True
