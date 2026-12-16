---
pr: 3694
branch: fix/1177-map-keys-skip
title: "fix(a11y): keep a keyboard map place when the pointer leaves"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(a11y): keep a keyboard map place when the pointer leaves

## Summary

A pointer leave on the three story maps was clearing the place the arrow keys had shown. The leave now keeps that place and still hides a card the pointer opened. `/home-original` and the not-found page each render one `<main id="main-content">`, so the skip link can land. A click still does not open the first card; that was already true. This is one part of #1177 (the axe-in-CI work stays open). Approve with nits.

## Scope of Change

- Files changed: 8 (+51 / -13, excluding generated files)
- Areas touched: web_app, web_docs
- Commits: `600e11f96` fix(a11y): keep a keyboard map place when the pointer leaves
- Range reviewed: `923879c00..600e11f96` (the merge of main is not part of the change)

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review |
| Documentation Build (Docusaurus) | pending at review |
| Backend Tests (Python) | pending at review |
| API Types (OpenAPI -> TypeScript) | pending at review |
| PR conventions | pending at review |

Local substitutes: `npx vitest run src/hooks/useMapKeyboard.test.tsx` (9 passed) and `npx tsc --noEmit` (exit 0).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, cookies, or credentialed URLs.
- Fabricated data in a served path: clean. No civic figures added. The accessibility page's existing announcement example was already there.
- Personal data: clean.
- Destructive or bulky data changes: clean. No cache, warehouse, or data files.

## Strengths

- The leave rule lives in one function, `pointerLeaveKeepsPlace`, and all three maps read it from a ref so a delayed hide still sees the latest keyboard state.
- A card the pointer opened still hides. A click still does not select the first area (`onFocus` returns when the focus follows a press; the existing test covers that).
- The skip link on `/home-original` and on a missing route moved focus to `main#main-content` in the browser. The home numbers-card rows stayed listed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `web_app/src/hooks/useMapKeyboard.test.tsx`: the new test checks the helper, not that each map calls it. The three leave handlers were read and do call it. A later edit could drop a call without failing this test.
- The home map stayed on its loading skeleton in the browser because the local API timed out those reads, so the pointer-leave path was not clicked through on the live map.
- A design-lab concept page that renders no `<main>` still shows a skip link that does nothing. `/home-original`, the not-found page, `Layout`, and `HomeV9` each have one.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1177-map-keys-skip`. PR says `Refs #1177`. Issue has Problem, Done when, Contract, Read first. Axe in CI stays on the issue. |
| Conventional Commits | Pass | `fix(a11y): ...` |
| No fabricated data | Pass | No served figures. |
| New Python in `packages/` | Pass | No Python. |
| dbt for transformations | Pass | No dbt. |
| Naming | Pass | Not a model change. |
| Keys | Pass | Not a model change. |
| Calendar years | Pass | No year column. |
| Scope label matches filter | Pass | No filter change. |
| Match evidence on filtered tiles | Pass | No filtered tiles. |
| Docs | Pass | `web_docs/docs/development/accessibility.md` records the leave rule and the new mains. |
| Telemetry and logging | Pass | No service change. |
| Tests | Pass | Helper regression. Click-does-not-open-a-card was already tested. |
| Shared libraries | Pass | No package change. |
| Home numbers card | Pass | Rows were still on the page. No row was removed. |

## Test Coverage

`npx vitest run src/hooks/useMapKeyboard.test.tsx` passed (9 tests), including `pointerLeaveKeepsPlace`. `npx tsc --noEmit` exited 0. In the browser, the skip link focused `main#main-content` on `/home-original` and on a missing route, and the home numbers-card labels were still there. The map itself did not finish loading against the local API. No pytest or dbt: those trees are untouched.

## Verdict

approve-with-nits. Nothing blocking. The nits are the helper-only test, the map that could not be clicked because the API timed out, and design-lab pages that still have no main.
