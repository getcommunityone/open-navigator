---
pr: 1966
branch: fix/1669-news-raw-no-description
title: "fix(dc): news item raw keeps named metadata, never the feed description"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 4333cf69a9a6ea76a91af28ecfd810087d8077bd
verdict: approve
---

# PR Review: fix(dc): news item raw keeps named metadata, never the feed description

## Summary

Automated review (#648) for PR #1966 on `fix/1669-news-raw-no-description`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/ingestion/src/ingestion/data_centers/community_events.py`
- `packages/ingestion/tests/test_community_events.py`
- `web_docs/docs/development/data-center-community-meetings.md`

## CI Status

See the PR checks on `4333cf69a9a6`.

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
