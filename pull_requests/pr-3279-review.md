---
pr: 3279
branch: perf/2539-topic-places-fast
title: "perf(api): topic places read in parallel and cached 15 min (#2539)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: fc3c35ab908a6ec5ef092214414080ab9b228742
verdict: approve
---

# PR Review: perf(api): topic places read in parallel and cached 15 min (#2539)

## Summary

Automated review (#648) for PR #3279 on `perf/2539-topic-places-fast`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_topic_places.py`
- `web_docs/docs/development/topic-map-public-comment.md`

## CI Status

See the PR checks on `fc3c35ab908a`.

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
