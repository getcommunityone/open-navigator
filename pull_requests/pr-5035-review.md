---
pr: 5035
branch: fix/5033-macon-bibb-place-local-news
title: "fix(news): match hyphenated city-county names in place_local_news"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 622782336b6da535e3d73f039245f44c1bbf8498
verdict: approve
---

# PR Review: fix(news): match hyphenated city-county names in place_local_news

## Summary

Automated review (#648) for PR #5035 on `fix/5033-macon-bibb-place-local-news`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/place_local_news.sql`

## CI Status

See the PR checks on `622782336b6d`.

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
