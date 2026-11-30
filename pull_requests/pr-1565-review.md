---
pr: 1565
branch: fix/1564-story-scope-before-data
title: "perf(stories): settle the story's level before fetching, warm it on the drill"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: coordinator
verdict: approve
---

# PR Review: perf(stories): settle the story's level before fetching, warm it on the drill

## Summary

The Data Center story now waits until it knows which level it speaks for (`useStoryScope().settled`) before mounting its data queries. A town drill therefore no longer fetches every screen for the town and then again for its state. The home county map warms that check at the click, during the drill zoom.

Measured locally, the Tallahassee drill's map drew at 2.5–3.4 s, down from 5.3–5.8 s, with no town-scoped story requests.

Self-review caught one regression risk: a place change inside the story would have unmounted the page to the placeholder. It is fixed in the follow-up commit. The placeholder now shows only before the first settle, and a probe showed zero placeholder frames on FL → United States and US → Texas, with the header kept. Approve.

## Scope of Change

- Files: `DataStory.tsx`, `useStoryScope.ts` (+ test), `StoryCountyMap.tsx`, `HomeDataStories.tsx`, `stance.css`, `data-stories.md`.

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time (local `tsc` clean, vitest 1121 passed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

All four are clean. This changes query timing only, and no data is added.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None open. The in-story place-change unmount was fixed (see the summary).

### 🔵 Nits / suggestions (Minor)

1. During an in-story place change, the old place's label and data stay until the new level settles (typically ~100 ms for a state's caption facts). Label and data still move together, as CLAUDE.md requires.
2. `TopicStory` has the same step-up pattern and isn't changed here. A follow-up is listed in the PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1564 has all four parts |
| Conventional Commits | ✅ | |
| Scope label matches filter | ✅ | One settled scope drives the label and every query |
| Docs | ✅ | `data-stories.md` #1564 section |
| Tests | ✅ | `useStoryScope.test.tsx` (settled for country, state and city; prefetch keys) |

## Verdict

**approve.** Merge when the required checks are green.
