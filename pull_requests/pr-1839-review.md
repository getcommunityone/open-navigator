---
pr: 1839
branch: fix/1837-theme-map-states
title: "fix(api): topic maps fall back to the browse mart for CivicSearch themes"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 269c59b4e7331788880e06944e0a5e53fa82dedf
verdict: approve
---

# PR Review: fix(api): topic maps fall back to the browse mart for CivicSearch themes

## Summary

Automated review (#648) for PR #1839 on `fix/1837-theme-map-states`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `tests/test_api_story_map_quotes.py`

## CI Status

See the PR checks on `269c59b4e733`.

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
