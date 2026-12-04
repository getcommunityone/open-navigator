---
pr: 1802
branch: fix/1800-data-centers-first-chip
title: "fix(header): Data centers is the first topic chip on every page, whatever the ranking"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(header): Data centers is the first topic chip on every page, whatever the ranking

## Summary

The PR pins Data centers first in the header's row of topic chips. The reviewer traced every use of the row (keys, `aria-current`, the scroll to the chosen chip, the 14-chip cap with the chosen topic kept) and found no index-based logic that moving one item could break, and nothing blocking or important.

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | green on the reviewed head |
| Documentation Build (Docusaurus) | green on the reviewed head |
| Backend Tests (Python) | green on the reviewed head |
| API Types (OpenAPI -> TypeScript) | green on the reviewed head |

## Scans (secrets, fabricated data, personal data, destructive data changes)

All four clean: no secret, no figure added to a served path, no personal data, no data change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nits / suggestions (Minor)

1. **No test for the 14-chip cap.** The cap is in `SiteHeader.tsx`, not unit-tested; traced by hand: pinning pushes one item down, the chosen topic is still added back when it ranks past 14, and Data centers can no longer be past the cap. Left.
2. **A Data centers chip that is not a live story would also be pinned.** Only if the yoy list carries it while the live list does not; unlikely and harmless (it links to search). Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Closes #1800 |
| Conventional Commits | Yes | With the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md`; the design page's row goes in with the other December 4 fixes |
| Tests | Yes | See Test Coverage |

## Test Coverage

Unit: `pinFirst` moves the topic to the front, leaves a row without it or with it first alone, and does not change its input (written first, watched failing). Not covered: the header in a browser.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
