---
pr: 4515
branch: fix/4514-launch-check-timeout
title: "fix(batch-jobs): the Run buttons never show when the launch check takes over 10 seconds"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 310c68c4fb1d5349fbefbc72a580b1487011f51a
verdict: approve
---

# PR Review: fix(batch-jobs): the Run buttons never show when the launch check takes over 10 seconds

## Summary

Automated review (#648) for PR #4515 on `fix/4514-launch-check-timeout`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/api/batchJobs.ts`
- `web_app/src/api/launchStatusTimeout.test.ts`

## CI Status

See the PR checks on `310c68c4fb1d`.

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
