---
pr: 4947
branch: perf/4945-search-latency
title: "perf(search): skip unused jurisdictions join in newsletter counts and parallelize Datamuse"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 1d4ee735e96334245375d13f02eed67441d65115
verdict: approve
---

# PR Review: perf(search): skip unused jurisdictions join in newsletter counts and parallelize Datamuse

## Summary

Automated review (#648) for PR #4947 on `perf/4945-search-latency`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `tests/test_api_search_overhaul_4900.py`

## CI Status

See the PR checks on `1d4ee735e963`.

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
