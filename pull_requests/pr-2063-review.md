---
pr: 2063
branch: test/1604-related-bills-live-warehouse
title: "test(api): add live warehouse and real-Postgres tests for related_bills on meeting passages"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: ab55d77309a5521f8adfd78652003f6bf317418b
verdict: approve
---

# PR Review: test(api): add live warehouse and real-Postgres tests for related_bills on meeting passages

## Summary

Automated review (#648) for PR #2063 on `test/1604-related-bills-live-warehouse`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `tests/db/test_topic_related_bills_db_1604.py`
- `tests/test_api_topic_related_bills.py`

## CI Status

See the PR checks on `ab55d77309a5`.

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
