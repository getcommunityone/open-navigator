---
pr: 5604
branch: fix/5603-excluded-news-sources
title: "fix(news): stories from a hate site are never served as news"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: bca0fcf7a01ce8ad486a8c4601d7731bf2eb896f
verdict: approve
---

# PR Review: fix(news): stories from a hate site are never served as news

## Summary

Automated review (#648) for PR #5604 on `fix/5603-excluded-news-sources`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `api/routes/place_public_safety.py`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/news_story.sql`
- `dbt_project/seeds/news_excluded_source.csv`
- `dbt_project/seeds/schema.yml`
- `dbt_project/tests/assert_news_story_no_excluded_source.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-paste-refresh.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `bca0fcf7a01c`.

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
