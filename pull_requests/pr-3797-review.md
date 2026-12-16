---
pr: 3797
branch: fix/3791-grants-latest-filing
title: "fix(money): keep only the latest filing's grants when a return is amended"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions (first pass), coordinator (cloud worker 1)
head_sha: ac9ea1f40224369c88e25e9ffdfdffc4533765e5
verdict: approve-with-nits
---

# PR Review: fix(money): keep only the latest filing's grants when a return is amended

## Summary

Adds a latest-filing filter to `int_grants__line`: for each grantor, tax year and form only the lines of the filing
with the highest IRS e-file object id (taken from `source_url`) are kept, before the existing identical-line collapse.
`grant`, `patient_assistance_grant` and `company_grant` all read this model, so the amended-return double count is
removed in all of them. The output columns are unchanged. A singular test pins the rule, and `company-funding.md`
documents it. `dbt parse` passes; the build and the before/after counts need the local warehouse. Held for a dbt
rebuild (`hold: dbt rebuild`), not merged by the agent.

## Scope of Change

- Files changed: 3 (+50 / -3)
- Areas touched: dbt_project, web_docs
- Commits: ac9ea1f fix(money): keep only the latest filing's grants when a return is amended
- Range reviewed: `5de269a..ac9ea1f`

## CI Status

| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | queued at review time; see PR checks |
| dbt | not run in CI; `dbt parse` and `dbt ls -s int_grants__line+` passed locally (no warehouse) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. The figures in the doc are the issue's own 2026-12-15 warehouse check, cited as such.
- Personal data: clean. Organizations only.
- Destructive data changes: clean. Bronze untouched; the mart drops repeat lines by design (the issue's ask).

## Strengths

- One filter in the shared intermediate model, so the two marts cannot disagree.
- Object ids are compared by length then text, so the order is numeric without a cast that could overflow.
- A line with no object id loses to one that has it, and a grantor whose lines all lack one keeps them all (today's
  behaviour), so no grantor disappears.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `int_grants__line.sql`, `latest_filing`: two returns for the same tax year that are not an amendment (a short-year
  return after a change of accounting period) now keep only the later one. The issue accepts this and asks for
  reviewed exceptions in the test; none are known yet. Worth a look at the first `dbt build` if the drop is far above
  the issue's ~123k estimate.
- The `dense_rank()` adds one more sort over ~10M lines; the model already sets `work_mem = 128MB`. Watch the build
  time on the next rebuild.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `fix/3791-…`, `Closes #3791`, issue has the four parts |
| Conventional Commits | ✅ | co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | n/a | |
| dbt for transformations | ✅ | rule lives in dbt |
| Naming | ✅ | no new names in the output |
| Keys | ✅ | `grant_id` PK unchanged |
| Calendar years | ✅ | `tax_year` integer, unchanged |
| Docs | ✅ | `company-funding.md` |
| Tests | ✅ | singular test `assert_grant_line_one_filing_per_grantor_year` |

## Test Coverage

New dbt singular test would have failed before (633,474 lines in multi-filing groups per the issue). Run locally:
`dbt parse`, `dbt ls -s int_grants__line+`. Not run (needs the warehouse): `dbt build -s int_grants__line+`.

## Verdict

**approve-with-nits.** Mergeable once CI is green and the owner schedules the dbt rebuild.

## Follow-up, 16 Dec 2026 (local rebuild)
The first rebuild failed: the window over all ~10M wide lines passed `temp_file_limit` (5 GB). The latest filing is now found from the short list of filings and joined back. On every grantor whose EIN starts with 63 (42,472 lines), the old and new SQL give the same `grant_id`s and the same total. Claude made and checked this change (no second reader).
