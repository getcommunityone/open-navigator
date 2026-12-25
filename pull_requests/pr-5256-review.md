---
pr: 5256
branch: feat/5254-data-centers-topic-site
title: "feat(web): data centers topic site with its own front page and menu, behind a switch"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: second reader (a separate session from the author), after the coordinator's first pass
verdict: approve-with-nits
---

# PR Review: feat(web): data centers topic site with its own front page and menu, behind a switch

## Summary
A front page and menu for data centers, off by default, drawn from the story's own screens and requests.

## Scans
- Secrets: clean.
- Fabricated data: clean. An empty screen says so; no fallback numbers.
- Personal data: clean. No new data is served; names come through the parts that already shorten them.
- Nonprofit and neutral: clean. The neutral line is on every page (tested).
- Destructive data changes: none.

## Findings
### Blocking
Found by the second reader and fixed on this branch:
- The branch conflicted with main (#5283, one scrollbar) in `StoryScreenFrame.tsx` and `stance.css`. Both `useColumnFit`
  calls are kept, each also passing `open` so a site page folds nothing, and both appended CSS blocks are kept.
- Going from a site page to the story in the same instance left `--hdr`/`--top-h` unmeasured and `storyPath` stale, so
  `?screen=` was not written. `useStoryScreens` now re-runs both effects when `plain` changes.
- A site page kept the previous section's scroll position. `TopicSiteFrame` now scrolls to the top when the section changes.

### Should fix
None open.
### Nits
- A page still asks for all of the story's data, not only its own.
- The page has not been seen on real data.
- The scroll and re-measure fixes have no test of their own.

## Verdict
**approve-with-nits**. Run here: `TopicSiteFrame.test.tsx` and `useStoryScreens.reaim.test.ts`; CI runs the rest.

The author's first review marked this PR "held for the owner". The second reader did not lift that hold: whoever merges
checks that the owner has asked for it.
