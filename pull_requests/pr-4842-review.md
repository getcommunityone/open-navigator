---
pr: 4842
branch: perf/3479-yoy-has-story-exists
title: "perf(api): replace topic_yoy live_ids seq scan with EXISTS (#3479)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: b4c5894a91afae6f7e6d4eea2b494a417fa9b772
verdict: approve
---

# PR Review: perf(api): replace topic_yoy live_ids seq scan with EXISTS (#3479)

## Summary

Automated review (#648) for PR #4842 on `perf/3479-yoy-has-story-exists`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_yoy.py`
- `tests/test_api_topic_yoy.py`
- `web_docs/docs/development/home-topic-request-budget.md`

## CI Status

See the PR checks on `b4c5894a91af`.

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
