---
pr: 3227
branch: perf/3226-lookup-parallel-checks
title: "perf(website-lookup): check a batch's websites in parallel, one request at a time per host (#3226)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: e49b9afdf583160453aa7bd84a536992e2c215e8
verdict: approve
---

# PR Review: perf(website-lookup): check a batch's websites in parallel, one request at a time per host (#3226)

## Summary

Automated review (#648) for PR #3227 on `perf/3226-lookup-parallel-checks`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/website_lookup/checking.py`
- `packages/ingestion/tests/test_website_lookup_parallel.py`
- `web_docs/docs/data-sources/google-website-lookup.md`

## CI Status

See the PR checks on `e49b9afdf583`.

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

## Coordinator review

- The politeness rule still holds. Answers are grouped by host (lowercased, without `www.`), and each group goes through its own `Checker`, so no site gets two requests at once and the 1-second gap per host is kept. We still identify as `open-navigator`. At most 8 hosts are checked at once.
- Errors: if a fetch inside one host group raises, `fut.result()` raises in `run_checks`, and `run_checks_guarded` logs it, as before. Any other host group that is still running finishes and saves its results before the pool closes.
- DB: each result opens its own short connection, as before, so threads share no connection.
- Tests: the new test checks the per-host peak (1) and that more than one host runs at once. The package and API lookup tests pass (31).
- Docs no longer promise a time for a batch until we've measured one.

Verdict: approve.
