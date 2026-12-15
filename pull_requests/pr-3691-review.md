---
pr: 3691
branch: fix/3689-discover-speed
title: "fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 12667e9074595426ffff9b839d928278a6ad7f79
verdict: approve
---

# PR Review: fix(scrapers): channel discovery skips a spent YouTube quota, dead hosts and search engines (#3689)

## Summary

Automated review (#648) for PR #3691 on `fix/3689-discover-speed`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/meetings_playwright_fetch.py`
- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- `packages/scrapers/src/scrapers/discovery/website_youtube_search.py`
- `packages/scrapers/src/scrapers/youtube/youtube_channel_discovery.py`
- `packages/scrapers/tests/test_discover_speed_3689.py`
- `packages/scrapers/tests/test_discovery_user_agent_3375.py`
- `packages/scrapers/tests/test_youtube_quota_and_survey_links_3563.py`
- `scripts/datasources/jurisdiction_pilot/debug_youtube_discovery.py`
- `web_docs/docs/data-sources/youtube-discovery.md`

## CI Status

See the PR checks on `12667e907459`.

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
