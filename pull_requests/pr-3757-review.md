---
pr: 3757
branch: perf/3751-one-dbt-build-at-a-time
title: "perf(dbt): one dbt build at a time on the local warehouse"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: ff2f660cc368b164ec5b1c28805d713da6fa2d87
verdict: approve
---

# PR Review: perf(dbt): one dbt build at a time on the local warehouse

## Summary

Automated review (#648) for PR #3757 on `perf/3751-one-dbt-build-at-a-time`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `Makefile`
- `dbt_project/dbt_project.yml`
- `dbt_project/macros/require_build_guard.sql`
- `packages/hosting/src/hosting/dbt_guard.py`
- `packages/hosting/src/hosting/deploy/run_deployment.py`
- `packages/hosting/tests/test_dbt_guard_3751.py`
- `packages/llm/src/llm/enrichment/load_enriched_events_ai.py`
- `packages/llm/src/llm/gemini/reanalyze_decision.py`
- `tests/test_load_assign_questions_885.py`
- `tests/test_load_tab_counts_823.py`
- `tests/test_load_tab_steps_796.py`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `ff2f660cc368`.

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
