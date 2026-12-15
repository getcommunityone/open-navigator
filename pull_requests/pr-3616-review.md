---
pr: 3616
branch: fix/3504-normalize-jurisdiction-regex
title: "fix(dbt): use single backslashes in normalize_jurisdiction_label_for_match"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 740f71fd0c532d703f66d85ab32616e43b0b2de6
verdict: approve
---

# PR Review: fix(dbt): use single backslashes in normalize_jurisdiction_label_for_match

## Summary

Automated review (#648) for PR #3616 on `fix/3504-normalize-jurisdiction-regex`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/normalize_jurisdiction_label_for_match.sql`
- `dbt_project/tests/assert_normalize_jurisdiction_label_for_match.sql`

## CI Status

See the PR checks on `740f71fd0c53`.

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
