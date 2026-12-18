---
pr: 4597
branch: perf/4586-discover-speedup
title: "perf(discover): read websites first and in parallel, trim handle guesses, batch loads, best-first order (#4586)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 75390b02e9da322b24f0c7943b61fc26d77f71eb
verdict: approve
---

# PR Review: perf(discover): read websites first and in parallel, trim handle guesses, batch loads, best-first order (#4586)

## Summary

Automated review (#648) for PR #4597 on `perf/4586-discover-speedup`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/youtube/discover_speed.py`
- `packages/scrapers/src/scrapers/youtube/load_channel_candidates_to_catalog.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_resume_4108.py`
- `packages/scrapers/tests/test_discover_special_districts_4557.py`
- `packages/scrapers/tests/test_discover_speedup_4586.py`
- `packages/scrapers/tests/test_load_missing_county_channels_selection.py`
- `packages/scrapers/tests/test_scraped_pattern_match_gate_3342.py`
- `packages/scrapers/tests/test_youtube_quota_and_survey_links_3563.py`
- `pull_requests/pr-4597-review.md`
- `web_docs/docs/development/batch-jobs-discover.md`

## CI Status

See the PR checks on `75390b02e9da`.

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
