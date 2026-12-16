---
title: Officials from government directory pages
description: How we read officials and their official contacts from the officials and directory pages a government links to (#3052), by rules in code with no model per page, and the checks every value passes.
sidebar_label: Officials from directory pages
---

# Officials from government directory pages

Issue: [#3052](https://github.com/getcommunityone/open-navigator/issues/3052). The meeting-source survey saves the
links each government website gives to its officials and staff directory (`bronze.bronze_jurisdiction_page_link`,
kinds `officials` and `directory`, #3051). This feature reads those pages and adds the officials it finds to
`contact_official` through dbt.

**Owner, 2026-12-10:** rules in code do the extraction, and no model is called per page. Jev may later act only as a
yes/no gate on short text, checked against a hand-labelled sample of at least 100 pages, and each run needs the owner's
yes and a `--max-usd` cap. Jev never produces a value.

## The reader (built 2026-12-15)

`scrapers.officials.read_pages.page_people(html, source_url, jurisdiction_id, fetched_at)` returns rows for
`bronze.bronze_official_page_person`.

- **Extraction:** the existing rule set in `scrapers.discovery.contact_extract_from_html`. It covers schema.org
  `Person` markup, CivicPlus `Directory.aspx` hCards, CivicPlus council rosters and tables, Caboose layouts, and
  `mailto:` anchors next to a name. Its rows then pass through the same name clean-up and de-duplication.
  `extractor` is `cms:<rule>` (for example `cms:json_ld_person`).
- **Verbatim check:**
  - The name, title and office must appear as whole words in the page's visible text. Scripts, styles and templates
    are removed first, and "Ann Lee" doesn't count inside "Joann Leeds". A row whose name fails is dropped. A title or
    office that fails is left empty.
  - The email must be shown in that text or in a `mailto:` link.
  - The phone must be a whole number shown in the text or in a `tel:` link.
- **Official contacts only (AGENTS.md "Privacy and data ethics"):**
  - An email is kept only on a government domain (`.gov`, `.mil`, `.us`) or on the page's own site's domain
    (`is_official_email`). A free mail provider, a council member's business or a personal domain is dropped, even
    when the page lists it. The official's row stays without it.
  - Generic mailboxes (`info@`, `noreply@`) are not a person's contact and are dropped.
  - Department and office lines are left out, and so is a bare name left with no title, office, email or phone.
- **One row per name per page**, the primary key. When a page names someone twice, the row with more contact details
  wins.

### `bronze.bronze_official_page_person`

One row per page and person: `jurisdiction_id`, `source_url`, `full_name`, `title`, `office`, `email`, `phone`,
`extractor`, `fetched_at`. Primary key (`jurisdiction_id`, `source_url`, `full_name`). The DDL is
`read_pages.CREATE_TABLE_SQL`.

## Still to do

- The CLI `python -m scrapers.officials.read_pages [--states] [--limit] --apply`. It fetches the saved links under
  #3048 (robots.txt, per-host pacing, identifying as `open-navigator`, stopping at a 403, 429 or bot check), calls
  `page_people` and writes the table.
- A count of the most common page layouts the rules can't read, so the rules can be extended for them.
- The dbt path to `contact_official` (bronze to staging to intermediate), and the count of governments with at least
  one official before and after.
