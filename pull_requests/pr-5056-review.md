---
pr: 5056
branch: feat/5055-side-reasons-speaker-hover
title: "feat(home): show speakers and quotes on hover over pro/con reason titles (#5055)"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: agent
head_sha: a1f35d382
verdict: approve
---

# PR Review: feat(home): show speakers and quotes on hover over pro/con reason titles (#5055)

## Summary

Adds hover/focus speaker attribution previews (`data-reason-hover-speakers`) to `For` / `Against` reason cards in `web_app/src/components/home/SideReasons.tsx`, while preserving click-to-pin `<details>` behavior.

## Scope of Change

- `web_app/src/components/home/SideReasons.tsx`

## CI Status

Local verification passed:
- `vitest run src/components/home/sideReasons.test.tsx src/components/home/SidesKpiRow.test.tsx` (35/35 passed)
- `eslint src/components/home/SideReasons.tsx` (exit 0)

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data / personal data / destructive changes: none (reuses existing `"First L."` speaker rows)
- Nonprofit neutrality rules: unchanged (`For` / `Against` treated identically)

## Strengths

- Extracts `PeopleList` to eliminate duplicate markup between `<details>` and hover popover.
- Automatically hides the floating popover when `<details>` is opened so speakers are never duplicated.
- Handles both mouse hover and keyboard focus cleanly (`e.currentTarget.contains(e.relatedTarget)`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🟢 Nits (Minor)

- Consider adding a jsdom interaction test covering `mouseEnter` / `mouseLeave` and `onToggle` on a reason card.
