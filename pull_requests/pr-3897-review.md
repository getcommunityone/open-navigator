---
pr: 3897
branch: perf/555-question-transcript-evidence
issue: 555
commit: dd0e56ece
verdict: approve-with-nits
reviewed_at: 2026-12-15
---

# Review of PR #3897 — `perf(questions): cut int_question_transcript_link__evidence from >2h45m to 11m`

**Verdict:** `approve-with-nits`

## Summary
Rewrites `int_question_transcript_link__evidence` to eliminate the ~22M-row `cues` materialization, keep TOAST `content`/`segments` out of the `DISTINCT ON` sort, unroll only the chosen 3-minute window per matched `(question_id, video_id)` via `LATERAL`, anti-join `timed_pick` instead of `timed`, and set local `work_mem = '128MB'` and `jit = off`. Output grain, windowing, cue pairing, fallback behavior, and `ts_headline` options match the original query, cutting full-warehouse runtime from >2h 45m to 11.0 min (659.4s) with 0 `EXCEPT` diffs on a 50-row sample.

## Blocking Findings
None.

## Should-Fix Findings (addressed in follow-up commit)
1. `dbt_project/models/intermediate/policy_questions/int_question_transcript_link__evidence.sql:145-146`: Guarded `(s.cue ->> 'start')::numeric` inside `timed`'s `WHERE` clause with `CASE WHEN ... ~ '^[0-9]+(\.[0-9]+)?$'` so PostgreSQL's cost-based `WHERE` qual reordering cannot cast a non-numeric `start` before the regex check.

## Nits
1. `linked_doc_id` orders by `d.video_id, d.content_length desc nulls last` (matches original; `event_documents` has `unique_key='video_id'`).
2. `timed` relies on `windows_tsv`'s `jsonb_typeof(d.segments) = 'array'` invariant.
