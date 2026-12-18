---
pr: 4535
branch: feat/4468-coverage-metro-view
title: "feat(coverage): a metro view in the daily coverage report (#4468)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: e708bddbdacb220f34d341e4167a8a13e7b41bd4
verdict: approve
---

# PR Review: coverage report metro view (#4468, second part)

## Summary

Adds `gold.coverage_metro`, national `metro` and `outside_metro` rows in `coverage_daily`, and a "Metro areas" section
in the daily email. Built and printed from the local warehouse on 2026-12-18.

## Checks

- `dbt build --select coverage_metro coverage_daily`: PASS=22. The new rows are national only, so the existing
  per-state tables are unchanged.
- Report tests: 4 new, 30 in all, pass; ruff clean on the changed files.
- `python -m core_lib.coverage_report --no-build` shows the section with real figures.

## Rules

- No fabricated data: every figure is read from the warehouse; an unknown population is "not available", never 0.
- `coverage_daily` stays incremental with delete+insert on today's key; nothing rebuilds history. It is not served.
- Neutral, plain words; the gap list names places, not people.
- Docs updated in the same PR.

## Nits

- The metro population sums every CBSA county, while "outside metro areas" counts county governments only (a county
  with no government, as in Connecticut, is left out there). The docs say which is which.
