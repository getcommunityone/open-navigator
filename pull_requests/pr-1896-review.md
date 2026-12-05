---
pr: 1896
branch: fix/1629-social-follows-allow-tag
title: "fix(social): migration 117 lets social_follows store tag follows"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 9ea0f3f81865a6706718d01c18e3b945f97551a2
verdict: approve
---

# PR Review: fix(social): migration 117 lets social_follows store tag follows

## Summary

Automated review (#648) for PR #1896 on `fix/1629-social-follows-allow-tag`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/models.py`
- `packages/hosting/scripts/neon/migrations/117_allow_tag_in_social_follows.sql`
- `tests/db/test_social_follows_tag_db.py`
- `web_docs/docs/development/social-follows.md`

## CI Status

See the PR checks on `9ea0f3f81865`.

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
