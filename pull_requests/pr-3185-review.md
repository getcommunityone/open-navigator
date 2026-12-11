---
pr: 3185
branch: feat/3179-home-card-higher-sides-kpi
title: "feat(home): meeting card higher in the left column, and a for/against count row that follows the scope (#3179)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: read-only reviewer subagent (frontend-specialist, Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: feat(home): meeting card higher in the left column, and a for/against count row that follows the scope (#3179)

## Summary
The PR moves the home page's hover meeting card higher in the left column, keeps its foot inside the screen, drops the
empty "No video" box, and adds a sides row under the meeting counts. The row gives meetings where the public spoke for,
against or both ways on the question shown, for the national totals, a hovered state, the drilled state or a hovered
county.

It works. The screenshots at 1280x600, 1280x800 and 1440x900 show every card ending inside the viewport. The row's
counts match the line over the map: national and Alabama 1 / 2 / 2, Jefferson County 1 / 1 / 1. California and Autauga
County show "—" with no swatches, and All questions shows no row.

The reviewer found one real regression: a stray `}` in the HomeV9 style sheet that swallowed the `max-width: 860px`
block. It was fixed on the branch with a test that fails on the old sheet. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 20 (+478 / -43, excluding screenshots and this review), plus 18 PNGs in `pull_requests/assets/pr-3179/` (LFS)
- Areas touched: web_app / web_docs
- Commits:
  - aa0ce02c2 feat(home): meeting card higher in the left column, and a for/against count row that follows the scope (#3179)
  - a61b18c8e fix(home): drop a stray brace that swallowed the narrow-screen block; the card scrolls rather than clips (#3179)
  - plus the review bot's commit f325de2c6 and its merge
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at writing (read again before merge) |
| Documentation Build | pass |
| Backend Tests | pending at writing (no Python changed) |
| API Types | pending at writing (no API changed) |
| PR conventions | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (frontend and docs only, no keys or URLs with credentials).
- Fabricated data: clean. Every number the row shows comes from `/api/topics/{topic}/question-readings`. A place with no
  meeting read shows "—" (null), never 0. Under All questions, or while loading, there is no row. Test stand-ins stay in
  the tests.
- Personal data: clean. Nothing new is stored or logged. The card still shows speakers as before ("First L.").
- Destructive or bulky data changes: none. The 3.2 MB of screenshots are in LFS, as earlier PRs did.

## Strengths
- One source for the counts: `sidesKpi` and `nationalSidesKpi` read the same answer as `readsHeadline` and
  `readsAreaLine`, and a test pins the national totals against the headline's words.
- Colours come from `readingColor`, so a restrict question draws "for" red, as the map does. A test checks it.
- Nothing from #2630 is removed: the numbers card and every KPI row stay, and the card stays under them. The lead
  sentence is folded behind "How we counted" (`foldLead`), not dropped, and only on a wide screen.
- The empty video box is gone (AGENTS.md "No colour without data").

## Findings
### 🔴 Blocking (Critical)
- None open.
- Fixed in a61b18c8e: `web_app/src/pages/HomeV9.tsx` had a second `}` after the new short-screen block. That made the
  browser drop the `@media (max-width: 860px)` block that followed. Verified by reading the sheet. The new test
  `cardRoom.test.ts` (brace balance) fails on aa0ce02c2 and passes now. A 820x1000 screenshot shows the single-column
  layout again.

### 🟡 Should fix (Important, non-blocking)
- None.

### 🔵 Nits / suggestions (Minor)
- Fixed: `useCardRoom` watched only the blocks present when it mounted. It now also re-observes blocks added later
  (MutationObserver on the column).
- Fixed: on a very short screen the video and its details could be taller than the room, and the card clipped them. The
  capped card now scrolls (`overflow-y: auto`).
- Open, accepted: the national row takes `restrict` from the question in `useQuestionReads`, and the drilled row takes
  it from `positionReading.proposition` in `HomeShapeMap`. Both come from the same `question` (the hook sets
  `proposition: comparable ? question : null`), so they agree today.
- Open, accepted: no component test checks that `HomeShapeMap` passes the hovered county's row. The helper is
  unit-tested, and the Jefferson County screenshot shows it working.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `feat/3179-…`; `Closes #3179`; the issue has all four parts |
| Conventional Commits | yes | both commits, with the co-author trailer |
| No fabricated data | yes | see scans |
| New Python in `packages/` | n/a | no Python |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | yes | the row names the place its counts are for (the states read, the hovered state or county) |
| Match evidence on filtered tiles | n/a | |
| Docs | yes | `map-colour-rule.md` (sides row) and `site-look-and-navigation.md` (decision #3179) |
| Telemetry and logging | n/a | |
| Tests | yes | `SidesKpiRow.test.tsx`, sides tests in `questionReads.test.ts`, `BasisLine` foldLead, QuoteCard no-video, `cardRoom.test.ts` |
| Shared libraries | n/a | no `packages/` change |

## Test Coverage
Tested: the row's scope switching (national totals, hovered state, drilled state, hovered county), the "—" state and the
no-row state (All questions, unavailable, loading), counts equal to the headline, restrict colours, and no swatches
without data. Also `BasisLine` foldLead with hideLead precedence, the no-video card, the `cardRoom` floor and the
style sheet's brace balance.

Run locally: `npx tsc --noEmit` is clean. vitest over `src/components/home`, `src/components/stance` and `src/hooks`:
779/779. Playwright screenshots of the worktree build at three desktop sizes, a phone (390x844) and 820x1000. Not run
locally: the full repo vitest (CI's Frontend Build covers the build).

## Verdict
approve-with-nits. The one blocking regression is fixed and has a test. Merge when the required checks are green on the
head commit.
