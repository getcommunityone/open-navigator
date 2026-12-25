---
pr: 5269
branch: feat/5266-health-care-topic-site
title: "feat(web_app): health care gets its own topic site, off by default"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: second reader (a separate session from the author), after the coordinator's first pass
verdict: approve-with-nits
---

# PR Review: feat(web_app): health care gets its own topic site, off by default

## Summary
A front page and menu for health care, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. No new data is served. The ZIP code stays in the page's memory only, never in the address, storage or analytics.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
None found in this PR's own change. Read here: the care pages (911 and advice lines, clinics, links, no medical advice).

Blockers found lower in the stack reach this branch by merge and are fixed there: main's one-scrollbar merge, and a site page's re-measure and scroll to top (pr-5256-review.md); pr-5261, pr-5263 and pr-5268 reviews.

### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.
- Tests for this PR's own change were not run by the second reader; CI runs them.

## Verdict
**approve-with-nits**.

The author's first review marked this PR "held for the owner". The second reader did not lift that hold: whoever merges
checks that the owner has asked for it.
