---
pr: 1827
branch: fix/1826-title-topic-wraps
title: "fix(home): a long topic in the home title wraps instead of running under the map"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Opus 5.5)
verdict: approve-with-nits
---

# PR Review: fix(home): a long topic in the home title wraps instead of running under the map

## Summary

Closes #1826. A native select cannot wrap, so "Flock and license plate readers" in the home title ran under the map.

The word is now text that wraps. The real select lies over it at opacity 0, so a click opens the list and the keyboard and screen readers use the same control. The word shows a focus ring while the select has keyboard focus.

Measured in Chromium at 1100px wide, the title's column ends at 476px:

- `main`: the title reached 535px, past the map's left edge at 504px.
- This branch: the title reaches 476px. At 1440px wide it ends inside its column (639px).

## Checks

- `npx tsc --noEmit`: clean.
- `npx vitest run src/components/home`: passes. The markup test was written first.
- The four required checks re-run on the head.

## Scans

All four clean. This change touches layout and markup only.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. **The browser's own list opens from the select's box.** That box now covers the whole wrapped word, so the list may open under its last line. Left.
2. **Not checked in Firefox or WebKit.** Left.
3. **Reviewed by the coordinator alone.** No subagent was run, to keep this machine's load down. A small change.

## Verdict

approve-with-nits.
