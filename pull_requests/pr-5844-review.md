---
pr: 5844
branch: fix/5823-public-works-news
title: "fix(news): town news takes stories about public works and services (#5823)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: ed578d9552d040d890f9c7eea0c8f7146de0d553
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
- `web_docs/docs/data-sources/local-news-nightly.md`

## CI Status

See the PR checks on `ed578d9552d0`.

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
