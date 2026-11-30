---
pr: 1597
branch: fix/1596-all-topics-labels
title: "fix(web_app): wrap long topic names and label count ticks on Browse all topics"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: github-actions
head_sha: 71e6b7de596b72426cf5aa021a486cff7a55005e
verdict: approve
---

# PR Review: fix(web_app): wrap long topic names and label count ticks on Browse all topics

## Summary

Automated review (#648) for PR #1597 on `fix/1596-all-topics-labels`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/stance/DumbbellRows.tsx`
- `web_app/src/components/stance/DumbbellRowsWide.test.tsx`
- `web_app/src/pages/BrowseAllTopics.tsx`
- `web_app/src/utils/topicsYoy.test.ts`
- `web_app/src/utils/topicsYoy.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `71e6b7de596b`.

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
