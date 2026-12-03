---
pr: 1619
branch: dependabot/npm_and_yarn/apps/rag-chat-app/npm_and_yarn-3431bbf62e
title: "chore(deps): bump the npm_and_yarn group across 2 directories with 1 update"
author: dependabot[bot]
reviewed_at: 2026-12-02
reviewer: claude (agent /pr-review)
verdict: approve
---

# PR Review: chore(deps): bump react-router (npm_and_yarn group)

## Summary

These are patch-level bumps only:
- `react-router` 7.18.2 → 7.18.5 in `apps/rag-chat-app`.
- `react-router-dom` / `react-router` 7.18.2 → 7.18.7 in `web_app`, which also brings in transitive `set-cookie-parser` 2.7.2 → 2.7.3.

There are no other lockfile changes.

## Scope of Change

- `apps/rag-chat-app/package.json`, `package-lock.json`
- `web_app/package.json`, `package-lock.json`

## CI Status

Required checks green, including Frontend Build (TypeScript + Vite).

## Scans

No secrets or data changes. `web_docs` (Docusaurus) is not touched, so the known risk of out-of-sync `@docusaurus/*` versions from bulk npm audits does not apply.

## Findings

### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nit
None.

## Verdict

**approve**
