"""Officials and their official contacts from one government directory page, by rules in code (#3052).

The meeting-source survey saves each government's ``officials`` and ``directory`` page links
(``bronze.bronze_jurisdiction_page_link``, #3051). This module turns one such page's HTML into rows for
``bronze.bronze_official_page_person``. It calls no model and reads no other page: the extraction is the existing
rule set in :mod:`scrapers.discovery.contact_extract_from_html` (schema.org ``Person`` markup, CivicPlus
``Directory.aspx`` hCards, CivicPlus council rosters and tables, ``mailto:`` anchors next to a name, ...), and
every value it keeps is copied from the page.

What a row must pass (AGENTS.md "Privacy and data ethics"; owner, 2026-12-10: rules in code, no model per page):

* **Verbatim.** The name, title and office must appear as whole words in the page's visible text (scripts, styles
  and templates removed); the email must be shown in that text or in a ``mailto:`` link; the phone must be a whole
  number shown in the text or in a ``tel:`` link. A value not found on the page is dropped (a row with no name is dropped whole).
* **Official contacts only.** An email is kept only on a government domain (``.gov``, ``.mil``, ``.us``) or on the
  page's own site's domain. Anything else (Gmail, Yahoo, a business or personal domain) is dropped, even when the
  page lists it; the person's row stays, with no email. Generic mailboxes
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
from urllib.parse import unquote, urlparse

from bs4 import BeautifulSoup

from scrapers.discovery.contact_extract_from_html import (
    clean_non_person_contact_rows,
    dedupe_structured_contact_rows,
    extract_structured_contacts_from_html,
    is_generic_mailbox_email,
    normalize_structured_contact_row,
)
from scrapers.officials.roster import governing_body_members

TABLE = "bronze.bronze_official_page_person"

#: Rows read by :mod:`scrapers.officials.roster`: members of the governing body itself. Only these are served.
ROSTER_EXTRACTOR = "cms:governing_body_roster"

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


#: Tags whose text a reader never sees.
_HIDDEN_TAGS = ("script", "style", "noscript", "template")
_EMAIL = re.compile(
    r"[a-z0-9][a-z0-9._%+-]{0,63}@[a-z0-9][a-z0-9.-]{0,253}\.[a-z]{2,63}", re.IGNORECASE
)
_PHONE = re.compile(r"(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s/]?\d{3}[-.\s/]?\d{4}(?!\d)")
#: Top-level domains reserved for US governments.
_GOV_SUFFIXES = (".gov", ".mil", ".us")


def _registrable(host: str) -> str:
    """The last two labels of a host (``www.cityofsampleton.org`` -> ``cityofsampleton.org``)."""
    parts = [p for p in (host or "").lower().strip(".").split(".") if p]
    return ".".join(parts[-2:])


def is_official_email(email: str | None, source_url: str) -> bool:
    """True for an address on a government domain (.gov, .mil, .us) or on the page's own site's domain.

    Anything else (a free mail provider, a council member's business, a personal domain) is not kept: the issue asks
    for official contact details only, and a fixed list of consumer providers can never be complete.
    """
    em = (email or "").strip().lower()
    if "@" not in em or is_personal_email(em):
        return False
    domain = em.rsplit("@", 1)[1]
    if domain.endswith(_GOV_SUFFIXES):
        return True
    site = _registrable(urlparse(source_url).hostname or "")
    return bool(site) and _registrable(domain) == site


def _visible(html: str) -> tuple[str, BeautifulSoup]:
    """The page's visible text (scripts, styles and templates removed), on a tree of its own."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup.find_all(_HIDDEN_TAGS):
        tag.decompose()
    return _squash(soup.get_text(" ")), soup


def _shown(value: str, page_text: str) -> bool:
    """True when ``value`` appears in the visible text as whole words ("Ann Lee" is not in "Joann Leeds")."""
    v = _squash(value)
    return (
        bool(v)
        and re.search(r"(?<!\w)" + re.escape(v) + r"(?!\w)", page_text) is not None
    )


def _page_emails(page_text: str, soup: BeautifulSoup) -> set[str]:
    """Addresses a reader can see or click: in the visible text, or in a ``mailto:`` link."""
    found = {m.group(0).lower() for m in _EMAIL.finditer(page_text)}
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.lower().startswith("mailto:"):
            addr = unquote(href[7:]).split("?", 1)[0].split(",", 1)[0].strip().lower()
            if addr:
                found.add(addr)
    return found


def _ten(digits: str) -> str | None:
    d = _DIGITS.sub("", digits)
    if len(d) == 11 and d.startswith("1"):
        d = d[1:]
    return d if len(d) == 10 else None


def _page_phones(page_text: str, soup: BeautifulSoup) -> set[str]:
    """Whole phone numbers shown in the visible text or in a ``tel:`` link, as ten digits."""
    found = {t for m in _PHONE.finditer(page_text) if (t := _ten(m.group(0)))}
    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.lower().startswith("tel:") and (t := _ten(unquote(href[4:]))):
            found.add(t)
    return found


def page_people(
    html: str,
    source_url: str,
    jurisdiction_id: str,
    fetched_at: datetime,
    *,
    max_rows: int = 200,
) -> list[dict[str, Any]]:
    """Rows for ``bronze_official_page_person`` from one page, each value checked against the page."""
    page_text, soup = _visible(html)
    emails = _page_emails(page_text, soup)
    phones = _page_phones(page_text, soup)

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
        if not name or ":" in name or not _shown(name, page_text):
            continue  # "Left to Right: ..." is a photo caption, not a person

        email = _clean(r.get("email"))
        if email:
            email = email.lower()
            if (
                email not in emails
                or not is_official_email(email, source_url)
                or is_generic_mailbox_email(email)
            ):
                email = None

        phone = _clean(r.get("phone"))
        if phone and _ten(phone) not in phones:
            phone = None

        title = _clean(r.get("title_or_role"))
        office = _clean(r.get("department"))
        method = _clean(r.get("extraction_method")) or "rules"
        row = {
            "jurisdiction_id": jurisdiction_id,
            "source_url": source_url,
            "full_name": name,
            "title": title if title and _shown(title, page_text) else None,
            "office": office if office and _shown(office, page_text) else None,
            "email": email,
            "phone": phone,
            "extractor": f"cms:{method}",
            "fetched_at": fetched_at,
        }
        if not _filled(row):
            # A bare name with no title, office, email or phone left says nothing about a role.
            continue
        key = _squash(name)
        prior = out.get(key)
        # One row per name on a page (the primary key): keep the one that carries more contact details.
        if prior is None or _filled(row) > _filled(prior):
            out[key] = row

    # The governing body's own members: the seat next to the name beats whatever the general rules made of the page.
    for m in governing_body_members(html):
        # "Councilor, District 1" joins two lines of the page, so each part is looked for on its own.
        if not (_shown(m.name, page_text) and all(_shown(part, page_text) for part in m.title.split(", "))):
            continue
        email = m.email if m.email in emails and is_official_email(m.email, source_url) else None
        out[_squash(m.name)] = {
            "jurisdiction_id": jurisdiction_id,
            "source_url": source_url,
            "full_name": m.name,
            "title": m.title,
            "office": m.body,
            "email": None if is_generic_mailbox_email(email) else email,
            "phone": None,
            "extractor": ROSTER_EXTRACTOR,
            "fetched_at": fetched_at,
        }
    return list(out.values())


def _filled(row: dict[str, Any]) -> int:
    return sum(1 for k in ("title", "office", "email", "phone") if row.get(k))


if __name__ == "__main__":
    from scrapers.officials.crawl import main

    raise SystemExit(main())
