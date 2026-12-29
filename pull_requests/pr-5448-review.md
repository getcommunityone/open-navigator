---
pr: 5448
branch: fix/5447-discover-ytdlp-stamp-and-eta
title: "fix(discover,batch-jobs): stamp yt-dlp searches, upsert county/city rows, and add Stage 4 timing"
author: jcbowyer
reviewed_at: 2026-12-27
reviewer: github-actions
head_sha: 676809dfd485bcc9977921087f1ec67a8deb8cec
verdict: approve
---

# PR Review: fix(discover,batch-jobs): stamp yt-dlp searches, upsert county/city rows, and add Stage 4 timing

## Summary

Automated review (#648) for PR #5448 on `fix/5447-discover-ytdlp-stamp-and-eta`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/batch_jobs/batch_job_db.py`
- `packages/scrapers/src/scrapers/youtube/discover_progress.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/tests/test_discover_ytdlp_stamp_5447.py`
- `tests/test_batch_job_diarized_timing_5447.py`
- `tests/test_batch_job_stage_report_cohort.py`

## CI Status

See the PR checks on `676809dfd485`.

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
