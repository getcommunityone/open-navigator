---
pr: 3838
branch: perf/3515-bound-weekly-edition-neon
title: "perf(editions): keep the last 52 weeks of weekly editions in the Neon materialize publish"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: perf(editions): keep the last 52 weeks of weekly editions in the Neon materialize publish

## Summary
Adds materialize-mode bodies for `weekly_edition` and `weekly_edition_item` that keep the last 52 weeks (var
`weekly_edition_serving_weeks`), plus standalone-table indexes, schema descriptions, regenerated ODCS contracts and a
design-doc section. View mode is untouched. The Jinja was rendered to confirm the SQL. It changes a dbt macro, so it
carries `hold: dbt rebuild` and waits for the owner. Approve with nits.

## Scope of Change
- Files changed: 6 (+108 / -6)
- Areas touched: dbt_project (macro, schema.yml, contracts), web_docs, tests
- Commits: 893a7de perf(editions): keep the last 52 weeks of weekly editions in the Neon materialize publish (#3515)
- Range reviewed: `origin/main..893a7de`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit; merge is held for the owner's dbt rebuild |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (sizes quoted are the issue's measurements; the unmeasured MB is stated as
  unmeasured). Personal data: clean. Destructive data changes: none beyond the macro's existing drop-and-recreate of
  public tables in materialize mode; gold is untouched.

## Strengths
- One shared cut-off for both tables keeps the FK and the previous/next links consistent.
- The window is a var, so the owner can change it without code.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The window uses `current_date` at publish time, so editions roll off weekly between publishes; acceptable for a
  nightly publish. Verified by reading the rendered SQL.
- The window's size in MB isn't measured (needs a materialize publish); the PR and design doc say so.
- The commit message says `Closes #3515`; the PR body agrees.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `perf/3515-...`, `Closes #3515` |
| Conventional Commits | Pass | |
| No fabricated data | Pass | |
| dbt for transformations | Pass | filtering lives in the dbt macro |
| Keys | Pass | standalone tables get their PK indexes; constraints unchanged in schema.yml |
| Docs | Pass | weekly-edition-design.md updated |
| Tests | Pass | static macro test, 4 cases |

## Test Coverage
`tests/test_weekly_edition_neon_window_3515.py` 4 passed; Jinja render of both bodies checked by hand; `dbt parse`
passes; ODCS regenerated. The warehouse isn't reachable from the cloud session, so `dbt ls --select weekly_edition+`
and a materialize run were not done.

## Verdict
approve-with-nits. Held for the owner (`hold: dbt rebuild`).
