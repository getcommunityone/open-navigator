---
pr: 1860
branch: fix/1834-news-story-test
title: "fix(dbt): the news_story text test is written as a column-level expression, so it runs"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: f2e318499ae9dd0488da2b8c8386753ce5884294
verdict: approve
---

# PR Review: fix(dbt): the news_story text test is written as a column-level expression, so it runs

## Summary

Automated review (#648) for PR #1860 on `fix/1834-news-story-test`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_news_story.yml`

## CI Status

See the PR checks on `f2e318499ae9`.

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
