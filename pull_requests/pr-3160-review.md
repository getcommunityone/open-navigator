---
pr: 3160
branch: fix/3071-escape-keeps-story
title: "fix(web): Escape with the ⓘ open closes only the ⓘ, not the story (#3071)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
verdict: approve-with-nits
---

# PR Review: fix(web): Escape with the ⓘ open closes only the ⓘ, not the story (#3071)

## Summary

While the ⓘ panel is open, `HowCalculated` marks it with `data-keeps-escape-open`. `StoryClose`'s capture-phase Escape
handler returns early whenever that marker is present anywhere in the document (`infoPanelKeepsEscape`), so the
panel's own `document` keydown handler closes the panel and the story stays. With the panel closed, Escape closes the
story as before.

## Scope of Change

`HowCalculated.tsx` (+2), `StoryClose.tsx` (+6), `StoryClose.test.tsx` (new) and `web_docs/docs/guides/data-stories.md`.

## CI Status

Required checks were running at review time; merge waits for them. Agent run: vitest `src/components/stance` 451 of
451 passed, and `tsc --noEmit` is clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

All clean (UI keyboard handling only).

## Verification

- The marker is on the portal element rendered only under `open && ...` (`HowCalculated.tsx:120-129`), so it exists only
  while the panel is open.
- `StoryClose` returns without `preventDefault`/`stopPropagation`, so the panel's handler (`HowCalculated.tsx:87,94`,
  `if (e.key === 'Escape') setOpen(false)`) still runs.
- Checking the document rather than `activeElement` covers a tap inside the panel moving focus to body, as the issue's
  Contract asks.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. The test checks `infoPanelKeepsEscape` against a stub document. The repo has no DOM test environment (no jsdom or
   happy-dom), so no test proves the open panel carries the marker. A headless check (open the ⓘ on
   `/stories/data-centers`, press Escape, the path stays) after merge would close that gap.

## Verdict

**approve-with-nits**
