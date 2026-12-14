---
pr: 3568
branch: perf/3562-parallel-portals-and-dates
title: "perf(scrapers): read 16 meeting portals at once and date the meetings saved with none (#3562)"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: b824861cad69a97cc7944720df4b0c72f98d4da4
verdict: approve
---

# PR Review: perf(scrapers): read 16 meeting portals at once and date the meetings saved with none (#3562)

## Summary

Automated review (#648) for PR #3568 on `perf/3562-parallel-portals-and-dates`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/platforms/dates.py`
- `packages/scrapers/src/scrapers/platforms/granicus.py`
- `packages/scrapers/src/scrapers/platforms/http.py`
- `packages/scrapers/src/scrapers/platforms/public_portals.py`
- `packages/scrapers/src/scrapers/platforms/run.py`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/civicweb_meeting_schedule.html`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/escribe_listing.html`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/granicus_rss_undated.xml`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/granicus_view_publisher_undated.html`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/iqm2_calendar.html`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/listing_two_dates_one_block.html`
- `packages/scrapers/tests/fixtures/platforms/dates_3562/municode_meetings_listing.html`
- `packages/scrapers/tests/test_platforms_parallel_dates_3562.py`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `b824861cad69`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
