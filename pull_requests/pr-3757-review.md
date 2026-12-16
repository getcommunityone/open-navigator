---
pr: 3757
branch: perf/3751-one-dbt-build-at-a-time
title: "perf(dbt): one dbt build at a time on the local warehouse"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: ff2f660cc368b164ec5b1c28805d713da6fa2d87
verdict: approve-with-nits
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

**approve-with-nits**

## Coordinator review

Reviewed by the authoring session on 2026-12-15 against `.claude/review-rubric.md`; not an independent read.

- **Tried with real dbt 1.11.9 on a throwaway Postgres:** a direct `dbt run` stopped before any model (0 tables created); `dbt compile` passed; the second of two guarded runs waited, named the first, then finished.
- **Lock lifetime:** held by the dbt process itself (`flock` on an inherited file), so it ends when dbt does, `kill -9` included (tested).
- **Scope:** only `build`, `run`, `seed` and `snapshot` on the `dev` target. The weekly edition workflow uses the target `editions`.
- **Merges cleanly** with `main` and with #3750.

🔵 Nit: setting `DBT_BUILD_GUARD=held` by hand bypasses the check. It is a guard against accidents, not a permission.
🔵 Nit: the command is read as the first argument that is `build`, `run`, `seed` or `snapshot`, so a selector with that exact name on a read-only command would take the lock without needing it.
🔵 Nit: `scripts/load_bronze.py` (frozen) still calls dbt directly; its dbt step will stop with the message.

Verdict: **approve-with-nits**.
