---
pr: 5844
branch: fix/5823-public-works-news
title: "fix(news): town news takes stories about public works and services (#5823)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 1fc2e8f634a0930f0d8f0843e967f1bd0acdf6e0
verdict: approve
---

# PR Review: fix(news): town news takes stories about public works and services (#5823)

## Summary

Automated review (#648) for PR #5844 on `fix/5823-public-works-news`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/local_public_service_headline.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `dbt_project/models/marts/place_local_news.sql`
- `pull_requests/pr-5844-review.md`
- `tests/db/test_local_news_nightly_5673.py`
- `web_docs/docs/data-sources/local-news-nightly.md`

## CI Status

See the PR checks on `1fc2e8f634a0`.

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
