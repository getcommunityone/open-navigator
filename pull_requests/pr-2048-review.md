---
pr: 2048
branch: fix/1998-event-policy-decision-future-date
title: "fix(data): guard out-of-range event dates and assert event_policy_decision dates valid"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 0f4368add03fdd2b18481749546b83282624438e
verdict: approve
---

# PR Review: fix(data): guard out-of-range event dates and assert event_policy_decision dates valid

## Summary

Automated review (#648) for PR #2048 on `fix/1998-event-policy-decision-future-date`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/event_youtube_with_jurisdiction.sql`
- `dbt_project/tests/assert_event_policy_decision_event_date_valid.sql`
- `packages/llm/src/llm/gemini/transcript_cache_paths.py`
- `tests/db/test_event_policy_decision_dates_1998.py`
- `tests/test_meeting_date_from_title.py`

## CI Status

See the PR checks on `0f4368add03f`.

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
