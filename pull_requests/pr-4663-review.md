---
pr: 4663
branch: perf/4655-topic-doc-link-gin
title: "perf(dbt): speed up topic_document_link with GIN tail chunks and materialized CTEs"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: research subagent (read-only)
verdict: approve-with-nits
---

# PR Review: perf(dbt): speed up topic_document_link with GIN tail chunks and materialized CTEs

## Summary
Adds `intermediate.int_meeting_document_tail_chunk` (overlapping 60,000-char, 500-char-overlap `tsvector` chunks starting at char 30,000 for agenda/minutes PDFs with `word_count >= 12,000`, GIN-indexed on `content_tsv`) and rewrites `marts.topic_document_link` to use two GIN-backed `phraseto_tsquery` legs plus `materialized` CTEs (`doc_pos`, `doc_win`, `passage`) and a `length(p.content) <= 200000` cap on the full-document `ts_headline` fallback.

No Blocking defects. All four Should-fix items and Nit #1 were addressed in the follow-up commit on this branch.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** Clean.
- **Fabricated data in a served path:** Clean.
- **Personal data / Privacy and data ethics:** Clean (`screen_first_person_status` preserved unchanged; `assert_topic_document_link_no_first_person_status` passed).
- **Nonprofit and neutral:** Clean.
- **Destructive or bulky data changes:** Clean (`int_meeting_document_tail_chunk` is 2,376 rows, built in 33.37s).

## Findings & Resolution

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Missing `relationships` test on `int_meeting_document_tail_chunk.event_meeting_document_id` (Fixed).**
   - Added `relationships` test targeting `ref('event_meeting_document')` in `dbt_project/models/intermediate/_schema_int_meeting_document_tail_chunk.yml`.
2. **`length(p.content) <= 200000` fallback cap drops 165 docs; header comment was stale (Fixed).**
   - Updated `topic_document_link.sql` header comment to document the `<= 200,000`-char cap clearly.
3. **`word_count` proxy edge cases / dense-table assumption (Documented).**
   - Noted `word_count > 0` `(0, 0)` mismatch check on `dev` (`2026-12-18`) in `topic_document_link.sql` and the dense numeric table caveat in `int_meeting_document_tail_chunk.sql`.
4. **Design decision not recorded in `web_docs/` (Fixed).**
   - Added `## Long-document phrase matching in topic_document_link (#4655)` in `web_docs/docs/development/dbt-warehouse-performance.md`.

### 🔵 Nits
- Removed unused `on_schema_change='fail'` from `int_meeting_document_tail_chunk.sql` (`materialized='table'`).
- Remaining non-blocking notes: `int_meeting_document_tail_chunk` and `topic_document_link` are not in `nightly_safe` (unchanged from `#4636`); `screen_context` is null when `p.pos = 0` and the `<= 200k` fallback runs (unchanged from `#4636`).

## Verdict
**`approve-with-nits`** — Ready to merge once required CI checks are green on the latest commit.
