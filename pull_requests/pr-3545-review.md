---
pr: 3545
branch: perf/3542-web-auth-header-staletime
title: "perf(web): signed-in visitors share the cache, and the browser stops polling"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: d64f927de2b5df9671d3d22b101a4f4dd4a1a1c5
verdict: approve
---

# PR Review: perf(web): signed-in visitors share the cache, and the browser stops polling

## Summary

Automated review (#648) for PR #3545 on `perf/3542-web-auth-header-staletime`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/DeploymentPanel.tsx`
- `web_app/src/components/batch/DataSourcesPanel.tsx`
- `web_app/src/contexts/AuthContext.tsx`
- `web_app/src/lib/api.ts`
- `web_app/src/lib/authUserCache.test.ts`
- `web_app/src/lib/authUserCache.ts`
- `web_app/src/lib/needsAuth.test.ts`
- `web_app/src/main.tsx`
- `web_app/src/pages/FacebookMeetingsAdminPage.tsx`
- `web_app/src/pages/WebsiteLookupAdminPage.tsx`
- `web_docs/docs/development/rate-limits.md`

## CI Status

See the PR checks on `d64f927de2b5`.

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
