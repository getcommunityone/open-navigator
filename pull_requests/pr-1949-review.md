---
pr: 1949
branch: fix/1308-ended-session-bills-not-pending
title: "fix(dbt): close superseded regular sessions and catch VA/NV chapter enactment wording"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: c55bb29d921d2f48b623653f1721651abd29f49d
verdict: approve
---

# PR Review: fix(dbt): close superseded regular sessions and catch VA/NV chapter enactment wording

## Summary

Automated review (#648) for PR #1949 on `fix/1308-ended-session-bills-not-pending`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_bills__session_span.sql`
- `dbt_project/models/marts/topic_legislation_bill.sql`
- `dbt_project/tests/assert_topic_legislation_bill_no_ended_session_pending.sql`
- `tests/db/test_topic_legislation_status_1308.py`
- `web_docs/docs/development/topic-legislation-map.md`

## CI Status

See the PR checks on `c55bb29d921d`.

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
