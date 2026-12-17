---
pr: 4262
branch: fix/4251-private-signup-table
title: "fix(hosting): keep the newsletter sign-up table private everywhere the list is kept"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: d22fd2eb6b0f0526878d6a5c489fa06937cb57c6
verdict: approve
---

# PR Review: fix(hosting): keep the newsletter sign-up table private everywhere the list is kept

## Summary

Automated review (#648) for PR #4262 on `fix/4251-private-signup-table`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `Makefile`
- `packages/hosting/scripts/neon/migrations/119_revoke_public_reader_runtime_tables.sql`

## CI Status

See the PR checks on `d22fd2eb6b0f`.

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
