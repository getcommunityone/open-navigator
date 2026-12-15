---
pr: 3718
branch: feat/1137-territory-pills
title: "feat(stories): territories and DC as pills under the story maps"
author: claude (cloud worker 8)
reviewed_at: 2026-12-15
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(stories): territories and DC as pills under the story maps

## Summary
Adds a row of pills (DC, PR, GU, VI, AS, MP) under the national story box map, coloured like one box of that place from
the same counts. A place with 0 meetings is muted and not clickable, and a click opens the place's story. A territory's
story says it has no map of its own. The reviewer found two Important issues: a blank swatch for the "not checked" hatch,
and a legend that could miss a pill-only colour. A few accessibility points came up too. All of these were fixed in the
last commit. Screenshots weren't taken: there are no real counts in this session. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 files changed, 293 insertions(+), 2 deletions(-)
- Areas touched: web_app, web_docs
- Commits:
  - 9cda4f7 fix(stories): hatch swatch, legend covers pill colours, pill accessibility
  - 1bab5a3 feat(stories): territories and DC as pills under the story maps
- Range reviewed: `474608704..9cda4f75b`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on 9cda4f75b |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Pill colours and counts come from the map's own `byState`/`stance`. A 0-meeting place gets no colour. Test geometry is test-only.
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- Reuses the box colouring (`colorOf` on a one-box band), so pills and boxes can't disagree.
- DC's pill goes through `onBox`, so it behaves exactly like a DC box (in-place drill on home, story elsewhere).
- Honest territory story: "No map of Puerto Rico is available yet" with its real count.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- ~~The "not checked" hatch (`url(#not-checked-hatch)`) used as a CSS background drew a blank swatch~~ (`TerritoryPills.tsx`). Fixed: `swatchBackground` paints it as CSS stripes in `NOT_CHECKED` colours. Tested.
- ~~The reads key was built only from box colours~~ (`StoryStatesMap.tsx`, `readsDrawnKey`). Fixed: `drawnFills` adds the colours of pills that have meetings, and the share key's plain row reads it too. Other keys are built from the data rows (`split`, `byState`), which already include the territories.
### 🔵 Nits / suggestions (Minor)
- ~~0-meeting pill: `aria-label` on a generic span, and "0 meetings" hidden on phones~~. Fixed: `role="img"`, text always visible.
- ~~Touch target about 20px~~. Fixed: `min-h-[28px]`.
- A territory pill on the home page opens the story rather than drilling in place, because there's no county map. Intended, and documented in the change note.
- No test renders a reads-mode map where only a territory has a colour; the legend fix was checked by reading the code.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/1137-...`, `Closes #1137`, four parts present |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Chart title and legend | Yes | Pills use the key's palette; the reads key includes pill colours |
| UX simple first / no colour without data | Yes | 0-meeting pill uncoloured |
| Docs | Yes | `web_docs/docs/guides/data-stories-changes/2026-12-15-1137-territory-pills.md` |
| Tests | Yes | `TerritoryPills.test.tsx` (9) |

## Test Coverage
- `npx tsc --noEmit` is clean. `vitest run src/components/home`: 41 files and 460 tests passed. The full suite before the fix commit: 2,854 passed.
- Not done: screenshots, which need the local stack with real counts.

## Verdict
approve-with-nits: merge once required CI is green.
