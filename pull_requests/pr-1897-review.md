---
pr: 1897
issue: 1220
branch: fix/1220-one-story-order
title: "fix(stories): Next story follows the home strip and /stories order"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: coordinator (Claude Opus 5.5, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(stories): Next story follows the home strip and /stories order

## Summary

"Next story", the story pages' topic picker and the header's story pills ordered topic stories by national meetings,
while the home strip and `/stories` use the strip's fixed order. The PR adds one helper, `liveStoryOrder`, built on the
same `storyIndexCards` the `/stories` page renders, and points `useTopicStories` at it, so every list follows the
strip. Tests check that Next story from card N is card N+1 at national and state scope. Nothing blocks. It was not
seen in a browser, and the header pills change order too, which is intended but visible.

## Scope of Change

- Files changed: 6 (+86 / -18), plus this review file
- Areas touched: web_app, web_docs
- Commits: e208803 fix(stories): Next story follows the home strip and /stories order
- Range reviewed: merge base with `main` (b05c7b8)..e208803

## CI Status

| Check | Status on the code commit |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| Backend Tests (Python) | running when this was written |
| PR conventions (linked issue) | pass |

Local: `npx vitest run` 172 files, 1490 tests passed; `npx tsc --noEmit` clean; `npx eslint` on the changed files
clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No figure added; only the order of an existing list. Test catalog rows are
  stand-ins and stay in tests.
- Personal data, privacy and data ethics: clean.
- Destructive or bulky data changes: clean.

## Strengths

- The order comes from the same function the `/stories` page renders, so the two cannot drift; the test also compares
  it with the strip's own `buildTiles`.
- Every caller already read `useTopicStories().live`, so one change in the hook moves all of them.
- No live story can drop out: registry stories and any topic story missing from the cards are appended.
- Names stay the story pages' own, so labels such as "Next story: Gun control" are unchanged.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The header's story pills change order.** SiteHeader shows `useTopicStories().live` as pills; they were in meeting
   order and now follow the strip. That is what #1220 asks ("one ordering function"), but it is a visible change the
   PR body mentions and nobody has looked at in a browser.
2. **An existing test's expected order changed.** `topicStories.test.ts` asserted the meeting-count order the issue
   reports as the bug. Its expectation now follows the strip, with one more check added. Nothing was removed or
   skipped; noted so a reviewer sees it was deliberate.

### 🔵 Nits / suggestions (Minor)

1. `liveStoryOrder` lives in `storyIndex.ts`, which now imports `topicStories.ts`; no import cycle (topicStories does
   not import storyIndex), checked by `tsc` and the test run.
2. The static `LIVE_STORIES` fallback in `storyNav.ts` (registry plus Short-term rentals) is unchanged and already in
   strip order.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1220-one-story-order`; `Closes #1220`; the issue has the four parts |
| Conventional Commits | Yes | `fix(stories): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Scope label matches filter | Yes | `nextStoryLink` keeps the scope query; tested at `?state=AL` |
| Docs | Yes | `guides/data-stories.md` |
| Tests | Yes | 5 new tests failed before the fix |

## Test Coverage

Covered: the order against the cards and the tiles; Next story for every card at two scopes; titles; no catalog. Not
covered: rendering the pages or the header.

## Verdict

approve-with-nits. Nothing must change first. The owner merges.
