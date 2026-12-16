---
pr: 3929
issue: 3072
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #3929 Review (`fix/3072-discover-all-gov-types`, closes #3072)

## Summary
- Updates `pipeline_stage_report` (`api/batch_jobs/batch_job_db.py`) to compute Stage 0 (Discover) coverage from `public.jurisdictions` across all four government types (`counties`, `cities`, `townships`, `school_districts`), keeping rows where `is_government` is true or `website_url` or a known channel is present, and excluding non-government CDPs and statistical townships. Falls back cleanly to the 2-table scraped query when `public.jurisdictions` is absent.
- Expands `packages/scrapers/src/scrapers/youtube/discover_progress.py` and `load_missing_county_channels.py` to support `townships` and `school_districts` alongside `counties` and `cities`/`municipalities`, filtering cities/townships/school districts to active governments (or places with a website) and ensuring extra scraped tables/columns via lock-guarded `schema_guard` helpers.
- Updates `web_app/src/pages/BatchJobStatusPage.tsx` entity labels (`Co`, `City`, `Twp`, `SD`) and plain-language Discover row subtitle, plus `web_docs/docs/development/batch-jobs-stage-counts.md`.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean.
- Privacy / data ethics: clean.
- Destructive changes: clean.

## Findings & Resolution

### Blocking (resolved in follow-up commit)
1. **`discover_progress.py:stamp_channel_checked_for_jurisdiction` rollback on missing optional tables:** Wrapped optional-table (`townships_scraped`, `school_districts_scraped`) updates in `SAVEPOINT sp_stamp_optional` / `ROLLBACK TO SAVEPOINT` so missing optional tables or columns never roll back county/municipality stamps. Covered by `test_stamp_for_a_jurisdiction_preserves_core_updates_when_optional_table_missing`.
2. **`discover_progress.py:stamp_site_checked` / `stamp_channel_checked` on unseeded `townships_scraped`:** Added `ensure_scraped_tables(conn)` when stamping `townships`/`school_districts` and `INSERT ... ON CONFLICT (usps, geoid) DO UPDATE` upsert for `townships_scraped` when `UPDATE` affects 0 rows. Covered by `test_stamp_channel_checked_upserts_township_when_row_missing`.

### Should-fix (resolved or filed)
3. **Unconditional DDL in `ensure_scraped_tables()`:** Guarded with `schema_guard.is_base_table()` and `schema_guard.missing_columns()` before running `CREATE TABLE` or `ALTER TABLE` (#534).
4. **Extra scraped legs in `batch_job_db.py`:** Checked all three columns (`youtube_channel_id`, `youtube_channel_url`, `channel_checked_at`) per extra table, falling back to `discovered_at` when `channel_checked_at` is absent, and logged fallback at `logger.debug`.
5. **`discover_misses.py` parity with 4-type Discover count:** Filed as linked `action-item` issue #3947 under `CIV-2.1`.
6. **Non-government CDPs in `load_missing_county_channels.py`:** Added `"cities"` and `"municipalities"` to `gov_scoped` so Discover skips non-government CDPs without a website.
7. **Plain-language Discover subtitle (`BatchJobStatusPage.tsx`):** Replaced raw column name `is_government` / `CDPs` with plain language (`"active governments, or places with a website or known channel — non-government places left out"`).

### Nits
- Updated `--entities` CLI help text in `load_missing_county_channels.py` and docstrings in `discover_progress.py`.
- Additional DB test coverage for populated `townships_scraped` / `school_districts_scraped` legs can be folded into #3947 when aligning `discover_misses.py`.

## Verification
- `pytest -q tests/db/test_discover_all_gov_types_3072.py tests/db/test_discover_misses_db_1659.py tests/test_discover_last_activity_770.py packages/scrapers/tests/test_discover_progress.py packages/scrapers/tests/test_load_missing_county_channels_selection.py` — 39 passed.
