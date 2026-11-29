---
pr: 1558
branch: fix/1552-fast-straight-drill
title: "fix(stories): zoom the map on screen straight into the clicked place, then switch"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(stories): zoom the map on screen straight into the clicked place, then switch

## Summary

This PR replaces the swirling 900 ms zoom and the #1195 canvas box morph with one straight, quick drill. On a click, the map already on screen zooms into the clicked state or county (380 ms), then the page switches, so the drill no longer waits for the next map's data. The home place control uses the same straight path at 450 ms.

The reviewer found two Important issues, both fixed in the follow-up commit:
- a double click during the zoom fired the switch twice;
- the 2.5 s restore could write back a stale frame on a map that stays mounted.

The unused cross-page handoff was also removed. The remaining nits are cosmetic. Approve with nits.

## Scope of Change

- Files changed: 13 (web_app, web_docs). Net about −80 lines: the morph is gone, and the helpers and tests were added.

## CI Status

| Check | Status |
|---|---|
| Required checks | pending on the fix commit (local: `tsc` clean, vitest 1117 passed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

All four are clean. The change is UI motion only, with no data, no network and no storage.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

Both are fixed in the review-fix commit.

1. **A double click, tap or Enter during the 380 ms zoom ran the drill twice** (`utils/heroZoom.ts`, `drillThen`).
   - Effect: duplicate navigation or history entries, or an ambiguous target.
   - Fix: a module-level `drilling` guard ignores new drills until the switch has run.
2. **The `zoomTo` restore used the start viewBox after 2.5 s** (`utils/heroZoom.ts`).
   - Effect: on a map that survives the switch (a town drill on a county map that stays mounted), the zoomed frame stayed for 2.5 s, then could overwrite a newer frame.
   - Fix: `zoomTo` returns `restore`, which `drillThen` runs two frames after the switch. It only resets the viewBox if it still holds the zoom's landing frame, then clears `data-hero-zoom`.

### 🔵 Nits / suggestions (Minor)

1. **Fixed:** `useMapZoom`'s 15 s `lastShown` handoff had no consumer, since only the home hero uses the hook, and it could zoom from a stale frame on a return to home. It was removed.
2. **Open:** a state click on the zoomed state outline (`StoryStatesMap`, `path[data-state]`, no rects) switches without a zoom. This is graceful but not the same motion.
3. **Open:** `crossfade` is listed in the `useMapZoom` effect dependencies. It is constant per caller, so this is harmless.
4. **Open:** a county with no boxes (rings only) falls back to an instant switch.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1552 has all four parts |
| Conventional Commits | ✅ | Interim "wip" commits are squashed away |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | Drills still switch through the same URL and scope callbacks, after the zoom |
| Docs | ✅ | `data-stories.md` #1552 section |
| Tests | ✅ | `heroZoom.test.ts`: straight path, ease, `widen`, `groupFrame` |

## Test Coverage

- Unit tests for the camera path and the frame helpers. The component wiring was checked in a headless browser on all four drill paths: story National → TX, TX → United States, home state click, home county click.

## Verdict

**approve-with-nits.** Merge when the required checks are green on the latest commit.
