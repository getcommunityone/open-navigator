---
pr: 3450
issue: 3271
branch: fix/3271-search-meeting-once-per-key
title: "fix(api): search lists a meeting once, not once per copy (meeting_key)"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: claude-code (nightly self-patch)
head_sha: b7c82eb6f0a79c2d6447d3b74f58fa1bf19733ad
verdict: approve-with-nits
---

# PR Review: fix(api): search lists a meeting once, not once per copy (meeting_key)

## Summary

`/api/search` listed a YouTube meeting and its Open Publica copy as two results and counted both. The meetings
transcript leg now keeps one row per `meeting_source_map.meeting_key` (main copy first), leaves out an Open Publica
copy of an analysed meeting, and `count_events` counts keys. The documents list and count leave out an Open Publica
copy whose main copy has a transcript. Only `openpublica:%` rows probe the map by primary key. A database without
the map falls back to the old per-copy SQL.

## Scope of Change

- `api/routes/search_postgres.py`: helpers `meeting_key_sql`, `not_copy_of_sql`, `is_missing_meeting_source_map`; `search_events_pg` and `search_documents_pg`
- `api/routes/search.py`: `count_events` and `count_documents`
- `tests/db/test_search_meeting_once_per_key_3271.py` (new, seeded Postgres)
- `web_docs/docs/guides/unified-search.md`, `web_docs/docs/development/trend-measures.md`

## CI Status

Not waited for (nightly self-patch). Local run: full backend 6323 passed, 98 skipped; `tests/db` + search tests 89 passed.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none. Fabricated data: none (test rows are synthetic temp tables in a db test, never served).
- Personal data: none. Destructive data changes: none (read-only SQL).

## Strengths

- The test runs the routes' own SQL on Postgres and covers all four cases: a merged copy, an unmerged Open Publica
  meeting, a copy of a meeting with no transcript, and a copy of an analysed meeting. It also covers the fallback
  when the map is missing.
- List and count share the same fragments, so `type_totals` matches the list.
- No new join over the whole map. `tests/test_api_search_counts_timeout.py` is unchanged and green.
- Only `UndefinedTableError` naming `meeting_source_map` is retried. A timeout (cancellation) or any other error behaves as before.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

- **Production query time not measured.** `count_events` now runs `count(DISTINCT CASE … (SELECT meeting_key …))`:
  one primary-key probe per matching Open Publica row. That should be cheap, but nobody has run EXPLAIN ANALYZE on
  Neon. The PR says so plainly. Run it on a broad term (`water`) before relying on it.
- **Documents edge.** When the main copy's transcript doesn't match the query but the Open Publica copy does, the
  meeting drops out of the documents tab (the meetings tab still lists it). The PR names this trade-off: avoiding it
  means a second full-text pass per row.

### 🔵 Nits / suggestions (Minor)

- The data-center passage leg is still deduped by `video_id` only. Copies there are rare, because the leg already
  leaves out any video that has a transcript.
- `search_documents_pg` builds both SQL variants by replacing a `__WHERE__` marker. It works, but a small builder
  function would read more clearly.
- `meeting_key` isn't returned on hits. The Contract makes it optional.

## Repo-Rule Compliance

| Rule | Status |
|---|---|
| Issue first | ✅ branch `fix/3271-…`, `Closes #3271`, issue has all four parts |
| Conventional Commits | ✅ with trailers |
| No fabricated data | ✅ |
| New Python in `packages/` | ✅ n/a (API route change only) |
| dbt for transformations | ✅ reads the existing mart; serving-time dedup only |
| Naming / Keys / Calendar years | ✅ n/a |
| Match evidence on filtered tiles | ✅ unchanged `ts_headline` snippets |
| Docs | ✅ unified-search guide and trend-measures updated |
| Telemetry and logging | ✅ existing spans; fallback logs a loguru warning |
| Tests | ✅ db regression test failed before the fix and passes after it |

## Test Coverage

`tests/db/test_search_meeting_once_per_key_3271.py` (3 tests). Existing mocked SQL tests and the #2866 db test
(no map table) pass through the fallback.

## Verdict

**approve-with-nits**
