---
pr: 5031
branch: fix/3012-dc-term-match-label
title: "fix(data-centers): say when a meeting count is a term match"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(data-centers): say when a meeting count is a term match

## Summary
The Data Center Story and the home map now say a meeting count is meetings whose records mention data centers, including a server room or a software contract. That matches the Done-when path that keeps the term-match count and labels it. Counts themselves are unchanged. Local tests, typecheck, frontend build and docs build passed. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 27 (+197 / -66, excluding generated files)
- Areas touched: web_app / web_docs
- Commits: 28aefcc85 fix(data-centers): say when a meeting count is a term match
- Range reviewed: `5d4dd293c..28aefcc85`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean
- Fabricated data: clean. Copy changes only; numbers in tests are fixtures.
- Personal data: clean
- Destructive data changes: clean

## Strengths
- Labels the count on the headline, Overview, Meetings step and home map, not only one surface.
- Regression tests cover the new wording.
- Docs and a change note travel with the copy.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/components/home/MapMeetingKpis.tsx:70`: the KPI label is long ("meetings whose records mention data centers in Alabama"). The column already clamps to two lines. Verified in the component.
- Caption-facts Alabama `meetings` is 109 while the map's state count is 73 after #4750. This PR labels both counts and does not make them the same number.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/3012-dc-term-match-label`; Closes #3012 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Docs | yes | Governed pages updated |
| Tests | yes | Wording regressions added |
| Neutrality | yes | No side taken on data centers |

## Test Coverage
Local: vitest home/story sets, `tsc --noEmit`, `web_app` production build, `web_docs` build. CI still pending at review time.

## Verdict
approve-with-nits. Merge when required CI is green.
