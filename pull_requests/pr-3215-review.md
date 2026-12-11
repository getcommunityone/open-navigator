---
pr: 3215
branch: feat/2046-upcoming-place-coords
title: "feat(api): upcoming meetings carry jurisdiction_id, latitude and longitude (#2046)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 651f97fbfc300e0324fa28c4558cd629165cad72
verdict: approve
---

# PR Review: feat(api): upcoming meetings carry jurisdiction_id, latitude and longitude (#2046)

## Summary

Automated review (#648) for PR #3215 on `feat/2046-upcoming-place-coords`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_upcoming.py`
- `tests/test_api_topic_upcoming.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-upcoming.md`

## CI Status

See the PR checks on `651f97fbfc30`.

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
