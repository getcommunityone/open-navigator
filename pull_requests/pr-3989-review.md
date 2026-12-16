---
pr: 3989
branch: feat/2927-zip-split-question
title: "feat(web_app): ask which side of a split ZIP the resident lives on"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(web_app): ask which side of a split ZIP the resident lives on

## Summary
AddressLookup calls `GET /api/lookup/zip/{zip}` after the geocoder and asks one question per split layer, each choice with its real population share; a whole ZIP resolves without asking, and `available:false` or a failed call keeps today's geocoder flow unchanged. No share is invented and the ZIP is not stored or logged. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (web_app, web_docs)
- Commit: feat(web_app): ask which side of a split ZIP the resident lives on

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Shares come from the API; "<1%"/">99%" keep a real share from showing as 0% or 100%.
- Personal data / privacy: clean. The ZIP is used in the request only.
- Destructive data changes: none.

## Strengths
- The fallback path is the old code path, so nothing changes until the mart is published.
- Questions are asked only for split layers, matching the owner's 2026-12-09 rule.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- When the lookup resolves with no `place` row, the geocoder's city stays on the saved location; fine today, worth a test once the mart exists.
- AddressLookup's click-through has no DOM test (the app has no jsdom); the helpers and the question component are tested.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #2927 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | real shares only |
| UX simple first | Yes | one question per split layer |
| Privacy | Yes | ZIP not kept |
| Docs with the change | Yes | `zip-lookup-by-boundary.md` |

## Test Coverage
- `ZipSplitQuestions.test.tsx`: 5 pass (whole ZIP, partial-city, multi-city, available:false, client). `tsc --noEmit` and `npm run build` pass.

## Verdict
approve-with-nits. Merge once the required checks are green.
