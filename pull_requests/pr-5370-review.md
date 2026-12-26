---
pr: 5370
branch: fix/5369-dc-localview-copy-test
title: "fix(dbt): respect deduplicated copies in assert_data_center_mentions_include_localview_2931"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 88311f271686a5873c1a1d0da6a09aaef6483d69
verdict: approve
---

# PR Review: fix(dbt): respect deduplicated copies in assert_data_center_mentions_include_localview_2931

## Summary

Automated review (#648) for PR #5370 on `fix/5369-dc-localview-copy-test`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql`
- `tests/db/test_data_center_localview_copy_5369.py`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `88311f271686`.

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
