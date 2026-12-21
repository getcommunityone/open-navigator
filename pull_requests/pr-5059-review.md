---
pr: 5059
branch: fix/4878-cancelled-request-log
title: "fix(web): stop logging cancelled requests as timeouts"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: b3a6728fd1f13f24e8e1ffaf7f90a72311f12d7d
verdict: approve
---

# PR Review: fix(web): stop logging cancelled requests as timeouts

## Summary

Automated review (#648) for PR #5059 on `fix/4878-cancelled-request-log`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/lib/api.test.ts`
- `web_app/src/lib/api.ts`

## CI Status

See the PR checks on `b3a6728fd1f1`.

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
