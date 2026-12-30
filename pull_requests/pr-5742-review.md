---
pr: 5742
branch: feat/5702-reels-topic-since-2025
title: "feat(reels): set topic_minute_since default to 2025-01-01 (#5702)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: 582931e31824bee32ead59d5b9fc2915170d8351
verdict: approve
---

# PR Review: feat(reels): set topic_minute_since default to 2025-01-01 (#5702)

## Summary

Automated review (#648) for PR #5742 on `feat/5702-reels-topic-since-2025`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_reel_topic_clip.yml`
- `dbt_project/models/intermediate/int_topic_busiest_minute.sql`
- `tests/test_reel_topic_rules_5698.py`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `582931e31824`.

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
