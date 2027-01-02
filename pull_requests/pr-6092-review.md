---
pr: 6092
branch: fix/6090-my-block-signed-in
title: "fix(web_app): load My block for a signed-in reader (#6090)"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 2db234ae9362a0bd9fc26dc6d15f72c59e53365e
verdict: approve
---

# PR Review: fix(web_app): load My block for a signed-in reader (#6090)

## Summary

Automated review (#648) for PR #6092 on `fix/6090-my-block-signed-in`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/contexts/accountUser.test.ts`
- `web_app/src/contexts/accountUser.ts`

## CI Status

See the PR checks on `2db234ae9362`.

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
