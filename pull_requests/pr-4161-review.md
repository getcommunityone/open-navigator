---
pr: 4161
branch: perf/4140-search-timeouts
title: "perf(search): answer in seconds, so meetings stop dropping out of results"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: b95df906a051128faeb5c17a79ab0c1c3b76c77a
verdict: approve
---

# PR Review: perf(search): answer in seconds, so meetings stop dropping out of results

## Summary

Automated review (#648) for PR #4161 on `perf/4140-search-timeouts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/database.py`
- `api/routes/bills_neon.py`
- `api/routes/search.py`
- `api/routes/search_postgres.py`
- `api/routes/stats_neon.py`
- `dbt_project/macros/ensure_search_indexes.sql`
- `dbt_project/macros/meeting_document_served_content_sql.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `tests/db/test_search_rows_4140.py`
- `tests/test_search_speed_4140.py`
- `web_app/src/lib/searchCategories.test.ts`
- `web_app/src/lib/searchCategories.ts`
- `web_app/src/pages/HomeV9.tsx`
- `web_docs/docs/development/dbt-warehouse-performance.md`

## CI Status

See the PR checks on `b95df906a051`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
