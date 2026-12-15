---
pr: 3700
branch: chore/2855-remove-site-layer-frame
title: "chore(map): remove SiteLayerFrame, unused since the street map left the state maps"
author: claude (cloud worker 4)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: chore(map): remove SiteLayerFrame, unused since the street map left the state maps

## Summary
Deletes the dead `SiteLayerFrame` component and its `streetSiteKey` legend, which nothing imported since #2454, and updates
the one doc line that still named it as live. `SiteStreetMap` is kept because `HomeShapeMap` still uses it. Type check,
the stance tests and the build pass. Approve.

## Scope of Change
- Files changed: 2 (+1 / -~70)
- Areas touched: web_app, web_docs
- Commits: c361de6d9 chore(map): remove SiteLayerFrame, unused since the street map left the state maps
- Range reviewed: `474608704..c361de6d9`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean: a deletion and one doc line; no data, no secrets, no personal data.

## Strengths
- Removes a wrong key (round status pins) that could be copied back by mistake.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `chore/2855-…`, `Closes #2855`, issue has the four parts |
| Conventional Commits | Yes | |
| No fabricated data | Yes | |
| Docs | Yes | `data-center-meeting-lean.md` updated |
| Tests | Yes | Deletion only; no test covered only this file |

## Test Coverage
Ran `grep -rn SiteLayerFrame web_app/src` (none), `npx tsc --noEmit`, `npx vitest run src/components/stance` (518 passed), `npx vite build`.

## Verdict
approve
