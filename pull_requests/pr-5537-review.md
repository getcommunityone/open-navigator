---
pr: 5537
branch: fix/5536-no-account-in-console
title: "fix(auth): the reader's email and name are no longer written to the browser console"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: 25b07c27e047c6d7d6f045d896d268ae5c316a60
verdict: approve
---

# PR Review: fix(auth): the reader's email and name are no longer written to the browser console

## Summary

Automated review (#648) for PR #5537 on `fix/5536-no-account-in-console`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/contexts/noAccountInConsole.test.ts`

## CI Status

See the PR checks on `25b07c27e047`.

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
