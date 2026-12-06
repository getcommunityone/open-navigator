---
pr: 2024
branch: fix/2023-crawl-captions-api-only
title: "fix(ingestion): the news-lead crawl fetches captions with the caption API only"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: f89929205b75e713e3fcd923be67c241d982a2c7
verdict: approve
---

# PR Review: fix(ingestion): the news-lead crawl fetches captions with the caption API only

## Summary

Automated review (#648) for PR #2024 on `fix/2023-crawl-captions-api-only`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/news/crawl_leads.py`
- `packages/ingestion/tests/test_news_crawl_leads.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `f89929205b75`.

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
