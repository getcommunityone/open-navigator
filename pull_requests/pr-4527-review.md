---
pr: 4527
branch: feat/4379-own-agenda-pages
title: "feat(scrapers): record each government's own agendas page during the survey (#4379)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (independent review sub-agent, then fixes checked by the author agent)
head_sha: 66fc3c0ad9a18c8b6b3b4b16c3ac108804ed9d7d
verdict: approve-with-nits
---

# PR Review: feat(scrapers): record each government's own agendas page during the survey (#4379)

## Summary

The survey now saves a government's own agendas page as page-link kind `agenda_page`, from pages it already reads, and
`python -m scrapers.discovery.document_hosts` reports how many governments have one. No new requests, no writes in a
dry run, nothing served.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/page_links.py` (`agenda_page`, new kind)
- `packages/scrapers/src/scrapers/discovery/document_hosts.py` (`load_links(kind=…)`, `count_own_pages`)
- `packages/scrapers/tests/test_agenda_page_4379.py`, `test_document_hosts_4371.py`, `test_survey_meeting_sources.py`
- `web_docs/docs/development/data-center-meeting-sources.md`

## Rules checked

- Scraping: reads only pages the survey already fetches; identifies as open-navigator; no login or bot-check pass.
- No fabricated data: the docs' counts come from the dry run in `rebuild_logs/strict2-4379/` (290 governments,
  2026-12-18), scaled by type to warehouse counts (1,123 / 7,616 / 3,858 / 2,911), and are labelled rough.
- Privacy: page URLs and link text of government sites only.
- Data contract: new kind added to the CHECK text and kind sets in the tests.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important), all fixed in bbfabb639

1. One agenda file on a home page made the home page the "agendas page". Now one link is enough only on a page whose
   address says agendas or minutes; any other page needs two.
2. Calendar items, request forms on any page, templates and slogans ("Agenda for Success") counted. Now left out.
3. "Minutes" as time in a file name (`minutes-away.pdf`) counted. The time rule now applies to the address too.
4. `load_links` kind parameter order had no test. Added `test_load_links_asks_for_the_kind_first`.

Rerun after the fixes: 15 random pages of 198 checked by hand, all real agenda or minutes pages.

### 🔵 Nit (Minor)

- One borderline page (a "public notices and city ordinances" page that also lists minutes) still counts; acceptable for a
  count, worth watching when the reader for these files is built.

## Verdict

**approve-with-nits**. Tests: 183 passed; ruff clean on changed files.
