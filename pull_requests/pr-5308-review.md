---
pr: 5308
branch: fix/5298-news-detail-name-gate
title: "fix(api): the news story page runs the same gates as the news list"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: 842232f4d8d1e84cc5c1610f49ff779111183146
verdict: approve
---

# PR Review: fix(api): the news story page runs the same gates as the news list

## Summary

Automated review (#648) for PR #5308 on `fix/5298-news-detail-name-gate`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/news.py`
- `tests/test_api_news.py`
- `web_docs/docs/data-sources/internet-archive-local-news.md`

## CI Status

See the PR checks on `842232f4d8d1`.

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
