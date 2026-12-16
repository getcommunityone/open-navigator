---
pr: 4156
branch: fix/4105-real-school-district
title: "fix(web): show the found place's school district only when it is real"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve
---

# PR Review: fix(web): show the found place's school district only when it is real

## Summary
The found-place card showed "<City> Unified" as the school district whenever a city was set, a made-up name. The tile
now shows only `foundLocation.school_board` (the ZIP lookup's resolved or answered `school_district` layer) and is left
out when there is none. The JSX moved unchanged into an exported `SchoolDistrictTile` so it can be tested. Verdict:
approve.

## Scope of Change
- Files changed: 3 (+53 / -27)
- Areas touched: web_app / web_docs
- Commits: 14f780845 fix(web): show the found place's school district only when it is real
- Range reviewed: `b620ff960..14f780845`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read before merge |
| Documentation Build | read before merge |
| Backend Tests | read before merge (no Python change) |
| API Types | read before merge (no API change) |
| PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: this PR removes one (the invented district name). Nothing new is invented.
- Personal data: clean; nothing stored or logged.
- Destructive data changes: none.

## Strengths
- Fixes the No Fabricated Data breach at its source, and a blank name is treated as missing too.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The tile still links to `/?scope=community`, as before; linking to the district's own page would be nicer once the
  lookup carries a district id. Out of scope here.
- `web_app/src/components/AddressLookup.tsx.tmp.668577.74a6cf98913b` is a stray tracked temp file on `main`; not
  touched by this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/4105-…`, `Closes #4105` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | the point of the PR |
| Scope label matches filter | n/a | |
| Docs | ✅ | `zip-lookup-by-boundary.md`, "The UI" |
| Tests | ✅ | the no-district test fails on the old code (it rendered "Unified") |
| Others | n/a | no Python, dbt or packages change |

## Test Coverage
`AddressLookup.test.tsx`: a real name renders; undefined, blank and null render nothing. Locally `npx vitest run
src/components/AddressLookup.test.tsx` → 5 passed; `npx tsc --noEmit` clean.

## Verdict
approve. Merge once the four required checks are green.
