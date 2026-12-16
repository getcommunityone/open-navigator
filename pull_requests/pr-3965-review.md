---
pr: 3965
branch: feat/1260-county-context-loaders
title: "feat(ingestion): county presidential returns and RUCC 2023 bronze loaders"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 2; read-only pass over the range, each point traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): county presidential returns and RUCC 2023 bronze loaders

## Summary
Two package CLIs land the MIT county presidential returns and USDA RUCC 2023 in bronze from cached files (one slice of
#1260). Both keep the source as published, record the source URL and file, refuse a changed layout, and never guess a
FIPS or a code. Neither fetches anything. Verdict **approve-with-nits**.

## Scope of Change
- Files changed: 5 (+~520 / -0)
- Areas touched: packages (ingestion) / web_docs
- Commits: `91939003` and the review commit
- Range reviewed: `414e7dcb..91939003`

## CI Status
Pending at review time; merge waits for the four required checks.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: clean (bronze only; synthetic rows only in tests). Personal data:
  clean (county aggregates). Destructive: `replace_years` deletes only the years it reloads, in its own bronze table.

## Strengths
- New Python in `packages/` as `python -m` CLIs, loguru logging (CLAUDE.md).
- Fails closed on an unexpected header.
- Vote modes kept in bronze, with the summing rule left to staging (dbt, not Python).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Row-by-row `execute` is slow for all years (~70k rows per election); fine for one year, consider `executemany` if
  `--years` grows.
- `citations.md` already has MIT Election Lab; a USDA ERS RUCC entry can be added with the run.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/1260-…`, `Refs #1260` |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | two CLI modules |
| dbt for transformations | ✅ | no transformation in Python |
| Calendar years | ✅ | bronze year integer; wire rule n/a |
| Docs | ✅ | new data-sources page |
| Telemetry and logging | ✅ | loguru |
| Tests | ✅ | 18 tests |
| Scraping | ✅ | no fetch |

## Test Coverage
`pytest packages/ingestion/tests/test_county_context_loaders_1260.py`: 18 passed locally. Not run: real files, loads.

## Verdict
approve-with-nits. Merge once the four required checks are green.
