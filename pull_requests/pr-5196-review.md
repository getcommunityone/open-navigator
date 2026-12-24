---
pr: 5196
branch: feat/5189-single-place-switcher-and-breadcrumbs
title: "feat(nav): make header the single place switcher, unify breadcrumbs, and wrap phone sub-tabs"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator (Claude Opus 5.5, independent reviewer of an Antigravity/Gemini PR); blocking findings fixed on the branch
verdict: approve-with-nits
---

# PR Review: feat(nav): make header the single place switcher, unify breadcrumbs, and wrap phone sub-tabs

## Summary
The PR (built by Gemini through Antigravity) set out to make the header the only place switcher, give every inner page
the same `Home › <Section>` breadcrumb, show the same Home headline count on phone and desktop, and wrap the phone
sub-tabs on town pages and Search instead of scrolling them sideways. As first pushed (`a1bd77ce1`), three of those
changes took away navigation readers need or broke an owner decision. **Target sitemap item C** calls for an inline town
finder in Home's headline, and the PR removed it. Town pages lost their state and county breadcrumb links. `/stories`
and `/search` lost the one-click widening from city to state that `web_app/CLAUDE.md` requires. The reviewer fixed all
three on the branch and kept the parts that do help readers: the `All U.S. ▾` label, the `Show all of <State>` button in
the picker, the wrapped phone tabs and the matching headline count. After the fix the verdict is approve-with-nits.

## Scope of Change
- Files changed: 22 outside the review file (Antigravity's commit), mostly `web_app/src`, plus 4 docs in `web_docs/docs`
- Areas touched: web_app / web_docs
- Commits:
  - `a1bd77ce1` feat(nav): make header the single place switcher, unify breadcrumbs, and wrap phone sub-tabs
  - `452e723be` docs(pr-5196): auto-write rubric review [skip review] (CI bot; this file replaces it)
  - reviewer fix commit: fix(nav): keep Home's inline town finder and place breadcrumbs (#5189)
- Range reviewed: `merge-base(origin/main)..452e723be`, then the fix on top

## CI Status (on `452e723be`, before the fix)
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types | pass |
| Backend Tests | skipped (no Python) |
| Trusted author | pass |
| PR conventions | pass |
| CodeQL (not required) | fail: 3 "incomplete multi-character sanitization" alerts on `crumbs.replace(/<[^>]+>/g, '')` in three test files. The fix removes all three. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The headline count comes from the real `pickCaption` facts. No constants were added.
- Personal data: clean. Nothing stored or logged. `Show all of <State>` saves a state-only location through the same `usePlacePick` path as any pick in the picker.
- Privacy and data ethics: clean.
- Nonprofit and neutral: clean. No new pages on legislation, candidates, worship or giving, and no loaded words.
- Destructive or bulky data changes: clean.

## Strengths
- `All U.S. ▾` names the national scope the reader is in, and it no longer repeats the pin and the "Your town" wording of the `Your Town` nav item.
- `Show all of <State>` in `LocationPickerDialog` widens from city to state from any page. It has a test.
- On phones, the town section tabs and the Search result-type tabs now wrap, so every tab is visible. Before, they were cut off mid-word.
- The headline count is the same on desktop and phone (AGENTS.md #5103). Count lines under the headline are still dropped when the headline already gives the count.
- The governed docs changed in the same PR.

## Findings
### 🔴 Blocking (Critical) — all fixed on the branch
1. **Home lost its inline town finder (target sitemap item C).** `HomeDataStories.tsx`, `HomeTopicStoryCard.tsx` and
   `HomeCandidateTopicCard.tsx` dropped `onPlaceApply` and `PlaceControl`, so the place in the headline became plain
   text. Item C (owner, 2026-12-23, #5104) says Home's first screen is a "compact one-line headline + inline town
   finder". Home has no other inline finder: `FindMyTown` is used only on `/your-town` and the 404 page (grep). The A–G
   items outrank the PR's "single switcher" goal. **Fix:** `onPlaceApply` and `PlaceControl` are back in all three
   cards. The PR's change that keeps the count in the desktop headline is kept. `HomeDataStories.test.tsx` now checks
   that the inline control is there.
2. **Town pages lost their state and county links.** `TownLayout.tsx` replaced `townCrumbs(place)` (`Alabama` →
   `/jurisdictions?state=AL`, `Tuscaloosa County` → the county's page) with `Home › Your Town`. The header switcher
   changes scope but never opens the county's page, and the dateline names the county only as plain text. That left no
   way up from a town to its county. **Fix:** the breadcrumb now reads `Home › Your Town › State › County › Town`, and
   on town sub-pages `… › Town (link) › <Section>`. It keeps the PR's `Your Town` section crumb, which links to
   `/your-town` like the nav item. `town.test.tsx` checks the state link and the county.
3. **`/stories` and `/search` lost one-click widening from city to state.** `web_app/CLAUDE.md` (mandatory) asks for
   a one-click control to widen from city to state to national. `top-navigation-decision.md` (#5177) puts that control
   in these breadcrumbs, and sitemap items A–G say nothing that changes it. After the PR, going from city to state took
   two clicks: open the picker, then `Show all of`. On Search it went through the Filters drawer. **Fix:**
   `DataStories.tsx`, `UnifiedSearch.tsx` and their tests were restored from `main` (the PR changed only the
   breadcrumbs in those files).

The docs (`top-navigation-decision.md`, `your-town-pages.md`, `guides/site-navigation.md`) were brought into line with
these fixes.

### 🟡 Should fix (Important, non-blocking)
- None left.

### 🔵 Nits / suggestions (Minor)
- `SearchResultTabsMobile.tsx`: phone tabs are `text-xs py-1`, about 24 px tall. That meets WCAG 2.5.8's 24 px minimum, but it is well under the 44 px used elsewhere (`Show all of` uses `min-h-[44px]`). Town tabs, at `py-1.5 text-[13px]`, are about 31 px tall.
- `withoutHeadlineCount` in `utils/storyCaption.ts` may now have no caller outside tests. Check it and remove it if so.
- On desktop, the headline count can repeat the map title's count ("89 meetings where data centers came up · Alabama"). The two always agree, so this is polish only.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/5189-…`, `Closes #5189`, and the issue has all four parts. The PR names Epic CORE / story CORE-4.2. |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Scope label matches filter | ✅ after fix | One-click widening from city to state is back on `/stories` and `/search`. `All U.S.` names the national scope. |
| Match evidence on filtered tiles | n/a | |
| Owner navigation decisions (sitemap A–G, top-navigation-decision) | ✅ after fix | Item C's inline town finder is back. A, B, D, E, F and G are untouched. |
| Docs | ✅ | Governed pages updated in the same PR. |
| Tests | ✅ | New tests for the picker's widen button and the Home headline. Breadcrumb and tab tests updated. |

## Test Coverage
Run locally in `~/projects/on-5189` after the fix:
- `npx vitest run src/components src/utils src/pages/town …`: 407 files, 3,352 tests passed. `npx vitest run src/pages src/hooks src/lib`: 101 files, 739 tests passed.
- `npx tsc --noEmit`: clean.
- `npx eslint` on the changed components: 0 errors (2 old react-refresh warnings in `HomeDataStories.tsx`).
- Documentation Build was left to CI (`AGENTS.md`: don't start the local docs site).

## Verdict
**approve-with-nits.** The three blocking findings were fixed on the branch. Merge once the required checks pass on the
fix commit.
