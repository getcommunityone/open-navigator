---
pr: 2008
branch: fix/940-preserve-views-on-table-rebuild
title: "fix(dbt): preserve dependent public and dbt views across table rebuild swaps"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 44b42841b8952c9ae422feb29c181d1e4b164333
verdict: approve
---

# PR Review: fix(dbt): preserve dependent public and dbt views across table rebuild swaps

## Summary

Automated review (#648) for PR #2008 on `fix/940-preserve-views-on-table-rebuild`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/preserve_dependent_views.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/macros/swap_guard.sql`
- `tests/test_dbt_preserve_views_940.py`
- `web_docs/docs/development/non-blocking-table-rebuilds.md`

## CI Status

See the PR checks on `44b42841b895`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
