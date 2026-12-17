---
pr: 4128
issue: 4126
branch: feat/4126-screenshot-change-report
title: "feat(web_app): screenshot change report for the home page, a state and a town"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: claude (self-review)
verdict: approve-with-nits
---

# PR Review: screenshot change report

Closes #4126. Adds one developer tool (`web_app/e2e/ux-change-report.mjs`) and a docs section. It isn't on any served code path.

## Done when
- The three views, on desktop and phone, against any base URL: ✅
- Timestamped run folders, each compared with the previous run: ✅
- Red boxes, share of the screen changed, and words added and removed in `report.html` and `latest.html`: ✅ (checked by hand on three runs)
- Failed views flagged at the top: ✅ (the map-error, loading and page-error checks)
- `--state` and `--city`, defaulting to AL and Tuscaloosa: ✅
- No new npm dependency: ✅ (the comparison uses the browser canvas)
- Docs in `home-ux-grading-cycle.md`: ✅

## Rubric
- 🔴 Blocking: none. It only reads pages the owner's own site serves, with no scraping of third parties, no personal data and no fabricated figures.
- 🟡 Should fix: none.

## Nits
- No automated test, the same as the other `e2e/*.mjs` checks; it was proven by manual runs.
- It was tested against the public site only, because the local and dev sites can't be reached from a cloud session.
- `export const VIEWS` in a script with top-level side effects is harmless but unused.
