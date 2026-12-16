---
pr: 4124
branch: fix/4118-gethelphere-window
title: "fix(web_app): keep the Get help here test from loading leaflet"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (no nested subagent)
verdict: approve
---

# PR Review: fix(web_app): keep the Get help here test from loading leaflet

## Summary

`GetHelpHere.test.tsx` renders the section with `renderToStaticMarkup`. That starts a lazy import of `HelpMap`, and `HelpMap` loads Leaflet, which reads `window` while the module is loading. The test runner has no DOM, so that import can finish after the assertions and make Vitest exit 1. The test now mocks `HelpMap` and waits for the import to settle as that mock, passing the props the real component's type requires. The section still shows `data-help-pins` from its own wrapper. This is a test-only change. Verdict: approve.

## Scope of Change

- Files changed: 1 code file (`web_app/src/components/place/GetHelpHere.test.tsx`, +8 / -1). This review file is the other change.
- Areas touched: web_app
- Commits:
  - `3120da215` fix(web_app): keep the Get help here test from loading leaflet
  - `a28d7089a` fix(web_app): give the mocked help map the props its type requires
- Range reviewed: `b2364a3cb..a28d7089a` (code). `29f5b4b31` is the bot's stub review of that same code.

## CI Status

Snapshot of head `29f5b4b31` (run 49854807195), which contains the type fix. Not re-checked after this review commit.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| Docker Build Test | skipping |

An earlier run on `3120da215` failed Frontend Build and API Types with `TS2554` (`map.default()` called with no props). `a28d7089a` passes the props, and `npx tsc --noEmit` in `web_app` passed locally after that.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff adds a mock and a type-correct call. No keys, tokens, or cookies.
- Fabricated data: clean. No served path changed. The rows this test already used stay inside the test.
- Personal data: clean. No addresses, locations, or people are stored or logged.
- Privacy and data ethics: clean. No scraper, contact, or sensitive-trait change.
- Destructive or bulky data: clean. No cache, warehouse, or data file changes.

## Strengths

- The mock is the fix the issue names: the test never evaluates Leaflet.
- The import is awaited inside the test, so a real `HelpMap` load would fail the test instead of failing the process afterwards.
- The call matches `HelpMap`'s props, which is what `tsc` checks.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/4118-gethelphere-window`. PR says `Closes #4118`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | Pass | Both code commits use `fix(web_app):`. |
| No fabricated data | Pass | Test-only. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No SQL. |
| Naming | Pass | No new tables. |
| Keys | Pass | No new models. |
| Calendar years | Pass | No year fields. |
| Scope label matches filter | Pass | Not a scoped page. |
| Match evidence | Pass | Not a filtered tile. |
| Docs | Pass | Reader-facing behavior does not change. No docs page. |
| Telemetry and logging | Pass | No new logging. |
| Tests | Pass | The regression is in `GetHelpHere.test.tsx`. |
| Shared libraries | Pass | `packages/` not touched. |

## Test Coverage

`vitest run src/components/place/GetHelpHere.test.tsx`: 13 passed, 20 runs in a row, no unhandled error, after the props fix. `npx tsc --noEmit` in `web_app` passed. No Python or dbt tests apply.

## Verdict

approve. Nothing has to change before merge. Merge still waits on required checks for whatever head includes this review file.
