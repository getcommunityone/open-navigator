---
pr: 1995
branch: fix/1983-balance-needs-presence
title: "fix(dbt): a v4 balance reading counts only where the public spoke"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 80af1dfd739ebf37e27ad6e5fc23d785f90427d7
verdict: approve
---

# PR Review: fix(dbt): a v4 balance reading counts only where the public spoke

## Summary

Automated review (#648) for PR #1995 on `fix/1983-balance-needs-presence`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/proposition_place_summary.sql`
- `dbt_project/tests/assert_proposition_place_summary_balance_needs_public_presence.sql`
- `web_docs/docs/development/jev-topic-positions-design.md`

## CI Status

See the PR checks on `80af1dfd739e`.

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
