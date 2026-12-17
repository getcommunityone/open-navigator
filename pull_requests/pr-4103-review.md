---
pr: 4103
branch: fix/4040-count-side-on-centers
title: "fix(data-centers): count Open Publica comments' side on data centers, not on the item"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3), replacing the automated heuristic review
verdict: approve
---

# PR Review: fix(data-centers): count Open Publica comments' side on data centers, not on the item

## Summary
Adds `int_openpublica_comment__data_center_side`, which reduces a comment's stored answers on the three data-centers
questions to one side on data centers. The macro `openpublica_side_on_centers` makes `data_center_openpublica_comment`,
`data_center_meeting_position` and `data_center_meeting_lean` count that side instead of the item's side. Comments not
read yet keep the item's side, so the counts don't move until answers are stored. A dbt unit test pins the rule.
`dbt parse` passes with no cycle, and CI is green. Held for the dbt rebuild. Verdict: approve.

## Scope of Change
- Files changed: 7 (+~200 / -6)
- Areas touched: dbt_project, web_docs
- Commits: 9ea4d9d35 fix(data-centers): count Open Publica comments' side on data centers, not on the item
- Range reviewed: `origin/main...9ea4d9d35`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | success |
| Documentation Build | success |
| Backend Tests | success |
| API Types | success |
| PR conventions | success |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every count comes from stored readings or the existing item sides.
- Personal data: clean. The new model carries no speaker, comment text or evidence. Only a resident's answer gives a side.
- Destructive data changes: none.

## Strengths
- The change is safe before any answers exist: with no row in the int model, every expression falls back to `c.side`.
- A read comment with no side never falls back to the item's for or against, which closes the #2887 gap the issue describes.
- The downstream DAG was checked (`dbt ls --select int_openpublica_comment__data_center_side+`): the three marts, data_center_public_comment, topic_place_reading, weekly_edition, trending_term and others.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `data_center_meeting_lean.sql`: the macro expression is repeated three times in `op_comment`. It's correct, but a CTE computing the side once would read more simply.
- The unit test hasn't been run (no warehouse here). It runs with the rebuild's `dbt build`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/4040-…`, `Refs #4040` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| dbt for transformations | ✅ | All in SQL; no Python change |
| Naming | ✅ | |
| Keys | ✅ | Int model PK tested unique/not_null; the marts' keys are unchanged |
| Trends are shares | ✅ | No trend claim added |
| Privacy | ✅ | Only a resident's side counts; no text |
| Docs | ✅ | `openpublica-question-sides.md` |
| Tests | ✅ | dbt unit test `openpublica_data_center_side_agrees_across_questions` |

## Test Coverage
The unit test covers: for, against (a yes on the ban read as against), a split across questions giving no side, the
newer prompt version winning, an applicant giving no side, and other topics being ignored. `dbt parse` passes. Not run:
the unit test and the model builds (owner's rebuild).

## Verdict
approve. Merge after the owner's dbt rebuild (held).
