---
pr: 2099
branch: fix/2085-caption-all-side-wording
title: "fix(stories): name both public and officials in side=all captions"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve
---

# PR Review: fix(stories): name both public and officials in side=all captions

## Summary

PR #2099 fixes #2085 by adding `isAllSides(facts)` (`facts?.side === 'all' && facts.reading !== 'v1'`) and `positionsMajorityClause(...)` in `web_app/src/utils/storyCaption.ts` and updating caption basis lines, subheads, `TopicStory` Positions headlines/context, `TopicPositionsBreakdown`, tests, and `web_docs/docs/development/story-captions.md` so v4 `side=all` captions name both the public and officials instead of attributing combined counts to the public alone. `side=public`, `side=council`, and v1 topics remain unchanged as specified in #2085.

Both Blocking defects, both Should-fix items, and Nit #1 from the initial rubric review were fixed and verified with unit + SSR render tests, and sibling out-of-scope surfaces were logged as follow-up `action-item` #2103. Verdict: **approve**.

## Scope of Change
- Files changed: 6 (`storyCaption.ts`, `TopicStory.tsx`, `TopicPositionsBreakdown.tsx`, `storyCaptionPosition.test.ts`, `TopicPositionsBreakdown.allSides.test.tsx`, `story-captions.md`, plus `pull_requests/pr-2099-review.md`)
- Areas touched: `web_app`, `web_docs`
- Commits:
  - `2dccca66` `fix(stories): name both public and officials in side=all captions`
  - follow-up fix commit resolving both Blocking defects, both Should-fix items, Nit #1, and committing verified review (`[skip review]`)

## CI Status
All 7 required CI checks passed on `2dccca66`; re-running full CI on the final fix commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean.
- **Personal data & privacy/data ethics (#1080):** clean.
- **Destructive or bulky data changes:** clean.

## Findings

### 🔴 Blocking (Critical — both resolved)
1. **`web_app/src/utils/storyCaption.ts` (`positionBasis` with `GENERIC_POSITIONS`):** Special-cased `words === GENERIC_POSITIONS && allSides` to emit `'against'` / `'for'` instead of `'public mostly opposed'` / `'public mostly supported'`; pinned by a regression test calling `pickCaption('homelessness', f, nat)` without `questionPositions`.
2. **`web_app/src/pages/TopicStory.tsx` (`positionsMajorityClause`):** Extracted `positionsMajorityClause(verb, topic, allSides)` in `storyCaption.ts` so plural `"the public and officials"` renders `"were mostly against ..."` / `"mostly favored ..."` instead of `"mostly was against ..."`, while keeping singular `"the public mostly was ..."` unchanged for `allSides = false`; pinned by unit tests.

### 🟡 Should fix (Important, non-blocking — both resolved)
1. **`web_app/src/components/stance/TopicPositionsBreakdown.tsx`:** Added `ALL_SIDES_SPLIT_NOTE` and mapped `GENERIC_POSITIONS` bar labels to `'Mostly opposed'` / `'Mostly supported'` + `'Neither took a side'` when `allSides={true}`.
2. **Test coverage:** Added tests covering `GENERIC_POSITIONS` + `side=all`, `belowStanceMinimum` (`readingLine`), legacy `sentiment`, `positionsMajorityClause`, and SSR rendering of `TopicPositionsBreakdown` (`TopicPositionsBreakdown.allSides.test.tsx`).

### 🔵 Nits / suggestions (Minor — resolved / logged)
1. **`widerSentiment` (`storyCaption.ts`):** Aligned `own`, `opposedBasis`, and `allSides: true` defensively.
2. **Follow-up logged:** Filed `action-item` #2103 for sibling `side=council` caption wording and `heroPoints` / `strongVerbNote` `side=all` wording.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/2085-caption-all-side-wording`, `Closes #2085`, follow-up #2103 filed as `action-item`. |
| Conventional Commits | Pass | Conventional commits with `Co-authored-by` trailer. |
| No fabricated data | Pass | Clean scan. |
| Scope label matches filter | Pass | Words and counts agree across `storyCaption.ts` (including `GENERIC_POSITIONS`), `TopicStory.tsx`, and `TopicPositionsBreakdown.tsx`. |
| Docs | Pass | `web_docs/docs/development/story-captions.md` updated in same PR. |
| Tests | Pass | 98 vitest tests across 5 suites + `tsc --noEmit` pass. |

## Verdict
**approve** — All #2085 requirements and every review finding are cleanly resolved and verified. Ready to squash-merge once CI is green on the final commit.
