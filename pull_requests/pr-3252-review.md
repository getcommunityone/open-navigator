---
pr: 3252
branch: fix/3211-news-gate-place-names
title: "fix(news): a given name inside a county name no longer fires the name gate (#3211)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: ee5c308b1b8c5b5fbdb89b1f274b30720ccea4ad
verdict: approve
---

# PR Review: fix(news): a given name inside a county name no longer fires the name gate (#3211)

## Summary

Automated review (#648) for PR #3252 on `fix/3211-news-gate-place-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `dbt_project/macros/news_gate.sql`
- `dbt_project/tests/assert_news_gate_known_answers.sql`
- `packages/core-lib/src/core_lib/privacy/news_gate.py`
- `tests/test_api_news.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `ee5c308b1b8c`.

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
