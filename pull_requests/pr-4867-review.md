---
pr: 4867
branch: fix/4866-search-preview-local-laws
title: "fix(search): preview city filter, meeting snippet, and hide Local laws during keyword search"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
verdict: approve-with-nits
---

# PR Review: fix(search): preview city filter, meeting snippet, and hide Local laws during keyword search

## Summary

Fixes three bugs in `web_app/src/pages/UnifiedSearch.tsx` discovered when searching `"oral health"` with `Alabama` and `Tuscaloosa` active:
1. Passes `selectedCity` to the search preview query (`queryKey` and `params.city`) so the dropdown respects the active city filter.
2. Renders `result.description` under each meeting in the preview dropdown using the existing safe `highlightSnippet()` helper (clamped to 2 lines).
3. Steps `Local laws` (`legislation`) aside when `activeQuery` is set (matching the existing `dates` guard from #4268), so keyword searches do not show unrelated browse-only ordinances/resolutions.

## Scope of Change

- `web_app/src/pages/UnifiedSearch.tsx` (+12 / -4)

## CI Status

Pending on `16861d161` at review time. Frontend checks (`tsc`, Vitest) were not run locally because `node_modules` is not installed in this worktree.

## Findings

### 🔴 Blocking (Critical)

None. No neutrality, privacy, giving, or access-control rules affected. `highlightSnippet()` splits on `<mark>` markers and React-escapes text segments (no `dangerouslySetInnerHTML`).

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Decisions in the preview dropdown also return `description` snippets and could optionally render `highlightSnippet(result.description)` in a follow-up.
- Adding a unit test covering the `activeQuery` exclusion of `legislation` and preview `city` param would be nice once `node_modules` is available.

## Verdict

**approve-with-nits**
