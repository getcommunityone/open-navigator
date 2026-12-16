---
pr: 3938
branch: feat/2327-place-photo-api
title: "feat(places): place photo route and header with its Commons credit"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, each point traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(places): place photo route and header with its Commons credit

## Summary
The PR adds `GET /api/jurisdiction/{id}/photo` and a `PlacePhotoHeader` component (one slice of #2327). The route
reads `place_photo`, answers `available: false` while the mart is missing, and serves a file only when its licence is
public domain, CC0, CC BY or CC BY-SA and it has a credit author and https links. The header draws the photo with
"via Wikimedia Commons" credit linked to the file page and licence deed, or a plain background with no photo. No image
is ever invented. Verdict **approve-with-nits**.

## Scope of Change
- Files changed: 7 (+~420 / -0)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - `398ded30` feat(places): place photo route and header with its Commons credit
- Range reviewed: `f9804fab..398ded30`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

Merge waits for all four to be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No fallback image or constant; the synthetic Commons row lives only in tests.
- Personal data: clean. A Commons author credit is the public attribution the licence requires.
- Destructive or bulky data changes: clean.

## Strengths
- Licence check repeated at the serving edge, so a mart mistake can't put an NC/ND image on the site.
- Credit line meets the CC attribution parts (author, licence with link, source).
- Plain-background empty state, matching the issue's "never a stock image".

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/main.py`: this and #3923 both add an include after `person_claims`; whichever merges second needs a one-line
  merge. Not a defect.
- `PlacePhotoHeader` isn't on a page yet; placement is the next slice (recorded in the doc's "Still to do").

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2327-…`, `Refs #2327` |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | null photo → plain background |
| dbt for transformations | ✅ | read-only serving query |
| Docs | ✅ | `data-sources/wikimedia-place-photos.md` updated |
| Telemetry and logging | ✅ | `place-photo` span; loguru |
| Tests | ✅ | 28 pytest + 4 vitest |

## Test Coverage
Local: `pytest tests/test_api_place_photo_2327.py` 28 passed; `vitest PlacePhotoHeader.test.tsx` 4 passed;
`tsc --noEmit` clean. Not run: a live query (no mart, no DB).

## Verdict
approve-with-nits. Merge once the four required checks are green.
