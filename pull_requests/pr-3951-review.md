---
pr: 3951
branch: feat/1694-story-failure-notice
title: "feat(stories): one notice and one Try again when two or more parts fail"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve
---

# PR Review: feat(stories): one notice and one Try again when two or more parts fail

## Summary
A slice of #1694 that doesn't depend on the open progress-bar question. Two or more failed chart datasets now give one
notice under the title bar with a single retry-all button, and the failed screens' own buttons step back. A pure
helper decides the rule; the component and the helper are tested. Approve.

## Scope of Change
- Files changed: 9 (+~140 / -~3): helper and test, notice component and test, `useStoryData`, `StoryScreenView`,
  `DataStory`, `stance.css`, `topic-story-screens.md`
- Areas touched: web_app / web_docs
- Range reviewed: `origin/main..feat/1694-story-failure-notice`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The notice states a count of failed requests only; no figure stands in for missing data.

## Strengths
- `retryFailed` refetches only errored queries, so loaded screens are not refetched.
- One failure behaves exactly as before.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The notice counts chart datasets, not the separate panels (timeline, nonprofits, upcoming, outcomes); stated in the
  PR and the doc as this slice's scope.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1694-…`, `Refs #1694` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | n/a | no scope change |
| Docs | ✅ | `topic-story-screens.md` |
| Tests | ✅ | 4 new tests |

## Test Coverage
`vitest run src/components/stance src/pages/DataStory` 542 passed; `tsc --noEmit` clean; eslint only the existing
warning on main.

## Verdict
approve. Merge once the required checks are green.
