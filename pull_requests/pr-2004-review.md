---
pr: 2004
branch: fix/1449-topic-map-yoy-counts
title: "fix(topics): count /states and /places from topic_meeting_year to match /yoy"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: c32fdf6d229c80d46573e8c2416d41cc5d497e17
verdict: approve
---

# PR Review: fix(topics): count /states and /places from topic_meeting_year to match /yoy

## Summary

Automated review (#648) for PR #2004 on `fix/1449-topic-map-yoy-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_topic_places.py`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `c32fdf6d229c`.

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
