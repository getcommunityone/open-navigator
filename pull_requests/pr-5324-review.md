---
pr: 5324
branch: fix/5306-topic-quotes-content-safety
title: "fix(api): exclude unsafe text from meetings-by-place topic quotes"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: github-actions
head_sha: f1ca4b6d9dc35a6c7811327111200715d3dce9e8
verdict: approve
---

# PR Review: fix(api): exclude unsafe text from meetings-by-place topic quotes

## Summary

Automated review (#648) for PR #5324 on `fix/5306-topic-quotes-content-safety`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_topic_meetings_by_place.py`

## CI Status

See the PR checks on `f1ca4b6d9dc3`.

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
