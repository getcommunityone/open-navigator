---
pr: 3959
branch: feat/2364-serve-nonprofit-ein
title: "feat(api): serve the nonprofit's EIN on topic organization records"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: data-dbt-specialist subagent (read-only) and coordinator (cloud worker 4)
verdict: approve-with-nits
---

# PR Review: feat(api): serve the nonprofit's EIN on topic organization records

## Summary
This PR adds `ein` to `topic_organization_serving`: a 9-digit IRS EIN, or null otherwise. It comes with a schema
test and a regenerated ODCS contract. The API's organization items now carry `ein`, plus `everyorg_slug`, which is
null until a source has it.

An older serving copy without the column is still served, and after the first miss the API stops trying the `ein`
query. The reviewer found no Critical or Important issues. **Not merged here:** the PR changes a served dbt model, so
it carries `hold: dbt rebuild` for the owner.

## Scope of Change
- Files changed: 7 (dbt model, schema and contract; API; tests; 2 docs)
- Areas touched: dbt_project, api, tests, web_docs
- Commits: the feat commit and the perf follow-up from this review
- Range reviewed: `origin/main...HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read on the head commit; merge waits for the dbt rebuild hold |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. `everyorg_slug` is null, not invented, and only a real 9-digit EIN is served.
- **Personal data:** clean. EINs identify organizations and are public.
- **Destructive data changes:** clean. The change adds one column; nothing is dropped.

## Strengths
- `ein` is text all the way up (`topic_organization.sql`, the mdm cast), so leading zeros survive and the regex runs
  on text.
- The Neon sync copies columns by name with `SELECT *`, so the new column is carried over on the next sync.
- The API's fallback runs on a plain pooled connection, not in a transaction, so a failed statement can't poison the
  retry.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- **Fixed in the perf commit.** On a copy without `ein`, every request failed once before retrying. A module flag
  now remembers the miss, and a test covers it.
- `everyorg_slug` waits for a real source. That is listed as remaining on #2364.
- The ODCS contract was regenerated with `python -m models.odcs --write`, and `--check` passes.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2364-…`; `Refs #2364`; the issue has all four parts |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| dbt for transformations | ✅ | The EIN check is in dbt; the API check is defence in depth |
| Keys | ✅ | PK and FKs unchanged on the served model |
| Docs | ✅ | `donations.md`, `topic-organizations.md` |
| Tests | ✅ | A dbt column test and 2 API tests |

## Test Coverage
- `dbt parse` passes (packages cloned at the locked versions, because the dbt hub is blocked here).
  `dbt ls --select topic_organization_serving+` lists no downstream models.
- `tests/test_api_topic_organizations.py`: 10 passed, 3 skipped (live DB). `models.odcs --check` passes.
- `dbt build` against the warehouse is the owner's step, under the hold.

## Verdict
**approve-with-nits.** It is ready to merge after the owner's dbt rebuild (`hold: dbt rebuild`).
