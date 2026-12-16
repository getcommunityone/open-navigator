---
pr: 4028
issue: 1262
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #4028 Review (`chore/1262-comment-segmenter-quarter-denom`, closes #1262)

## Summary
- Reuses `clean_name_tokens` and `mentions_minor` (plus window constants) from `ingestion.youtube.speaker_intros` inside `ingestion.meetings.comment_segments`, suppressing `intro_name` for students/minors at segmentation time.
- Adds contracted dbt mart `recorded_meeting_quarter` (`recorded_meeting_quarter.sql`, `_schema_recorded_meeting_quarter.yml`) using the exact same deduplicated catalog as `recorded_meeting_year` (verified in `pg_temp`: 42,349 rows, 42,349 unique PKs, 343,338 total recorded meetings matching `gold.recorded_meeting_year` exactly).
- Publishes `recorded_meeting_quarter` in `publish_public_serving.sql`, `sync_public_to_neon.py`, ODCS/ODPS contracts, and `web_docs/docs/development/neon-serving-scope.md`.
- Adds `recorded_meetings` and `share` to `QuarterItem` in `GET /api/data-centers/comment-metrics` and updates `web_app/src/lib/api.types.ts`.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean (`recorded_meetings` and `share` are `None` when the denominator table or quarter is absent or 0).
- Personal data / privacy: clean (minors' names are suppressed even in bronze; `recorded_meeting_quarter` holds aggregates only).
- Destructive or bulky data changes: clean.

## Findings & Resolution

### Blocking
None.

### Should-fix (resolved in follow-up commit)
1. **`comment_segments.py:clean_name()` trailing period on first token:** Removed the `idx > 0` condition so `stripped = w.rstrip(".")` strips trailing periods unconditionally (fixing `clean_name("Lilly.")` and `clean_name("Lilly. I am")` while keeping `"Dr. Glenda Wright-McCollum, and"` working identically). Added regression assertion in `test_clean_name_stops_at_non_name_words()`.

### Nits (resolved in follow-up commit)
- Added `test_quarter_share_degrades_gracefully_when_recorded_meeting_quarter_absent` in `tests/test_api_data_center_comment_metrics.py` directly exercising the `UndefinedTableError` fallback.
- Updated `speaker_intros.py:find_intros()` to call `mentions_minor(window)`.

## Verification
- `pytest -q tests/test_api_data_center_comment_metrics.py packages/ingestion/tests/test_meeting_comment_segments.py packages/ingestion/tests/test_speaker_intros.py` — 60 passed.
- `python -m models.odcs --check` — 183 ODCS v3.1.0 contracts and ODPS v1.0.0 product current and valid.
- `dbt compile --select recorded_meeting_quarter` + `pg_temp` verification: 42,349 rows, 343,338 total meetings (exact match to `recorded_meeting_year`).
