---
pr: 4478
branch: cursor/fix-3808-national-legend-test-c8ad
title: "fix(web_app): pin national health map shape key to HOUSE_THEME.neutral (#3808)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator (cursor cloud overnight)
verdict: approve
---

# PR Review: fix(web_app): pin national health map shape key to HOUSE_THEME.neutral (#3808)

## Summary
Closes #3808. The national state fill for clustered location maps already comes from
`HOUSE_THEME.neutral` via `AreaBasemap` / `areaKey` (#4032). This PR adds the missing
health-layer regression: `areaKey(null)` is the national `area-state` key with that
neutral colour, and `HealthClusterMap` still embeds `AreaBasemap` with no hardcoded
`STATE_SHAPES_FILL`. Verdict: approve. Leave for human APPROVE — do not self-merge.

## Scope of Change
- Files changed: 1 (+15) plus this review
- Areas touched: web_app tests
- Commits: 7be696f06 fix(web_app): pin national health map shape key to HOUSE_THEME.neutral (#3808)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; subscribed |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean (test-only; uses theme constant and source text).
- Personal data / privacy: clean.
- Destructive data changes: clean.
- Nonprofit / neutral: N/A (map legend colour source).

## Strengths
- Pins the Done-when contract where the issue named it (`healthLayer.test.tsx`), after the
  fill moved to `AreaBasemap`.
- Asserts both the legend entry and the absence of the old hardcoded fill on the health map path.
- No production code change; behaviour already on main.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `areaBasemap.test.tsx` already covers `areaKey(null)` colour; this duplicate is intentional so
  the health-layer file named in #3808 keeps the guard if that test moves.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #3808; branch `cursor/fix-3808-…-c8ad` |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Frontend tests | yes | vitest 5 passed locally |
