---
pr: 5406
branch: fix/5404-guard-excuse-promoted-openpublica
title: "fix(dbt): excuse promoted Open Publica transcripts in guard_no_lost_keys (#5404)"
author: John Bowyer
reviewed_at: 2026-12-26
reviewer: research-subagent (independent read-only review, pro model)
verdict: approve-with-nits
---

# PR Review: fix(dbt): excuse promoted Open Publica transcripts in guard_no_lost_keys (#5404)

## Summary
Extends `guard_excused_transcripts()` in `dbt_project/macros/guard_no_lost_keys.sql` to excuse `openpublica:<meeting_id>` when `bronze_openpublica_meeting` has a non-blank `video_id` whose YouTube recording now has an eligible, ungated transcript in `bronze_event_youtube_transcript`, adds DB regression tests in `tests/db/test_guard_no_lost_keys_4523.py`, and updates `web_docs/docs/development/nightly-rebuild-guard.md`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking) — **Resolved in follow-up commit**
1. **`dbt_project/macros/guard_no_lost_keys.sql` — `EXISTS` matched ineligible YouTube rows (`tombstone:%`, `excluded:%`, blank/`<100` chars, or junk-gated).**
   - **Resolution:** Tightened the `EXISTS` predicate to require `not exists` in `int_youtube_gated_video`, `transcript_source` not `excluded:%`/`tombstone:%`, and `coalesce(octet_length(b.raw_text), 0) >= 100` (reads the TOAST header in O(1) without decompressing `raw_text` — 252 ms on live Postgres vs ~118 s with `length()` + regex). Added DB regression tests for every ineligible case (`op_tombstone`, `op_excluded`, `op_short`, `op_null_text`, `op_gated`, `op_null`) plus padded IDs (`op_padded`).

### 🔵 Nits / suggestions (Minor)
1. `events_text_search` shares `guard_excused_transcripts()` even though Open Publica rows only live in `event_documents` (negligible extra work; keeps macro count minimal).
2. `trim(m.meeting_id)` vs untrimmed `o.meeting_id` upstream (fails safe if ever padded).
3. Postgres `trim(text)` strips ASCII spaces only (`youtube_video_id()` produces clean IDs).
4. `in_our_archive` removals via `event_meeting.video_id` without a `bronze_event_youtube_transcript` row remain unexcused (fails safe).
5. Clarified `(for event_documents)` in `web_docs/docs/development/nightly-rebuild-guard.md` (resolved in follow-up commit).

## Verdict
`approve-with-nits` — blocking: none; the `Should fix` eligibility gap and doc clarification were resolved before merge.
