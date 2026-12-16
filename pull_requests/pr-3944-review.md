---
pr: 3944
branch: feat/1918-county-map-coverage
title: "feat(web_app): county map tells unrecorded counties from quiet ones"
author: cloud worker 3 (Claude Code)
reviewed_at: 2026-12-16
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(web_app): county map tells unrecorded counties from quiet ones

## Summary
The state county map now draws #1693's three cases apart from the places API's `recorded_places` (#3202): a county with no
recorded meeting is outlined and keyed "No recordings from here yet (outlined)", a recorded quiet county keeps the plain fill
with a "we record N meetings here" hover line, and the old coverage note shows only while `recorded_places` isn't served.
The reviewer found no blocking issue. Its should-fix (a county could be labelled "no recordings" when its recorded count is
null, or when a recorded government couldn't be placed) is fixed: `countyRecorded` returns unknown for a null count, and
`recordedAllPlaceable` turns the outline off while any recorded government is unplaceable. Tests added. Approve with nits.

## Scope of Change
- Areas: web_app (StoryCountyMap, coverageCase helpers, tests), web_docs (data-stories.md)
- Range reviewed: `origin/main...feat/1918-county-map-coverage`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | read on the PR head before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (counts from `recorded_places`; unknown never drawn as none). Personal data: none. Destructive: none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None open. Fixed: null recorded count → unknown; unplaceable recorded government → no "no recordings" outlines (tests in `coverageCase.test.ts` and `StoryCountyMap.legend.test.tsx`).
### 🔵 Nits / suggestions (Minor)
- `noRecordings` is rebuilt every render; cheap, could be memoized.
- The near-white fill relies on its grey outline for contrast; a visual check on a real state is worth doing once the API is live locally.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #1918` (slice) |
| Chart title and legend | Yes | key row only when drawn; same constants as the fill; #3014 legend test passes |
| UX simple first / one layer | Yes | Comments layer only |
| Prove every claim | Yes | "no recordings" only when provable from the served list |
| Docs | Yes | data-stories.md |
| Tests | Yes | 3 legend tests, 3 helper tests |

## Test Coverage
`npx vitest run src/utils/coverageCase.test.ts src/components/stance/` passed (551 before the fix, 16 in the two touched files after); `tsc --noEmit`; eslint. No screenshot (no warehouse-backed API in the cloud session).

## Verdict
approve-with-nits
