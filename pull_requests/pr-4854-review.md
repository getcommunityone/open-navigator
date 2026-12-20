---
pr: 4854
branch: fix/4841-event-decision-dup-keys
title: "fix(dbt): guard bronze analysis id sequence and trim models by video (#4841)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: cbff6ecb6fb17b6244bb8840dbfd7cf2650c8fc8
verdict: approve
---

# PR Review: fix(dbt): guard bronze analysis id sequence and trim models by video (#4841)

## Summary

Automated review (#648) for PR #4854 on `fix/4841-event-decision-dup-keys`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/analysis_model_rank.sql`
- `dbt_project/tests/assert_bronze_analysis_id_seq_above_event_marts.sql`
- `packages/llm/src/llm/enrichment/analysis_id_guard.py`
- `packages/llm/src/llm/enrichment/load_analysis_cache_to_bronze.py`
- `packages/llm/src/llm/enrichment/load_meeting_transcripts.py`
- `packages/llm/tests/test_analysis_id_guard_4841.py`
- `tests/test_load_tab_counts_823.py`
- `web_docs/docs/development/analysis-model-preference.md`

## CI Status

See the PR checks on `cbff6ecb6fb1`.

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
