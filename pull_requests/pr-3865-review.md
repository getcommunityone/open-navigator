---
pr: 3865
branch: feat/3052-official-page-reader
title: "feat(scrapers): read officials from a directory page by rules in code"
author: claude (cloud worker 4, round 3)
reviewed_at: 2026-12-15
reviewer: claude (python-packages-specialist read-only pass, findings verified against the code)
verdict: approve
---

# PR Review: feat(scrapers): read officials from a directory page by rules in code

## Summary

Refs #3052, first slice. `scrapers.officials.read_pages.page_people` turns one officials or directory page into
`bronze_official_page_person` rows, using the existing extraction rules. Each value is checked against the page, and
only official contacts are kept. The PR includes tests and the governed page. It does no fetch, calls no model, and
makes no dbt or served change. It isn't an owner-only merge.

## Scans

- **Secrets:** none.
- **Fabricated data:** none. Every value is copied from the page, and a value the page doesn't show is dropped. The test
  pages are written for the tests.
- **Personal data:** the module exists to keep only officials' official contacts. Emails are kept only on government
  domains or the page's own site's domain, and generic mailboxes are dropped. Nothing is served yet. Bronze is where
  rows land, and `contact_official` (served) comes through dbt later.
- **Destructive changes:** none (`CREATE TABLE IF NOT EXISTS` DDL only, not run).

## Findings

The read-only pass found five should-fix items. All are fixed in this PR and tested:

1. "Visible text" included `<script>`/`<style>` text. The page is now parsed on its own tree with the script, style,
   noscript and template tags removed (`test_names_titles_and_contacts_hidden_in_scripts_do_not_count`).
2. Names and titles were bare substring matches. They now need whole words
   (`test_a_name_inside_a_longer_word_does_not_count`).
3. The email was a substring of the raw HTML, and the phone matched across concatenated digits. Now the email must be
   in the visible text or a `mailto:` link, and the phone must be a whole number in the text or a `tel:` link.
4. The consumer-domain list could never be complete. Emails are now kept only on `.gov`, `.mil` or `.us` domains, or on
   the page's own site's domain (`is_official_email`, tested with gmx, yahoo.co.uk and a law firm).
5. The private `_parse_html` was imported across modules, and it is a shared cached tree. The module now parses its own
   tree with BeautifulSoup.

### 🔴 Blocking
None.

### 🟡 Should fix
None remaining.

## Nits
- Fixed: the one-row-per-name key is now case- and space-insensitive.
- Not fixed: an extractor exception isn't caught per page. The batch CLI, the next slice, should log and skip a page
  that raises.

## Checks
- `pytest packages/scrapers/tests/test_official_page_reader_3052.py`: 12 passed.
- Ruff is clean.
