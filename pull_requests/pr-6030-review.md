---
pr: 6030
branch: feat/5940-official-frame-matcher
title: "feat(llm): zero-cost local-embedding matcher for official turns (#5940)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research-subagent (independent read-only review; findings resolved)
verdict: approve-with-nits
---

# PR Review: feat(llm): zero-cost local-embedding matcher for official turns (#5940)

## Summary

Independent read-only review found 2 Blocking issues and 3 Should-fix items on the initial push (`97c2a742d`). All 5 have been fixed and re-tested on this branch before merge.

## Findings Resolved

### 🔴 Blocking (resolved)
1. **`match_official_frames.py` queried non-existent `bronze.bronze_meeting_pass2_report`:** Updated `_LOAD_TURNS_SQL` to query `bronze.bronze_meeting_pass2` selecting `DISTINCT ON (video_id)` ordered by `run_at DESC, loaded_at DESC` where `passed AND transcript_id IS NOT NULL`, with a unit test guarding the table name.
2. **`leader_question_argument.sql` used `LEFT JOIN meeting_reading_turn` with raw `mr.excerpt` fallback:** Switched to `INNER JOIN meeting_reading_turn` requiring `t.speaker_role = 'official'` and `t.text_filter <> 'held_back'`, and served `left(mr.served_text, 400)` with no fallback to unredacted bronze `mr.excerpt`.

### 🟡 Should fix (resolved)
1. **`match_official_frames._is_unsafe()` failed open on `ImportError`:** Changed to fail closed (`return True`).
2. **`stg_official_turn_reason_match` lacked an enforced contract:** Added `contract: {enforced: true}` and typed columns in `_staging_policy_questions.yml`.
3. **Unsafe-only `lqa_rows` could still return `similar_leaders`:** Filtered `lqa_rows` through `_safe_excerpt` into `lqa_safe` before querying `lqa_peer_rows` and before checking `if not matched_arg_ids and not lqa_safe:`, with a unit test asserting the peer query does not run when all Tier 1 rows are unsafe.

## Nits (resolved / noted)
- Added `side_precision` to `evaluate_against_check_set()` so the documented `100.0%` side precision at `score>=0.35, margin>=0.08` is reproducible.
- Updated docstring CLI example thresholds to `--min-score 0.35 --min-margin 0.08`.
- Non-blocking future polish: share `is_unsafe_speech` from `packages/core-lib`, guard `_fetch_rosters_for_places` when `peer_places` is empty, and add `loaded_at` to `COLS` if upsert refresh is desired.

## Verdict

**approve-with-nits** — All Blocking and Should-fix items resolved.
