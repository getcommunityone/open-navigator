---
pr: 4349
branch: fix/4346-false-stalled
title: "fix(batch-jobs): the page no longer calls running jobs stalled"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator, with an independent read-only reviewer
verdict: approve
---

# PR Review: fix(batch-jobs): the page no longer calls running jobs stalled

## Summary

The header names jobs running outside the page, and no longer judges jobs by saved numbers.

## Scope of Change

- Areas touched: web_app, web_docs
- Range reviewed: `origin/main..e6ffcf34e`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets, fabricated data, personal data, destructive data: clean

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

Both fixed on the branch:
- Run all was enabled while saved numbers still showed a running batch.
- "Checking…" never ended when the new count failed; it now says "Couldn't check".

Left as is: the page's own header text has no component test, only its helpers do. Not checked in a browser (admin sign-in).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | filed under OPS-12.2 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Docs with the change | yes | |

## Test Coverage

`tsc --noEmit` clean; 13 helper tests passed.

## Verdict

**approve**: merge when required CI is green.
