---
pr: 1785
branch: feat/1784-news-place-leads
title: "feat(data): tie news stories to places and list the places our crawls don't cover"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: 34c65380062e9290c01d236caa320f74d68d476d
verdict: approve
---

# PR Review: feat(data): tie news stories to places and list the places our crawls don't cover

## Summary

Automated review (#648) for PR #1785 on `feat/1784-news-place-leads`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `dbt_project/models/intermediate/_schema_int_news_item__place.yml`
- `dbt_project/models/intermediate/int_news_item__place.sql`
- `dbt_project/models/marts/_schema_news_item.yml`
- `dbt_project/models/marts/news_item.sql`
- `dbt_project/models/marts/news_item_jurisdiction.sql`
- `dbt_project/models/marts/news_place_lead.sql`
- `dbt_project/models/staging/_schema_stg_news_item.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_news_item.sql`
- `dbt_project/seeds/news_meeting_term.csv`
- `dbt_project/seeds/schema.yml`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `34c65380062e`.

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
