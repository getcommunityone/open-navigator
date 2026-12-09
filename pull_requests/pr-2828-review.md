---
pr: 2828
branch: fix/2820-place-picker-state-dropdown
title: "fix(web_app): place picker picks a state with the dropdown, in place of the All of [state] button"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: coordinator (Claude Code), against .claude/review-rubric.md
head_sha: see branch head
verdict: approve
---

# PR Review: place picker picks a state with the dropdown

## Summary

Closes #2820. The "Choose a place" dialog loses the "All of [state]" button and the "Or pick a state" heading. The state
dropdown takes the button's place, and the choices move into a tested `PlaceChoices` component.

## Scans
- **Secrets, personal data, fabricated data, destructive changes:** none.

## Checks
- vitest: 9 passed; `tsc --noEmit` clean; `npm run build` passes; browser screenshot checked.

## Rules
- **UX "simple first" (AGENTS.md):** one control per choice. ✅
- **Accessibility:** the dropdown keeps a name (`aria-label="State"`) without its visible label. ✅
- **Behaviour:** picking a state still calls `onApply(code, null)`; props are unchanged. ✅

## Findings

None.
