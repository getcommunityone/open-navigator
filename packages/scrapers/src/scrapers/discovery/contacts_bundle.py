"""Decide which extracted contact rows are people.

Ported from ``scripts/discovery/contacts_bundle.py`` so the board-page filter lives in
``packages/`` (#3376). The script module calls this function.
"""

from __future__ import annotations

import re
from typing import Any

from scrapers.discovery.contact_extract_from_html import (
    _looks_like_person_name_line,
    is_city_council_person_row,
    is_generic_mailbox_email,
)

_NON_PERSON_PROFILE_SINGLE_WORD_RE = re.compile(
    r"(?is)^(?:flag|flags|icon|icons|menu|logo|image|avatar|placeholder)$"
)
_NON_PERSON_NAME_RE = re.compile(
    r"(?is)^(?:end\s+latest\s+posts\s+section|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\s+\d{1,2},\s+\d{4}\s+read\s+more)\s*$"
)
_NON_PERSON_TITLE_RE = re.compile(
    r"(?is)^(?:.+\s+search\s+results?|"
    r"meetings\s+search\s+results?|minutes\s+search\s+results?|agenda\s+search\s+results?|"
    r"board\s+search\s+results?|council\s+search\s+results?|commission\s+search\s+results?)\s*$"
)
_UI_ACTION_PERSON_NAME_RE = re.compile(
    r"(?is)^(?:view\s+(?:meeting\s+)?minutes|live\s+video\s+streaming|click\s+here)\b",
)
# CivicPlus paints an office card ("Board of Commissioners") on the same
# directory widget as the people. The office card is not a person. A chair is.
_BOARD_OFFICE_NAME_RE = re.compile(
    r"(?i)^(board|commission|committee|department|office|staff)\b"
)
_OFFICIAL_ROLE_RE = re.compile(
    r"(?i)\b(chair(?:man|woman|person)?|commissioner|council(?:man|woman|member|or)?|"
    r"member|clerk|mayor|director|supervisor|trustee)\b"
)
_CIVICPLUS_BOARD_PAGE_BITS = (
    "/board",
    "/commission",
    "/beautification",
    "/library-board",
    "/personnel-board",
    "/planning",
    "/zoning",
    "/education",
    "/clinic",
    "/safety-board",
    "/housing",
    "/industrial",
)


def _civicplus_hcard_is_named_official(name: str, title: str, email: str) -> bool:
    """True for a person on a CivicPlus board widget, false for the office card."""
    if not _looks_like_person_name_line(name):
        return False
    if _BOARD_OFFICE_NAME_RE.match(name):
        return False
    if _OFFICIAL_ROLE_RE.search(title):
        return True
    return bool(email) and not is_generic_mailbox_email(email)


def is_probable_non_person_contact(row: dict[str, Any]) -> bool:
    """Return True for obvious search-result or UI artifact rows."""
    name = str(row.get("person_name") or "").strip()
    title = str(row.get("title_or_role") or "").strip()
    email = str(row.get("email") or "").strip()
    profile_url = str(row.get("profile_url") or "").strip()
    method = str(row.get("extraction_method") or "").strip().lower()
    raw = row.get("raw_row")
    raw_page = raw.get("page_url") if isinstance(raw, dict) else ""
    page = str(row.get("source_page_url") or raw_page or "").strip().lower()

    if method == "heading_section_plaintext" and _UI_ACTION_PERSON_NAME_RE.match(name):
        return True
    if method == "heading_section_plaintext" and name.lower() in {
        "mayor",
        "council",
        "councilmember",
        "commissioner",
        "chair",
        "phone",
        "email",
    }:
        return True
    if re.match(r"(?is)^please\s+call\b", name):
        return True
    if name.lower() in {"overview", "overview:", "contact", "contacts"}:
        return True
    if method == "civicplus_staff_directory_hcard":
        on_board_page = any(bit in page for bit in _CIVICPLUS_BOARD_PAGE_BITS)
        if on_board_page and not is_city_council_person_row(row):
            if not _civicplus_hcard_is_named_official(name, title, email):
                return True
    if re.match(r"^\d{1,6}\s+", name):
        return True
    if _NON_PERSON_PROFILE_SINGLE_WORD_RE.match(name):
        return True

    # Keep rows that have stronger person signals.
    if email or profile_url:
        if (
            email
            and not profile_url
            and not name
            and not title
            and not str(row.get("department") or "").strip()
        ):
            return True
        if (
            not name
            and not title
            and not str(row.get("department") or "").strip()
            and email
        ):
            if is_generic_mailbox_email(email):
                return True
        return False

    # Strong junk patterns observed on WordPress search pages.
    if _NON_PERSON_NAME_RE.match(name):
        return True
    if _NON_PERSON_TITLE_RE.match(title):
        return True

    # Heading plaintext from query-result pages is often a non-person snippet.
    if method == "heading_section_plaintext" and ("?s=" in page or "/search" in page):
        if not email and not profile_url:
            return True

    return False
