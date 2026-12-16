---
pr: 3901
branch: fix/3900-passage-speaker-fingerprint
issue: 3900
commit: 1389dd630
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# Review of PR #3901 — `fix(dbt): clock-free fingerprint and full stale-row cleanup for incremental meeting_passage_speaker`

**Verdict:** `approve-with-nits`

## Summary
PR #3901 replaces the timestamp-watermark incremental logic in `meeting_passage_speaker` with a clock-free per-recording MD5 input fingerprint (`int_meeting_passage_speaker_input` + `meeting_passage_speaker_scan`), stamps `attributed_at` with `'{{ run_started_at }}'::timestamp`, and adds `meeting_passage_speaker_sync()` to delete stale rows for recomputed, empty-output, removed, and school-board recordings. It resolves all 5 review findings from `#3771#issuecomment-7746288960`, passes `ruff`, `pytest` (all 4 scenarios + bidirectional `EXCEPT` = 0 rows), and `dbt ls`.

## Blocking Findings
None.

## Should-Fix Findings (addressed in follow-up commit)
1. `dbt_project/macros/meeting_passage_speaker_sync.sql:25`: Changed `t.attributed_at < '{{ run_started_at }}'::timestamp` to `t.attributed_at is distinct from '{{ run_started_at }}'::timestamp` so NULL `attributed_at`, UTC+N sessions, and backward clock steps can never leave stale rows behind.

## Nits
1. `int_meeting_passage_speaker_input.sql`: `coalesce(..., '')` maps `NULL` and `''` identically (harmless since `meeting_speaker_intro` emits `NULL` for suppressed fields).
2. `tests/db/test_meeting_passage_speaker_incremental_3900.py`: `TIER_SQL` constant is unused.
