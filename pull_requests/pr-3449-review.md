---
pr: 3449
branch: fix/3375-honest-user-agent
title: "fix(scrapers): discovery fetches identify as open-navigator, not as Chrome"
author: jcbowyer
reviewed_at: 2026-12-13
reviewer: github-actions
head_sha: f48db030bd655a4175722b61e9ae0f3b2763375f
verdict: approve
---

# PR Review: fix(scrapers): discovery fetches identify as open-navigator, not as Chrome

## Summary

Automated review (#648) for PR #3449 on `fix/3375-honest-user-agent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/county_municipality_websites.py`
- `packages/scrapers/src/scrapers/discovery/http_fetch.py`
- `packages/scrapers/src/scrapers/discovery/mayor_url_discovery.py`
- `packages/scrapers/src/scrapers/discovery/social_media_discovery.py`
- `packages/scrapers/src/scrapers/discovery/url_discovery_agent.py`
- `packages/scrapers/src/scrapers/discovery/website_youtube_search.py`
- `packages/scrapers/tests/test_discovery_user_agent_3375.py`
- `scripts/datasources/jurisdiction_pilot/scrape_priority_states.py`
- `scripts/datasources/jurisdiction_pilot/website_civicplus_meetings.py`
- `tests/test_county_municipality_websites.py`
- `tests/test_shelby_civicplus_commission.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `f48db030bd65`.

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
