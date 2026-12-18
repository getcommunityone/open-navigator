---
pr: 4558
branch: feat/4557-special-districts-discover
title: "feat(discover): count and search special districts, after the other types (#4557)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 318ca4e9f7b638dcc1a8a1b6385b886e2854d41f
verdict: approve
---

# PR Review: feat(discover): count and search special districts, after the other types (#4557)

## Summary

Automated review (#648) for PR #4558 on `feat/4557-special-districts-discover`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_misses.py`
- `api/batch_jobs/discover_places.py`
- `packages/scrapers/src/scrapers/youtube/discover_progress.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/tests/test_discover_special_districts_4557.py`
- `packages/scrapers/tests/test_load_missing_county_channels_selection.py`
- `tests/db/test_discover_all_gov_types_3072.py`
- `tests/db/test_discover_misses_db_1659.py`
- `tests/test_discover_misses_1592.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/api/discoverMissEntities.test.ts`
- `web_app/src/pages/BatchDiscoverMissesPage.tsx`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `318ca4e9f7b6`.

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
