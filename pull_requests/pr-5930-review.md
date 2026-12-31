---
pr: 5930
branch: fix/5928-christmas-eve-not-a-name
title: "fix(news): \"Christmas Eve\" is a holiday, not a person's name (#5928)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 51d1273a8a3deae373aa3ee0450ebaec4628a704
verdict: approve
---

# PR Review: fix(news): "Christmas Eve" is a holiday, not a person's name (#5928)

## Summary

Automated review (#648) for PR #5930 on `fix/5928-christmas-eve-not-a-name`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/news_gate.sql`
- `dbt_project/seeds/news_non_person_names.csv`
- `dbt_project/tests/assert_news_gate_known_answers.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/db/test_local_news_nightly_5673.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `51d1273a8a3d`.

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
