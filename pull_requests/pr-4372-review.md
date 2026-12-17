---
pr: 4372
branch: fix/4313-flock-groups-one-side
title: "fix(web_app): say the Flock groups list is one side and show the neutral line"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve
head_sha: 463a59383
---

# PR Review: say the Flock groups list is one side and show the neutral line

## Summary
The groups screen listed only groups organizing against Flock cameras and said they are not affiliated with us. It did not say the list is one side, or that we have no list of groups in favor. The context and the panel now say the list covers groups against the cameras only and that no list in favor is on record. The panel also shows the nonprofit line. Verdict is approve: the words are the ones #4313 named, and the test fails if either sentence is missing.

## Scope of Change
- Files changed: 4 (+68 / -3)
- Areas touched: web_app / web_docs
- Commits: 463a59383 fix(web_app): say the Flock groups list is one side and show the neutral line
- Range reviewed: `main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | not started at review |
| Documentation Build | not started at review |
| Backend Tests | not started at review |
| API Types | not started at review |

Local vitest passed. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No counts were added. The screen says we have no list in favor rather than inventing one.
- Personal data: clean. Group names stay the ones the existing list already shows, each linking to the group's own page.
- Destructive data changes: clean.

## Strengths
- The disclosure uses the shared `NEUTRAL_LINE`, so the wording cannot drift.
- Loading and error states show the same two sentences, so a slow list is not a one-sided list with no note.
- No new group, source, or API field.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
The one-side sentence appears in the story context and again in the panel. Both are the same words. A later pass could keep it in one place.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4313-flock-groups-one-side`; `Closes #4313`. The issue has the four parts. |
| Conventional Commits | Yes | `fix(web_app): …` |
| No fabricated data | Yes | Says we have no list in favor |
| New Python in `packages/` | Yes | No Python |
| dbt for transformations | Yes | None |
| Naming | Yes | None |
| Keys | Yes | None |
| Calendar years | Yes | None |
| Scope label matches filter | Yes | The existing scope label is unchanged |
| Match evidence on filtered tiles | Yes | No search tile |
| Docs | Yes | `nonprofit-law-and-neutrality.md` names this screen |
| Telemetry and logging | Yes | None |
| Tests | Yes | The panel render includes both sentences |
| Shared libraries | Yes | None |
| Nonprofit neutrality | Yes | One-sided list says so, says the other side is not on record, and shows the line |

## Test Coverage
`LocalGroupsPanel.test.tsx` renders a one-group list and expects the one-side sentence and `NEUTRAL_LINE`. Existing local-groups wording tests still pass.

Run: `npx vitest run src/components/stance/LocalGroupsPanel.test.tsx src/utils/topicLocalGroups.test.ts` — 8 passed.

Not run in a browser. The story route was not opened.

## Verdict
approve. Merge once Frontend Build, Documentation Build, Backend Tests, and API Types are green and the branch has no conflict.
