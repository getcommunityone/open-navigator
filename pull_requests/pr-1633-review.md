---
pr: 1633
branch: dependabot npm_and_yarn group (4 directories)
title: "chore(deps): bump the npm_and_yarn group across 4 directories with 5 updates"
author: dependabot[bot]
reviewed_at: 2026-12-03
reviewer: claude (agent /pr-review)
verdict: approve
---

# PR Review: chore(deps): npm_and_yarn group (4 directories)

## Summary

Lockfile-only patch/minor bumps; no `package.json` changes and no major-version jump:
- `apps/rag-chat-app`: cross-spawn 7.0.6 → 7.1.2
- `web_app`: cross-spawn 7.0.6 → 7.1.2, terser 5.51.2 → 5.51.4
- `web_app/policy-dashboards`: cross-spawn → 7.1.2, ws 8.21.0 → 8.23.1, terser → 5.51.4, node-forge 1.4.3 → 1.4.4 (drops one optional peer entry)
- `web_docs`: cross-spawn → 7.1.2, ws → 8.23.1, terser → 5.51.4, webpack-dev-middleware 7.4.5 → 7.4.6, webpack-dev-server 5.2.6 → 5.2.7 (not listed in the PR body)

## Scans

No secrets or data changes. **No `@docusaurus/*` package is touched**, so the known out-of-sync Docusaurus risk does not apply; Documentation Build passed.

## CI

All 4 required checks are green, and Docker Build Test passed.

## Findings

### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
- webpack-dev-server 5.2.7 rides along unlisted (transitive, dev-only).

## Verdict

**approve**
