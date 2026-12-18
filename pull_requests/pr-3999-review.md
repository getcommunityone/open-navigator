---
pr: 3999
branch: feat/3911-jurisdictions-funcstat-lsad
title: "feat(dbt): expose Census FUNCSTAT and LSAD in jurisdictions for the community site rule"
author: jcbowyer (cloud worker 5)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 5)
verdict: approve
---

# PR Review: feat(dbt): expose Census FUNCSTAT and LSAD in jurisdictions for the community site rule

## Summary
Adds `funcstat` and `lsad` to `public.jurisdictions` under its enforced contract and uses FUNCSTAT in the hosted
community site rule, so inactive (I) and fictitious (F) Census places get no page. The Python rule, its SQL fragment
and the page's reason text move together and are tested. Verdict approve; the merge waits on the owner's rebuild,
because the API reads a column that only exists after it.

## Scope of Change
- Files changed: 7 ( 7 files changed, 78 insertions(+), 8 deletions(-))
- Areas touched: dbt_project, api, web_app, web_docs, tests
- Commits: 0f2487d5f feat(dbt): expose Census FUNCSTAT and LSAD in jurisdictions for the community site rule
- Range reviewed: `2edbf72d5..0f2487d5f`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | see the PR's checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean (Census place codes). Destructive data changes: clean.

## Strengths
- One rule in two forms (Python and SQL) stays in step, with a test asserting both.
- A missing FUNCSTAT doesn't silently drop places.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None. (Merging before the rebuild would break the community-site routes; that is what the hold label is for.)
### 🔵 Nits / suggestions (Minor)
- The `accepted_values` list for FUNCSTAT is warn-level; it can become an error once a rebuild shows no surprises.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Closes #3911`; issue has the four parts |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| dbt for transformations | yes | pass-through in the mart |
| Naming / Keys | yes | PK and FKs unchanged; contract types declared |
| Docs | yes | design page updated in the same PR |
| Telemetry and logging | yes | route keeps its spans |
| Tests | yes | new FUNCSTAT tests fail without the change |

## Test Coverage
pytest (33 passed), vitest (7 passed), tsc, ruff, dbt parse/compile, `dbt ls --select jurisdictions+`. The
warehouse isn't reachable from the cloud session.

## Verdict
approve; hold for the owner's dbt rebuild, then merge.
