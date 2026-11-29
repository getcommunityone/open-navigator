---
pr: 1551
branch: fix/1550-home-state-zoom
title: "fix(home): replace the hero particle flight with a Data Explorer state zoom"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(home): replace the hero particle flight with a Data Explorer state zoom

## Summary

This PR removes every box (particle) flight that starts or lands on the home page:

- the hero's resting-box snapshots, taken on load, scroll, resize and place picks;
- the topic, place, Start, drill and state-click flights;
- the stories' Close/Done flights back to home.

It replaces them with the Data Explorer drill-down's camera flight. The new map's `viewBox` flies from the old map's frame (d3 `interpolateZoom`, cubic in-out, 900 ms). National → state flies in, state → National pulls back, and state → state or a city change crossfades.

The reviewer found two Important issues, and both were fixed on the branch: state → state did not crossfade, and the zoom played against a half-drawn grid. A headless browser probe confirmed both fixes, along with the related Minor ones. The verdict is approve-with-nits: CI must be green before merge, and the remaining nits are cosmetic.

## Scope of Change

- Files changed: 20 (+316 / -242, excluding this review file)
- Areas touched: web_app, web_docs
- Commits:
  - c1c8baff fix(home): replace the hero particle flight with a Data Explorer state zoom
  - 7eda8319 docs(web_docs): link the home zoom notes to #1550 instead of a custom heading id
  - d755d6be docs(pr-1551): auto-write rubric review [skip review]
  - 8eded563 fix(home): crossfade state switches and zoom only on a fully drawn map
- Range reviewed: `dae23ce1..5fbdbca4`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on 5fbdbca4 (local `npm run build` passes) |
| Documentation Build | pending (local `npm run build` SUCCESS) |
| Backend Tests | pending (no Python changed) |
| API Types | pending (no API changed) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data in a served path:** clean. No numbers were added; the only constants are animation timings.
- **Personal data and privacy:** clean. Nothing is stored or logged.
- **Destructive or bulky data changes:** clean.

## Strengths

- A large cut in main-thread work on home: no more thousands-of-rect snapshots, scroll and resize listeners, or `flushSync`.
- The flight changes one attribute per frame, and the SVG clips itself, so nothing draws over the headline.
- The pure camera math (`viewBoxPath`, `easeCubicInOut`, `readViewBox`) is separate from the DOM and unit-tested.
- The flight has a sequence guard, a 3 s give-up that falls back to a crossfade, and a cancel path that restores the final viewBox.
- Docs and the e2e check changed in the same PR.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

Both were fixed in 8eded563 and verified.

1. **State → state did not crossfade, and could stall** (`web_app/src/components/home/useHeroStateZoom.ts`).
   - Problem: any state map matched the "new map" selector, so a still-mounted old map could end the flight early with no fade.
   - Verified: traced in the code. After the fix, a probe of FL → GA sets `data-xfade` and draws no zoom frames.
   - Fix: only National ↔ state changes zoom; every other change crossfades.
2. **The zoom played against a partially drawn grid** (`useProgressiveCount.ts`, `StoryCountyMap.tsx`, `StoryStatesMap.tsx`).
   - Problem: maps mount 400 boxes per frame, so boxes popped in mid-flight.
   - Verified: traced in the code.
   - Fix: the maps now set `data-grid-complete`. The zoom waits for it, with the new map hidden by `data-hero-zoom-pending` (at most 3 s), so the first frame seen is the zoom's.

### 🔵 Nits / suggestions (Minor)

1. **An interrupted flight restarted from its destination.** Fixed: the next flight reads the live viewBox of the cancelled svg.
2. **The poll loop survived unmount.** Fixed: the unmount cleanup bumps the sequence.
3. **The frame after a crossfade wasn't recorded,** so a following GA → National zoom started from Florida. Fixed: the frame is recorded once the new map is complete. Verified by probe: GA → US now starts at Georgia's frame.
4. **Dead code.** Fixed: the unused `mapWrapRef`s in `HomeDataStories`/`HomeTopicStoryCard` and the home-only `data-box-flight-prehide` CSS and provider clear are removed.
5. **The issue Contract named FLIP helpers that weren't built.** Addressed with a dated contract-change comment on #1550.
6. **Open:** `flyViewBox` captures the final viewBox at flight start. If React changed that map's `viewBox` mid-flight, the stale value would be restored. Waiting for `data-grid-complete` makes this unlikely, so it is left as is.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1550 has all four parts; branch `fix/1550-home-state-zoom`; `Closes #1550` |
| Conventional Commits | ✅ | Co-author trailer on agent commits |
| No fabricated data | ✅ | Scan clean |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | ✅ | The URL-driven `placeKey`/`stateCode` feed the label, the data and the zoom; the zoom only animates the viewBox |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | `web_docs/docs/guides/data-stories.md` has a new #1550 section, and the old home flight text is marked superseded |
| Telemetry and logging | n/a | |
| Tests | ✅ | `heroZoom.test.ts` (6 tests); `e2e/hero-topic-switch.check.mjs` now expects zoom frames and no canvas |
| Shared libraries | n/a | |

## Test Coverage

- `npx vitest run`: 129 files, 1112 tests pass.
- `npx tsc --noEmit`: clean. `eslint`: 0 errors.
- `npm run build` passes for web_app, and for web_docs (SUCCESS).
- Headless Chromium probe at 1440×900, National → FL → National → FL → GA → National:
  - every National ↔ state switch flew its viewBox over about 43–55 frames (10–12 on the first, cold-compile switch);
  - FL → GA crossfaded;
  - GA → National started from Georgia's frame;
  - no particle canvas.
- The full `hero-topic-switch.check.mjs` run (several minutes with CPU throttling) was not run end to end.

## Verdict

**approve-with-nits.** Nothing blocks the merge. Merge once the required CI checks are green on the head commit.
