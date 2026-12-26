---
pr: 5371
branch: fix/5337-decision-place-and-email-counts
title: "fix(dbt,notify): rebuild int_civic__decision_place nightly and reconcile email counts (#5337)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 7ea76d753770d6fc0f4a2f5b0f3e4a6ebf3c8c94
verdict: approve
---

# PR Review: fix(dbt,notify): rebuild int_civic__decision_place nightly and reconcile email counts (#5337)

## Summary

Automated review (#648) for PR #5371 on `fix/5337-decision-place-and-email-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/tests/assert_item_interestingness_in_decision_place.sql`
- `packages/core-lib/src/core_lib/notify/editions.py`
- `packages/core-lib/tests/test_notify_editions_decision_fallback_5337.py`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `web_docs/docs/development/weekly-edition-design.md`

## CI Status

See the PR checks on `7ea76d753770`.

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
