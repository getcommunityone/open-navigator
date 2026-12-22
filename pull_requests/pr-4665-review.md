---
pr: 4665
branch: feat/4444-youtube-locks-remaining
title: "feat(scrapers): share youtube.lock in remaining YouTube launchers (#4444)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: cf4d1802383f5587a185130249ec1cb372b42b5b
verdict: approve
---

# PR Review: feat(scrapers): share youtube.lock in remaining YouTube launchers (#4444)

## Summary

Automated review (#648) for PR #4665 on `feat/4444-youtube-locks-remaining`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/scripts/youtube_run_backfill_bronze_youtube_publish_dates.sh`
- `packages/scrapers/scripts/youtube_run_launch_cities_all.sh`
- `packages/scrapers/scripts/youtube_run_launch_cities_resume.sh`
- `packages/scrapers/tests/test_youtube_launchers_locks2_4444.py`

## CI Status

See the PR checks on `cf4d1802383f`.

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
