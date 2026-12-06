---
pr: 1867
branch: feat/1830-podcast-candidates
title: "feat(ingestion): pick civic podcast shows from the Podcast Index weekly download"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 5be33d261cd2a4ad89a528390518b9b9c60e3efb
verdict: approve
---

# PR Review: feat(ingestion): pick civic podcast shows from the Podcast Index weekly download

## Summary

Automated review (#648) for PR #1867 on `feat/1830-podcast-candidates`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/news/podcasts.py`
- `packages/ingestion/tests/test_news_podcasts.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `5be33d261cd2`.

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
