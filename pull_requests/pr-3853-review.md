---
pr: 3853
branch: feat/2364-give-to-nonprofit
title: "feat(donations): GiveLine can give to the action's nonprofit by slug or EIN"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(donations): GiveLine can give to the action's nonprofit by slug or EIN

## Summary
Adds the `nonprofit` prop to `GiveLine` with a "give to <name>" Every.org link when a valid slug or 9-digit EIN is
present, and splits out a pure `GiveLineView` for tests. No caller passes the prop yet, so the site is unchanged until
the API slice. Approve with nits.

## Scope of Change
- Files changed: 3 (GiveLine.tsx, GiveLine.test.tsx, donations.md)
- Areas touched: web_app, web_docs
- Commits: 7eba028 feat(donations): GiveLine can give to the action's nonprofit by slug or EIN (#2364)
- Range reviewed: `origin/main..7eba028`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The test's "River Trust" and EIN are test fixtures only; no served default or fallback organization exists.
Partner metadata stays coded values only (no name sent).

## Strengths
- Hidden rather than guessed when the identifier is missing or malformed (No Fabricated Data).
- Reuses `everyOrgDonateUrl`, so slug validation and partner fields stay in one place.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- eslint `react-refresh/only-export-components` warning for the exported `nonprofitIdentifier`; harmless (fast refresh
  only). Could move to `utils/donateLink.ts` later.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/2364-...`, `Refs #2364` |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| Docs | Pass | donations.md updated |
| Tests | Pass | 4 vitest cases |

## Test Coverage
vitest 4 passed; `tsc --noEmit` clean; eslint one warning.

## Verdict
approve-with-nits: merge once required checks are green.
