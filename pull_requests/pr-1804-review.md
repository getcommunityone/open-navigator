---
pr: 1804
branch: fix/1801-national-map-waits-for-colors
title: "fix(stories): the national map waits for its colors, so it is drawn once, on a story and on the home page"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: read-only subagent (Sonnet) and coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(stories): the national map waits for its colors, so it is drawn once, on a story and on the home page

## Summary

The national map was drawn in the "meetings only" teal while the request that colors it was loading, then recolored. The loading box now waits for that request on the story's Overview, the home page and a topic story. The reviewer checked each call site's query (keys without the place, so a place switch does not blank the map; `isLoading`, which does not return on a refetch; a bounded wait on a hung request: 20 seconds per try, one retry, and the box's own "taking longer" message after 8) and found nothing blocking or important.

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

1. **The check's home-page selector takes the first `<svg>` in the map's box.** It works today and cannot pass on nothing. Left.
2. **Broadening from a state to the nation shows the loading box once more** while the colors are fetched for the first time (about 0.3 seconds on the live site). Before, the map flashed teal there instead. Left.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Closes #1801 |
| Conventional Commits | Yes | With the co-author trailer |
| No fabricated data | Yes | Scan clean |
| Docs | Yes | `guides/data-stories.md`; the design page's row goes in with the other December 4 fixes |
| Tests | Yes | See Test Coverage |

## Test Coverage

Browser, by hand: `e2e/national-map-colors.check.mjs` fails on main (1,294 and 1,551 boxes recolored on the two pages) and passes 14 of 14 on the branch, Chromium. Unit: the touched components' suites pass. Not covered: Firefox and WebKit; a topic story in a browser.

## Verdict

approve-with-nits. Merge when the required checks are green on the head commit.
