---
pr: 2158
branch: fix/2103-council-side-wording
title: "fix(stories): name voting officials in side=council captions, hero points and strong-verb note"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(stories): name voting officials in side=council captions, hero points and strong-verb note

## Summary
Under `side=council` the caption facts carry voting officials' readings, but captions, hero point 1 and the strong-verb note said "the public". The PR replaces the `allSides` boolean with a three-way `Who` and one word table, so every sentence names the group whose counts it prints. Defaults keep public wording, so v1 topics and the public side are unchanged. The tests cover each group. One sibling surface is left for a follow-up.

## Scope of Change
- Files changed: 6 (+183 / -86)
- Areas touched: web_app / web_docs
- Commits: 1c812e9 fix(stories): name voting officials in side=council captions, hero points and strong-verb note (#2103)
- Range reviewed: `61324da..1c812e9`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: clean (wording only; no figures added, and nulls still yield no sentence). Personal data: clean. Destructive data changes: none.

## Strengths
- One table (`WHO`) instead of scattered ternaries, so a new side cannot get half its wording.
- `whoOf` treats every v1 reading as the public, matching `isAllSides`.
- `positionsMajorityClause` still accepts a boolean, so existing callers keep working.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `TopicStory.tsx` (positions screen) and `TopicPositionsBreakdown.tsx` still pass the `allSides` boolean, so under `side=council` they still say "the public". Verified by grep. A follow-up, as the PR says.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2103-council-side-wording`, `Closes #2103` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Scope label matches filter | Yes | |
| Docs | Yes | Updated in the same PR |
| Tests | Yes | See below |
| Others | n/a | No api/, dbt, packages/ change |

## Test Coverage
`tsc --noEmit` clean; `vitest run` 1701 passed. `storyCaptionPosition.test.ts` now asserts council wording (it asserted the old public wording before), and `heroPoints.test.ts` covers point 1 for each group.

## Verdict
approve-with-nits. Merge once the required CI is green.
