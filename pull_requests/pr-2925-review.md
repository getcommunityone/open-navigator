---
pr: 2925
branch: fix/2918-recorded-meeting-place-id
title: "fix(dbt): recorded meetings from Open Publica and LocalView carry their place id"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: a7c0ef4e8e7ef9c770b4ed3803c842277d9b12c5
verdict: approve
---

# PR Review: fix(dbt): recorded meetings from Open Publica and LocalView carry their place id

## Summary

Automated review (#648) for PR #2925 on `fix/2918-recorded-meeting-place-id`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/models/marts/recorded_meeting_year.sql`

## CI Status

See the PR checks on `a7c0ef4e8e7e`.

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
