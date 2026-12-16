---
pr: 3988
issue: 3947
verdict: approve
---

# PR #3988 review

Reviewed against `.claude/review-rubric.md`.

## Summary
The Discover misses drilldown (`GET /api/batch-jobs/discover-misses`) now reads the same denominator as the
Discover badge in `pipeline_stage_report` (#3072): `public.jurisdictions` governments of four types, less those
with a channel in the scraped rows or `int_events_channels`. The unfiltered `total` equals the badge's `failed`
again, tested on a fixture for ALL, a state and a cohort. Verdict: approve.

## Scope of Change
`api/batch_jobs/discover_misses.py`, its tests (`tests/db/…3072.py`, `tests/db/…1659.py`,
`tests/test_discover_misses_1592.py`), the page's Type chips (`BatchDiscoverMissesPage.tsx`, `batchJobs.ts` + a
vitest), and `web_docs/docs/development/batch-failure-reasons.md`.

## CI Status
Read on the head commit before merge; all required checks must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
None. Columns a table lacks read as unknown (NULL), never a stand-in value. No personal data; read-only queries.

## Strengths
- Join keys, the four-type filter and the denominator predicate copy the report's, so the two can't drift on a
  live warehouse; `NOT (has_ch OR known_ch)` is exactly the report's total minus done.
- Only code constants are interpolated into SQL; `entity`/`status`/`sort` are allow-listed, `q` is bound.

## Findings
- 🟡 (fixed in this PR) An independent reviewer noted the fallback trigger differed from the report's: the report
  falls back on any failure of its `public.jurisdictions` query, the drilldown only checked that tables exist. The
  drilldown now tries the four-type query and falls back (with a rollback) on any error, with a test that drops
  `is_government` and checks both still agree.
- 🟡 (fixed) Added a cohort test on the new path.

## Nits
- The legacy two-table builder still names `municipalities` internally; a comment now says it labels them cities.

## Repo-Rule Compliance
Branch `fix/3947-discover-misses-4-types`, `Closes #3947`, Conventional Commits, governed doc updated in the same
PR, no dbt change, no new `scripts/` file.

## Test Coverage
`REQUIRE_DB_TESTS=1 pytest tests/db/test_discover_all_gov_types_3072.py tests/db/test_discover_misses_db_1659.py
tests/test_discover_misses_1592.py`: 22 passed (3 TEST_PG_DSN-only checks skip). Vitest for the entity helper and
`tsc --noEmit` pass.

## Verdict
approve
