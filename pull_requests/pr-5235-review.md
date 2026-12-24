---
pr: 5235
branch: fix/5193-screen-cleaned-quotes
title: "fix(topics): screen saved quotes again once their caption stamps are gone (#5193)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: 58c0295d490e90cecf56ec8847a2e9a44f58e440
verdict: approve
---

# PR Review: fix(topics): screen saved quotes again once their caption stamps are gone (#5193)

## Summary

Automated review (#648) for PR #5235 on `fix/5193-screen-cleaned-quotes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/sensitive_topic_evidence.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `tests/db/test_topic_quote_screen_after_stamps_5193.py`
- `web_docs/docs/development/transcript-caption-stamps.md`

## CI Status

See the PR checks on `58c0295d490e`.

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
