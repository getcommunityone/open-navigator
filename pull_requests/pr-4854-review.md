---
pr: 4854
branch: fix/4841-event-decision-dup-keys
title: "fix(dbt): guard bronze analysis id sequence and trim models by video (#4841)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
verdict: approve-with-nits
---

# PR Review: fix(dbt): guard bronze analysis id sequence and trim models by video (#4841)

## Summary

Adds a non-destructive sequence floor guard (`packages/llm/src/llm/enrichment/analysis_id_guard.py`)
called by both `bronze.bronze_events_analysis_ai` writers, a read-only dbt singular test
(`assert_bronze_analysis_id_seq_above_event_marts.sql`), a video-level grouping fix for
`trim_to_best_model()`, unit tests, and updated docs (`analysis-model-preference.md`).
Leaves `#4841` open (`Refs #4841`) with zero rows deleted or modified.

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

Pending on `cbff6ecb6` (`CodeQL`, `PR conventions`, `Trusted author` queued at review time).
Author reported: `57 passed` pytest, `ruff --select F,E9,W6` clean on new/touched lines,
`dbt parse --quiet` exit `0`, and read-only `dev` Postgres sequence/dry-run verification.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **Pre-existing `event_topic` `post_hook` note:** `gold.event_topic` holds 9 duplicate
  `extraction_key` pairs. Verified read-only on `dev` (`#4841` `issuecomment-7880139562`):
  the existing `trim_to_best_model()` `post_hook` would delete 7 of the **newer** `2026-11-29`
  `claude-haiku-5-5` rows (`4360_D001`, `4361_D001`, `4362_D001..D003`, `4364_D001..D002`)
  because those videos already have rank-1 `gemini-2.5-flash` rows — leaving the 7 older
  `2026-05/06` `gemini-2.5-flash-lite` rows and both `15666_D001..D002` pairs intact.
  Flagged for owner visibility before live builds.

### 🔵 Nit (Minor)

- `_REFERENCING_MARTS` in `analysis_id_guard.py` repeats the child-mart `MAX(GREATEST(...))`
  SQL expression 6 times; could generate those tuples from a list of mart names.
- `trim_to_best_model()` scans `{{ this }}` twice (`target_rows` and `per_meeting`); acceptable
  at current scale.
- `assert_bronze_analysis_id_seq_above_event_marts.sql` maps `pg_sequences.last_value IS NULL`
  (including after `setval(..., N, false)`) to `start_value - 1`, which fails conservatively.

## Verdict

**approve-with-nits**
