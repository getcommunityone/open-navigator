---
pr: 5100
branch: feat/5099-meeting-attributes-backfill
title: "feat(meetings): audit blank attributes, Jev body_type fallback, and date backfill"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-second-reader
head_sha: 934415794619b17b70bcf990966f0ccc081cc56d
verdict: approve-with-nits
---

# PR Review: feat(meetings): audit blank attributes, Jev body_type fallback, and date backfill

## Summary

Second-reader review of the classifier and the audit SQL against the local warehouse (read-only). It found two
blockers that the automated review missed, both fixed in `934415794619`.

## Findings

### 🔴 Blocking (Critical), fixed

1. `classify_meeting_body.select_sql` read `transcript` from `bronze.bronze_event_youtube_transcript`; the column is
   `raw_text`, so the command failed on every run.
   - Fixed: reads `raw_text`, removes inline caption stamps with `core_lib.text.strip_inline_timestamps` (the same rule
     as the dbt macro) before the excerpt is cut, and reads one transcript per selected meeting through the `video_id`
     index instead of sorting the whole transcript table.
   - Tests added: one pins the column name, one checks that stamps don't reach the model.
2. `sql/audit_meeting_attributes.sql` sections 5 and 6 used `title` (the column is `meeting_title`) and section 8 used
   `transcript` (the column is `raw_text`).
   - Fixed. Section 8 now tests for text with `EXISTS` on the first 256 characters.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- `ruff check` reports three style findings in `packages/llm/tests/test_classify_meeting_body.py` (import order and
  the annotations on the fake client's `__enter__` and `__exit__`).

## Verification

- `EXPLAIN` in a read-only session on the local warehouse passed for all nine audit statements (1 to 8, with 3b) and
  for the classifier's query in both modes (missing and calibration), without the "already classified" filter:
  `bronze.bronze_meeting_body_jev` doesn't exist yet, so that filter and `calibrate_sql` were not checked there.
- `packages/llm/tests/test_classify_meeting_body.py`: 11 passed.
- The queries were planned, not run. No Jev calls, dbt builds or writes.
- The one CodeQL review thread (a test file, `packages/mcp-server/tests/test_conversions.py`) was already resolved.

## Verdict

**approve-with-nits**
