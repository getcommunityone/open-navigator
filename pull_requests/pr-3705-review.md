---
pr: 3705
branch: feat/3092-governing-body-group
title: "feat(dbt): governing_body gets body_group and body_subtype from the owner's kinds of local body"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent and coordinator (cloud worker 1)
verdict: approve-with-nits
---

# PR Review: feat(dbt): governing_body gets body_group and body_subtype from the owner's kinds of local body

## Summary
Adds the seed `body_type_group` (PK `body_type`) and two columns to the contract-enforced mart `governing_body`:
`body_group` (not null, six values) and `body_subtype`, with name rules that recognise town meetings first, as the
owner asked on #3092. The reviewer subagent found three misclassifications in the first commit: "County Board of Health"
was taken as a county commission, "Town Meeting Study Committee" as a town meeting, and the plural "Parks District" was
missed. All three are fixed in e71a6cd and re-checked on a throwaway Postgres. Grain, PK and the existing columns are
unchanged. The warehouse build and the counts after the name rules are left to a local session. Verdict:
approve-with-nits.

## Scope of Change
- Files changed: 7 (+249 / -1, including the generated ODCS contract)
- Areas touched: dbt_project, web_docs
- Commits:
  - 9b41c51 feat(dbt): governing_body gets body_group and body_subtype from the owner's kinds of local body
  - e71a6cd fix(dbt): tighten governing_body name rules after review
- Range reviewed: `origin/main..e71a6cd`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | Running when this review was written; the merge waits for them |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The doc counts are the issue's measured 2026-12-10 `body_type` counts, summed per group.
- Personal data: clean (bodies, not people).
- Destructive data changes: clean (one new column pair and a new seed, built by dbt).

## Strengths
- The rules are data-driven where they can be (the seed), and ordered, with town meeting first.
- `unknown` makes a body_type that's missing from the seed visible instead of null.
- The contract, the accepted values and the ODCS `validValues` agree; the subagent checked every value the model can emit.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
Fixed in e71a6cd and verified on a throwaway Postgres against named cases:
- `governing_body.sql`: the county rule matched "County Board of …" / "County Commission on …". It now needs commissioners or supervisors.
- `governing_body.sql`: the town meeting rule fired on committees ("Town Meeting Study Committee"). Committees and committee, association and study names are now excluded.
- `governing_body.sql`: the park district rule missed "Parks …". It now uses `parks?`.
### 🔵 Nits / suggestions (Minor)
- Fixed: advisory is now checked before the special-district words ("Water Quality Advisory Board" is advisory), and selectwomen and alderman are covered.
- Open: the broad words `water`, `fire` and `airport` on a board or authority still mean a special district even without "district" (for example "Board of Fire Commissioners" in a city that runs its own department). Revisit with the counts after the first rebuild.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3092-…`, `Closes #3092`, the issue has all four parts |
| Conventional Commits | ✅ | Both commits, with the co-author trailer |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | ✅ | Seed and mart SQL only |
| Naming | ✅ | No dim/fact names; `state_code` and `state` already present |
| Keys | ✅ | Mart PK/FK unchanged; seed PK via `gold_pk_post_hook` |
| Docs | ✅ | `governing-bodies.md` gets "Kinds of body" |
| Tests | ✅ | Accepted-values tests on both columns; seed unique/not_null/accepted_values |

## Test Coverage
`dbt parse` passes. On a throwaway Postgres 16, I ran the classification CTEs on 27 + 15 sample names, including every
reviewer case, and each came out as intended. `python -m models.odcs --check` and `packages/datamodels/tests` (38)
pass. `dbt build` and `dbt ls --select governing_body+` against the warehouse weren't run: it isn't reachable from
this cloud session. Downstream models select named columns.

## Verdict
approve-with-nits. Merge once the required CI is green.
