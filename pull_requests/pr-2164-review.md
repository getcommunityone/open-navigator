---
pr: 2164
branch: fix/2125-story-handoff
title: "Story hand-off after the home drill: warmed data, stable sizes, thin-stroke zoom"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review plus production-build visual check); supersedes the automated #648 pass
verdict: approve-with-nits
---

# PR Review: story hand-off after the home map drill (#2125, second pass)

## Summary
- **Warmed data:** the drill warms the story's county shapes, the meeting-mentions chart and the default-proposition
  places, with the story's own query keys.
- **Stable sizes:** the headline skeleton keeps its final height (no fake numbers), the title box holds two lines,
  the Overview figure column has a fixed height, and the map skeleton takes the final map box. The wide-state map
  cap was corrected so the map fits.
- **Coordinator additions after a production-build check:**
  - strokes are non-scaling while the map zooms (the state outline and box borders had grown into thick black
    ribbons, likely the owner's "weird zoom");
  - the zoomed frame is held until the home map leaves the page (it had snapped back to the national view before
    the story swapped in).

## Verification
- **Subagent (dev server, loaded host):** the map box went from clipped by 145px to fitting at 1400×900. CLS went from
  0.41–0.51 to 0.17–0.23, and on direct load from 0.34 to 0.095.
- **Coordinator:** a production build (`vite build`, then `vite preview`) of home → click Mississippi at 1400×900,
  frames every 250 ms:
  - *Before the additions:* zoom with thick strokes → national map flashes back → story with an empty map box →
    map.
  - *After:* zoom with thin strokes → story → state map within about 0.75 s, fully in frame. No "Loading Data
    story…" fallback.
- `npx tsc` is clean, and vitest passes on the touched areas (393 tests).

## Scans
Secrets: clean. Fabricated data: none; the skeleton carries no numbers. Personal data: none. Destructive changes:
none.

## Findings
### 🔵 Nits / left for later (on #2125)
- The story's map box is still briefly empty after the switch.
- Long tasks remain (#1458).
- The phone drill wasn't recorded end to end; its final geometry fits.
- There's no Playwright e2e test.

## Verdict
**approve-with-nits.**
