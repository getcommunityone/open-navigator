"""Officials and their official contacts from one government directory page, by rules in code (#3052).

The meeting-source survey saves each government's ``officials`` and ``directory`` page links
(``bronze.bronze_jurisdiction_page_link``, #3051). This module turns one such page's HTML into rows for
``bronze.bronze_official_page_person``. It calls no model and reads no other page: the extraction is the existing
rule set in :mod:`scrapers.discovery.contact_extract_from_html` (schema.org ``Person`` markup, CivicPlus
``Directory.aspx`` hCards, CivicPlus council rosters and tables, ``mailto:`` anchors next to a name, ...), and
every value it keeps is copied from the page.

What a row must pass (AGENTS.md "Privacy and data ethics"; owner, 2026-12-10: rules in code, no model per page):

* **Verbatim.** The name must appear in the page's visible text, the email in the page, and the phone's digits in
  the page's text. A value not found on the page is dropped (a row with no name is dropped whole).
* **Official contacts only.** An email at a free consumer mail provider (Gmail, Yahoo, Outlook.com, ...) is treated
  as personal and dropped, even when a page lists it; the person's row stays, with no email. Generic mailboxes
  (``info@``, ``noreply@``) are not a person's contact and are dropped too.
* **People in their role only.** A row the rules can't tie to a person (a department or office line) is left out,
  and so is a bare name left with no title, office, email or phone: this table is officials and staff by name.

Fetching the pages (robots.txt and per-host pacing, #3048) and the dbt path to ``contact_official`` are the next
slices; see ``web_docs/docs/development/official-directory-pages.md``.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from scrapers.discovery.contact_extract_from_html import (
    _parse_html,
    clean_non_person_contact_rows,
    dedupe_structured_contact_rows,
    extract_structured_contacts_from_html,
    is_generic_mailbox_email,
    normalize_structured_contact_row,
)

TABLE = "bronze.bronze_official_page_person"

#: The contract in #3052. Primary key (jurisdiction_id, source_url, full_name).
COLUMNS = (
    "jurisdiction_id",
    "source_url",
    "full_name",
    "title",
    "office",
    "email",
    "phone",
    "extractor",
    "fetched_at",
)

CREATE_TABLE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    jurisdiction_id text NOT NULL,
    source_url      text NOT NULL,
    full_name       text NOT NULL,
    title           text,
    office          text,
    email           text,
    phone           text,
    extractor       text NOT NULL,
    fetched_at      timestamptz NOT NULL,
    CONSTRAINT bronze_official_page_person_pkey PRIMARY KEY (jurisdiction_id, source_url, full_name)
)
"""

#: Consumer mail providers. An address there is a person's own, not an office's, so it is never kept.
FREE_MAIL_DOMAINS = frozenset(
    {
        "aol.com",
        "att.net",
        "bellsouth.net",
        "charter.net",
        "comcast.net",
        "cox.net",
        "earthlink.net",
        "gmail.com",
        "googlemail.com",
        "hotmail.com",
        "icloud.com",
        "live.com",
        "mac.com",
        "me.com",
        "msn.com",
        "outlook.com",
        "protonmail.com",
        "proton.me",
        "sbcglobal.net",
        "verizon.net",
        "windstream.net",
        "yahoo.com",
        "ymail.com",
    }
)

_SPACE = re.compile(r"\s+")
_DIGITS = re.compile(r"\D+")


def _squash(text: str) -> str:
    return _SPACE.sub(" ", text or "").strip().lower()


def is_personal_email(email: str | None) -> bool:
    """True for an address at a free consumer mail provider (``jane@gmail.com``)."""
    em = (email or "").strip().lower()
    if "@" not in em:
        return False
    return em.rsplit("@", 1)[1] in FREE_MAIL_DOMAINS


def _clean(value: Any) -> str | None:
    s = _SPACE.sub(" ", str(value or "")).strip()
    return s or None


def page_people(
    html: str,
    source_url: str,
    jurisdiction_id: str,
    fetched_at: datetime,
    *,
    max_rows: int = 200,
) -> list[dict[str, Any]]:
    """Rows for ``bronze_official_page_person`` from one page, each value checked against the page."""
    soup = _parse_html(html or "")
    page_text = _squash(soup.get_text(" "))
    page_html = (html or "").lower()
    page_digits = _DIGITS.sub("", page_text)

    raw = extract_structured_contacts_from_html(
        html or "", source_url, max_rows=max_rows
    )
    raw = [normalize_structured_contact_row(dict(r)) for r in raw]
    raw = dedupe_structured_contact_rows(clean_non_person_contact_rows(raw))

    out: dict[str, dict[str, Any]] = {}
    for r in raw:
        if str(r.get("contact_scope") or "").strip().lower() == "department":
            continue
        name = _clean(r.get("person_name"))
        if not name or _squash(name) not in page_text:
            continue

        email = _clean(r.get("email"))
        if email:
            email = email.lower()
            if (
                email not in page_html
                or is_personal_email(email)
                or is_generic_mailbox_email(email)
            ):
                email = None

        phone = _clean(r.get("phone"))
        if phone:
            digits = _DIGITS.sub("", phone)
            if len(digits) < 10 or digits[-10:] not in page_digits:
                phone = None

        title = _clean(r.get("title_or_role"))
        office = _clean(r.get("department"))
        method = _clean(r.get("extraction_method")) or "rules"
        row = {
            "jurisdiction_id": jurisdiction_id,
            "source_url": source_url,
            "full_name": name,
            "title": title if title and _squash(title) in page_text else None,
            "office": office if office and _squash(office) in page_text else None,
            "email": email,
            "phone": phone,
            "extractor": f"cms:{method}",
            "fetched_at": fetched_at,
        }
        if not _filled(row):
            # A bare name with no title, office, email or phone left says nothing about a role.
            continue
        prior = out.get(name)
        # One row per name on a page (the primary key): keep the one that carries more contact details.
        if prior is None or _filled(row) > _filled(prior):
            out[name] = row
    return list(out.values())


def _filled(row: dict[str, Any]) -> int:
    return sum(1 for k in ("title", "office", "email", "phone") if row.get(k))
