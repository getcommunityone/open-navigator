---
pr: 5153
branch: feat/5149-discover-biggest-first
title: "feat(discover): biggest places first nationwide, websites before searches, and an honest ETA"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 82f1750a8060c4efc9ac2490cdbdcdcf2c2595f9
verdict: approve
---

# PR Review: feat(discover): biggest places first nationwide, websites before searches, and an honest ETA

## Summary

Automated review (#648) for PR #5153 on `feat/5149-discover-biggest-first`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_eta.py`
- `api/routes/batch_jobs.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_largest_first_5149.py`
- `tests/test_batch_jobs_large_cities_5051.py`
- `tests/test_discover_eta_4593.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/lib/discoverSplit.test.ts`
- `web_app/src/lib/discoverSplit.ts`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `82f1750a8060`.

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
