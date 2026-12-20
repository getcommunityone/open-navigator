---
pr: 4942
branch: fix/4880-dumbbell-accessible-names
title: "fix(a11y): match browse-topics dumbbell accessible names to visible row text"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: github-actions
head_sha: 4fd16b3b134dfbdbe5530e7d200f7c513b990c4d
verdict: approve
---

# PR Review: fix(a11y): match browse-topics dumbbell accessible names to visible row text

## Summary

Automated review (#648) for PR #4942 on `fix/4880-dumbbell-accessible-names`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/DumbbellRows.tsx`
- `web_app/src/components/stance/DumbbellRowsLinks.test.tsx`
- `web_app/src/components/stance/DumbbellRowsWide.test.tsx`
- `web_app/src/pages/BrowseAllTopics.tsx`
- `web_app/src/utils/topicsYoy.test.ts`
- `web_app/src/utils/topicsYoy.ts`

## CI Status

See the PR checks on `4fd16b3b134d`.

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
