---
pr: 3962
branch: fix/544-polaris-forge-1-site
title: "fix(data-centers): fold Polaris Forge 1 onto Epoch's CoreWeave Ellendale ND site"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass, the join traced in int_data_center_project__base)
verdict: approve-with-nits
---

# PR Review: fix(data-centers): fold Polaris Forge 1 onto Epoch's CoreWeave Ellendale ND site

## Summary
One seed value: the curated Polaris Forge 1 row names Epoch's "CoreWeave Ellendale ND" in `data_center_site_name`, so
`int_data_center_project__base` attaches that site and drops the duplicate Epoch-only project. The evidence (a directory
listing giving PF1 Building 1 the Epoch site's street address, plus Applied Digital's releases) is in the PR and the
doc. If the Epoch name doesn't match exactly, the left join and the exclusion both miss and output is unchanged.
Verdict **approve-with-nits**; held for the owner's dbt rebuild (`hold: dbt rebuild`).

## Scope of Change
- Files changed: 2 (+8 / -1)
- Areas touched: dbt_project (seed) / web_docs
- Commits: `f7d6fad8` and the review commit
- Range reviewed: `414e7dcb..f7d6fad8`

## CI Status
Pending at review time. Merge is held regardless (seed feeds models).

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (a sourced curation fact). Personal data: clean (a business address).
  Destructive changes: none.

## Strengths
- Fails safe: a name mismatch changes nothing.
- Evidence written into the governed doc, not only the PR.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The address source is a directory listing rather than a filing; acceptable per the issue ("news or release"), and noted.
- After the rebuild, confirm `data_center_project` has one Ellendale CoreWeave row (`select * from data_center_project where city ilike 'Ellendale%' or project_name ilike '%Ellendale%'`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/544-…`, `Closes #544` |
| Conventional Commits | ✅ | |
| dbt for transformations | ✅ | seed value only |
| Docs | ✅ | data-center-companies-projects.md |
| Tests | n/a | data curation; existing dbt tests cover the join |

## Test Coverage
CSV parse check only. `dbt build` not run (no warehouse here).

## Verdict
approve-with-nits; **do not merge until the owner rebuilds dbt** (`hold: dbt rebuild`).
