---
pr: 5898
branch: fix/5893-batch-jobs-saved-last-at
title: "fix(batch-jobs): keep saved stage last_at timestamps visible"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 32cc27f98addfe40bf033ad7703441ebbcd5a2b1
verdict: approve
---

# PR Review: fix(batch-jobs): keep saved stage last_at timestamps visible

## Summary

Automated review (#648) for PR #5898 on `fix/5893-batch-jobs-saved-last-at`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/batch/DiscoverPaceDetails.test.tsx`
- `web_app/src/components/batch/discoverPaceLogic.ts`
- `web_app/src/pages/BatchJobStatusPage.tsx`
- `web_docs/docs/development/batch-load-tab.md`

## CI Status

See the PR checks on `32cc27f98add`.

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
