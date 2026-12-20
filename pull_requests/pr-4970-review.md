---
pr: 4970
branch: feat/4968-coming-up-date-pills
title: "feat(web_app): restyle Coming up list with date pills and card layout"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve
---

# PR Review: feat(web_app): restyle Coming up list with date pills and card layout

## Summary
Restyles `TownComingUpList` with compact UTC date pills (`aria-hidden="true"`), full screen-reader day/time text
(`sr-only`), a bordered card container, and pill-styled `Agenda` / `Meeting notice` source links. Titles remain plain
text with a separate labelled source link (#4912). Verified locally with `vitest` (9 passed) and `eslint` (exit 0).
Approve.

## Scope of Change
- Files changed: 2 (+66 / -23, excluding this review file)
- Areas touched: web_app (`TownComingUp.tsx`, `TownComingUp.test.tsx`)
- Commits:
  - 57fd9b3cd feat(web_app): restyle Coming up list with date pills and card layout

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | read before merge |
| Frontend Build (TypeScript + Vite) | read before merge |
| Backend Tests (Python) | read before merge |
| CodeQL | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Only renders meetings returned by the API.
- Personal data / privacy: clean.
- Nonprofit and neutral: clean. No advocacy, endorsements, or loaded language.
- Tiles and headlines open our own pages (#4912): clean. Titles are plain text; source links are separate and labelled.
- Destructive or bulky data changes: clean.

## Strengths
- Date pill parsing uses UTC (`Date.UTC` + `timeZone: 'UTC'`) so calendar dates never shift across time zones.
- Decorative pill is `aria-hidden="true"` while the full accessible day/time string stays in `sr-only`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #4968`; four parts |
| Conventional Commits | Yes | Proper scope and summary |
| No fabricated data | Yes | Scan clean |
| Nonprofit & neutral | Yes | Neutral labels, separate source link (#4912) |
| Tests | Yes | Added date pill assertions in `TownComingUp.test.tsx` |

## Test Coverage
`vitest run src/components/place/TownComingUp.test.tsx`: 9 passed.
`eslint src/components/place/TownComingUp.tsx src/components/place/TownComingUp.test.tsx`: exit 0.

## Verdict
approve. Merge when the required checks are green.
