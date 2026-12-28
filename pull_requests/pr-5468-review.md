---
pr: 5468
branch: test/5467-pin-admin-menu-and-routes
title: "test(web_app): pin the admin entry, the route list and a runner for the browser checks (#5467)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: github-actions
head_sha: bf6e18c74c74bd1a5b8caf2681a76a4828f75c97
verdict: approve
---

# PR Review: test(web_app): pin the admin entry, the route list and a runner for the browser checks (#5467)

## Summary

Automated review (#648) for PR #5468 on `test/5467-pin-admin-menu-and-routes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/e2e/run-checks.mjs`
- `web_app/package.json`
- `web_app/src/App.routes.test.ts`
- `web_app/src/components/SiteHeader.admin.test.ts`
- `web_app/src/pages/Settings.admin.test.tsx`
- `web_docs/docs/development/new-layout-plan.md`

## CI Status

See the PR checks on `bf6e18c74c74`.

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
