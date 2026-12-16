---
pr: 3982
issue: 400
verdict: approve-with-nits
reviewed_at: 2026-12-16
---

# PR #3982 Review (`feat/400-school-district-agendas`, closes #400)

## Summary
- Includes `bronze.bronze_events_meetings_school_districts_scraped` (`jurisdiction_type = 'school_district'`) in `stg_scraped_meeting_documents` and `scrapers.meetings.doctext`.
- Adds contracted `jurisdiction_type text not null` (`county`, `municipality`, `school_district`) to `event_meeting_document`, `publish_public_serving.sql`, and `dbt_project/contracts/event_meeting_document.odcs.yaml`.
- Makes `event_meeting_document` geoid + name-fallback matching type-aware so 7-digit NCES school-district ids never attach to city meetings with colliding 7-digit Census place geoids.
- Makes `GET /api/jurisdiction/{jurisdiction_id}/meeting-documents` type-safe on `census_geoid` lookups (excluding `school_district` on bare geoid lookups unless `?jurisdiction_type=school_district` is passed, while exact `jurisdiction_id` lookups always match) and skips `jurisdiction_minutes_publish_lag` for school districts in `api/routes/decisions.py`.

## Scans
- Secrets / credentials: clean.
- Fabricated data: clean.
- Privacy / data ethics: clean.
- Destructive or bulky changes: clean (84 school-district rows across 2 districts, ~0.5 MB delta).

## Findings & Resolution

### Blocking (resolved in follow-up commit)
1. **`web_app/src/lib/api.types.ts` stale OpenAPI types:** Updated `get_jurisdiction_meeting_documents_api_jurisdiction__jurisdiction_id__meeting_documents_get.parameters.query` to include `jurisdiction_type?: string | null;`.

### Should-fix (resolved in follow-up commit)
2. **PostgreSQL regex `\b` in `event_meeting_document.sql`:** Replaced `\bisd\b|\busd\b` with PostgreSQL word-boundary `\yisd\y|\yusd\y` and added an untyped (`jurisdiction_type: null`, `jurisdiction_name: Colliding ISD`) case to the `school_district_document_never_links_to_colliding_city_meeting` dbt unit test.
3. **Bare `census_geoid` lag lookup in `api/routes/decisions.py`:** Selected `jurisdiction_type` in `_DOCUMENTS_SQL` and skipped `_MINUTES_LAG_SQL` for `school_district` rows so a colliding 7-digit NCES id never displays a SuiteOne city's minutes-publish lag.

### Nits (resolved in follow-up commit)
- Removed unused `is_county_doc` CTE column in `event_meeting_document.sql` and updated comments + model description to include school districts.
- Added `'village'` and `'borough'` to the `meeting_jtype` municipality normalization list.

## Verification
- `dbt test --select school_district_document_never_links_to_colliding_city_meeting county_document_never_links_to_same_named_city_meeting platform_document_content_comes_from_the_platform` — 3/3 unit tests PASS (including the new untyped-ISD `\yisd\y` case).
- `python -m models.odcs --write && --check` — 179 ODCS v3.1.0 contracts current and valid.
- `pytest -q tests/test_jurisdiction_meeting_documents.py tests/db/test_meeting_documents_geoid_collision_400.py packages/scrapers/tests/test_meetings_doctext.py` — 12 passed, 1 skipped.
