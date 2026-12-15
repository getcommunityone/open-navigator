---
pr: 3574
branch: feat/3563-youtube-quota-survey-links
title: "feat(scrapers): YouTube Discover rotates API keys, logs quota, resolves survey links cheaply, loads 5 recent videos, launch set first"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: e3a375617b109341f2c8b672c16c39a433a6c715
verdict: approve
---

# PR Review: feat(scrapers): YouTube Discover rotates API keys, logs quota, resolves survey links cheaply, loads 5 recent videos, launch set first

## Summary

Automated review (#648) for PR #3574 on `feat/3563-youtube-quota-survey-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.env.example`
- `packages/scrapers/scripts/youtube_run_launch_cities_all.sh`
- `packages/scrapers/scripts/youtube_run_launch_cities_resume.sh`
- `packages/scrapers/scripts/youtube_run_priority_states_channel_pipeline.sh`
- `packages/scrapers/src/scrapers/youtube/load_channel_candidates_to_catalog.py`
- `packages/scrapers/src/scrapers/youtube/load_missing_county_channels.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_events_to_postgres.py`
- `packages/scrapers/src/scrapers/youtube/load_youtube_for_jurisdiction.py`
- `packages/scrapers/src/scrapers/youtube/resolve_survey_youtube_links.py`
- `packages/scrapers/src/scrapers/youtube/scrape_youtube_channels.py`
- `packages/scrapers/src/scrapers/youtube/youtube_api_keys.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_youtube_quota_and_survey_links_3563.py`
- `web_docs/docs/development/batch-jobs-discover.md`
- `web_docs/docs/development/youtube-discover-quota-and-survey-links.md`

## CI Status

See the PR checks on `e3a375617b10`.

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
