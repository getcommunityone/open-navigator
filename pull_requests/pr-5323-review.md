---
pr: 5323
branch: fix/5309-news-detail-without-local-table
title: "fix(api): serve news_story detail when place_local_news is absent"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: b1f5b91ec4b22df4ca22bf2d4386ab2ea94fcebd
verdict: approve
---

# PR Review: fix(api): serve news_story detail when place_local_news is absent

## Summary

Automated review (#648) for PR #5323 on `fix/5309-news-detail-without-local-table`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `tests/test_api_news.py`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## CI Status

See the PR checks on `b1f5b91ec4b2`.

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
