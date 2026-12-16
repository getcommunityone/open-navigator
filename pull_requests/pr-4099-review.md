---
pr: 4099
branch: feat/1292-topic-bar-drills
title: "feat(stories): the topic story's position bars open the meetings behind them"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: subagent (frontend-specialist, read-only) and coordinator (cloud worker 1)
verdict: approve
---

# PR Review: feat(stories): the topic story's position bars open the meetings behind them

## Summary
Each non-zero "Who spoke" bar on a topic story becomes a `DrillValue` button that opens a `KpiDrillSheet` of the
meetings with that reading, from `GET /api/topics/{topic}/meetings-by-reading` (#4069). The drill is read with the
same scope, side and proposition as the bars' `caption-facts` query, and the endpoint reuses the counts' SQL
fragments, so the list's `total` is the bar's number. The reviewer verified the parameters, the city rule and the
default proposition match; one nit (a list left open after its bar disappears) is fixed in this branch. Verdict: approve.

## Scope of Change
- Files changed: 6 (+ this review), web_app and web_docs
- Areas touched: web_app, web_docs
- Commits: 42562d9cf feat(stories): the topic story's position bars open the meetings behind them; 23f565f21 docs(pr-4099): auto-write rubric review (replaced by this file); this commit (fix: close the list when its bar is no longer drawn, and this review)
- Range reviewed: `d55aef871..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | running at review time; local `vitest run src/components/stance/ src/api` 614 passed, `tsc --noEmit` clean |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. A missing title or date is left out (the place stands in for a missing title); a missing total shows "not loaded", never 0. Test rows are in the test file only.
- Personal data: clean. Rows carry a meeting's title, place and date only; no speaker.
- Destructive data changes: none.

## Strengths
- One source of truth for the drill's reading: the same `side`/`propositionParam`/scope variables that key the caption-facts query (`TopicStory.tsx`).
- A per-reading/side/proposition cache key, tested.
- Accessible: a real button with `aria-expanded`, `aria-controls` only while open, focus returned on close (existing sheet).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Fixed here: `TopicPositionsBreakdown.tsx` kept the sheet open when a scope or Compare change dropped its bar. The sheet now renders only while its bar is drawn.
- `BarDrill.scope` is passed to the sheet separately from `barDrill()`, which ignores it: harmless duplication.
- The button's screen-reader label says "meetings", not "meetings the AI read"; the sheet's summary says the latter.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/1292-...`, `Refs #1292` (the Overview meetings drill remains) |
| Conventional Commits | Pass | co-author trailer present |
| No fabricated data | Pass | see scans |
| Scope label matches filter | Pass | the sheet's header is the story's own scope label; the request carries `?state=&city=` |
| Match evidence on filtered tiles | n/a | a reading list, not a content-filter result set |
| Docs | Pass | `web_docs/docs/guides/data-stories.md`, "Tap a number" |
| Telemetry | Pass | the existing `story-drill.load` span, plus `drill.reading` |
| Tests | Pass | `TopicPositionsBreakdown.drill.test.tsx` |
| New Python, dbt, Naming, Keys, Calendar years | n/a | not touched |

## Test Coverage
Buttons only with a drill and only on non-zero bars; the request's path and params (reading, state, city, side,
proposition, paging); the sheet's total, rows, links (YouTube and Open Publica ids) and end line; the cache keys. Not
covered: a click in a browser (the web app's vitest runs without a DOM; the server render and the pure helper cover the
wiring).

## Verdict
approve
