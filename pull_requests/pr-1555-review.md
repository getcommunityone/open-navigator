---
pr: 1555
branch: fix/1554-story-national-stance-map
title: "fix(stories): band the story national map by speakers' sides like the home map"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(stories): band the story national map by speakers' sides like the home map

## Summary

The Data Center story's national Overview map now bands each state by the speakers' recorded sides, using the home map's data (the same cached query), colours and banding helper. Returning to National no longer shows an all-teal map that disagrees with the home page and the county drill-down. The change is additive: without stance data the map is unchanged. Approve with one nit about test coverage.

## Scope of Change

- Files changed: 3 (`StoryDotMap.tsx`, `StoryScreenView.tsx`, `data-stories.md`)
- Areas touched: web_app, web_docs

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time (local tsc, vitest, eslint pass) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data:** clean. Bands come only from real `by_state` counts. A state without speakers stays grey, and with no data the map falls back to the existing ramp.
- **Personal data:** clean. Counts only.
- **Destructive changes:** clean.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. There is no component test for `StoryDotMap` banding. The logic is the already-tested `dotSides`, and rendering needs the topology fetch. A follow-up could add a mocked-topology render test.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1554 has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | National map only; label unchanged |
| Docs | ✅ | `data-stories.md` |
| Tests | ⚠️ | Covered indirectly by the `boxSplit` tests (nit 1) |

## Verdict

**approve-with-nits.** Merge when the required checks are green.
