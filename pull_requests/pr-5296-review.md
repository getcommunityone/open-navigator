---
pr: 5296
branch: fix/5295-news-name-filter-business-names
title: "fix(news): let reviewed business and building names through the name filter"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 52fd70734a76048de81a1d6a5d41542faeafb782
verdict: approve
---

# PR Review: fix(news): let reviewed business and building names through the name filter

## Summary

Automated review (#648) for PR #5296 on `fix/5295-news-name-filter-business-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/macros/news_gate.sql`
- `dbt_project/models/marts/_schema_place_local_news.yml`
- `dbt_project/seeds/news_non_person_names.csv`
- `dbt_project/seeds/schema.yml`
- `dbt_project/tests/assert_news_gate_known_answers.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-podcast-linking-design.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `52fd70734a76`.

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
