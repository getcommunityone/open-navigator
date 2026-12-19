---
pr: 4691
branch: perf/4686-one-yt-search-per-place
title: "perf(discover): one YouTube search per place, entity-ordered queue, split ETAs (#4686)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: 5ceda9124eef8922b599afa92e51e5080c147b8e
verdict: approve
---

# PR Review: perf(discover): one YouTube search per place, entity-ordered queue, split ETAs (#4686)

## Summary

Automated review (#648) for PR #4691 on `perf/4686-one-yt-search-per-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `api/batch_jobs/discover_eta.py`
- `api/routes/batch_jobs.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_speedup_4586.py`
- `tests/test_discover_eta_4593.py`
- `web_app/src/api/batchJobs.ts`
- `web_app/src/components/batch/DiscoverPaceDetails.test.tsx`
- `web_app/src/components/batch/DiscoverPaceDetails.tsx`
- `web_app/src/components/batch/discoverPaceLogic.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `5ceda9124eef`.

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
