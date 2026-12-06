---
pr: 2074
branch: feat/2070-lean-tint
title: "feat(stories): light tint for areas where 2-4 meetings all took one side"
author: johnbowyer
reviewed_at: 2026-12-06
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(stories): light tint for areas where 2-4 meetings all took one side

## Summary
The topic maps were mostly plum because the public takes a side in only 3–7% of the meetings read, and a side needed 5 meetings with a position. This PR adds a light tier: a publishable area where 2–4 meetings took a position, all on one side, shows that side in a light tint. Five or more meetings keep full colour by majority, and anything mixed stays plum. The national, zoomed-state, county and town fills and the shared key all use the same helpers (`readingFill`, `readingThin`, `readingColor`). The reviewer traced every consumer and found no bugs. One nit (the county caption didn't explain the light shade) is fixed on the branch. Approve with nits.

## Scope of Change
- Files changed:  6 files changed, 98 insertions(+), 18 deletions(-)
- Areas touched: web_app, web_docs
- Commits:
  - 2f85b8b7 feat(stories): light tint for areas where 2-4 meetings all took one side (#2070)
  - 5fac69eb fix(stories): county caption explains the light shade (#2070)
- Range reviewed: `83a0e429..7f470c89`

## CI Status
| Check | Status |
|---|---|
| Required checks on the latest commit | Running at the time of writing; the PR merges only when they are green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The new constants (`LEAN_FLOOR`, `LEAN_TINT`) are display thresholds, not data. Every count still comes from the API.
- Personal data and privacy: clean.
- Destructive data changes: none. No API, dbt or warehouse change.

## Strengths
- One rule in one pure module, shared by every map and the key, with unit tests.
- Keeps the owner's 2026-12-05 call: 2 for and 1 against stays plum.
- The doc table in `jev-topic-positions-design.md` states the rule.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/stance/StoryCountyMap.tsx:977`: the caption didn't mention the light shade. **Fixed** in 5fac69eb.
- `web_app/src/components/home/readingKey.ts` (`topicReadingKey`): the two "Leans" entries show even where no area is thin. Kept on purpose: the key is the same on every map (#2016).
- The map components have no render test for the light colour. The rule, the colour and the key are unit-tested, and the national map was checked by eye on a local preview.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2070 has all four parts; the branch is named after it; the PR says `Closes #2070` |
| Conventional Commits | Yes | Both commits, with co-author trailers |
| No fabricated data | Yes | |
| New Python in packages/ | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | Yes | Unchanged; the compare scope still drives the fill |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `jev-topic-positions-design.md` updated |
| Telemetry and logging | n/a | |
| Tests | Yes | New `readingKey.test.ts` cases for the light tier would fail on main |
| Shared libraries | n/a | |

## Test Coverage
Ran locally:
- `npx vitest run src/components/home src/utils src/components/stance`: 1,409 pass; `src/components/stance` rerun after the caption fix: 232 pass.
- `npx tsc --noEmit`: clean.
- `npm run build`: succeeds.

Visual check: `/stories/pickleball` on a local preview against the warehouse.

## Verdict
**approve-with-nits.** Merge once the required checks are green.
