---
pr: 2028
branch: fix/1543-search-drawer-scope
title: "fix(search): preserve live Search query and scope when opening header filters during route transition"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: da348ab67969000c4a378925363e66804982af97
verdict: approve
---

# PR Review: fix(search): preserve live Search query and scope when opening header filters during route transition

## Summary

Automated review (#648) for PR #2028 on `fix/1543-search-drawer-scope`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/SiteHeader.tsx`
- `web_app/src/utils/navActive.test.ts`
- `web_app/src/utils/navActive.ts`

## CI Status

See the PR checks on `da348ab67969`.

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
