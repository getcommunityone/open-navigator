---
pr: 2019
branch: fix/2018-wheeling-website
title: "fix(data): Wheeling, WV uses wheelingwv.gov, and the channel search reads curated website overrides first"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: b9ab916c2e38d1fe92077f3835d81f5e9a07447f
verdict: approve
---

# PR Review: fix(data): Wheeling, WV uses wheelingwv.gov, and the channel search reads curated website overrides first

## Summary

Automated review (#648) for PR #2019 on `fix/2018-wheeling-website`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/seeds/jurisdiction_website_url_overrides.csv`
- `packages/scrapers/src/scrapers/youtube/rescan_homepage_channels.py`
- `packages/scrapers/tests/test_rescan_homepage_channels.py`

## CI Status

See the PR checks on `b9ab916c2e38`.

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
