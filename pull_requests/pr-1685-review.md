---
pr: 1685
branch: fix/1684-gdelt-dropped-connection
title: "fix(ingestion): try a dropped GDELT connection once more, and stop cleanly"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: github-actions
head_sha: b6abb78b1c1a8d9b4e224371ae05bb9c6fa8e763
verdict: approve
---

# PR Review: fix(ingestion): try a dropped GDELT connection once more, and stop cleanly

## Summary

Automated review (#648) for PR #1685 on `fix/1684-gdelt-dropped-connection`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/news/gdelt_gkg.py`
- `packages/ingestion/tests/test_news_gdelt_gkg.py`
- `web_docs/docs/development/news-podcast-linking-design.md`

## CI Status

See the PR checks on `b6abb78b1c1a`.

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
