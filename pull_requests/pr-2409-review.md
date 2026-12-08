---
pr: 2409
issue: 2402
verdict: approve-with-nits
---

# Review of PR #2409: the home page state drill-down looks and moves like the Census county bubble map

Reviewed against `.claude/review-rubric.md`. Screenshots checked: `web_app/tools/design-lab/screens-2402/` (Alabama and Washington, desktop and phone).

## Summary
At state scope the dot grid is gone. Counties are plain shapes on a light fill, with neighbouring states outlined. Towns with meetings are filled bubbles sized on a square-root scale of the real meeting count, with the number on the larger bubbles, and there is a size key. National ↔ state is one 700 ms eased van Wijk flight, and reduced motion is still honoured.

## Findings
- 🟢 No fabricated data: the sizes, numbers and key steps all come from `by_place.meetings` (the key uses the state's own max, about a quarter of it, and 1).
- 🟢 One layer at a time is kept; the layer choice (`mapLayer.ts`) is untouched, and main (#2407) is merged in cleanly.
- 🟡 Nit: e2e check scripts and CSS still select `rect[data-group]` for the county map. They aren't run in CI. Follow-up #2410.
- 🟡 Nit: bubbles overlap in dense clusters (Birmingham/Hoover, Seattle). Follow-up #2411.
- 🟡 Nit: there's a small settle (~9 viewBox units) when the county map mounts after the zoom; the comments-layer county colouring isn't in the screenshots because the live data places no sides on Alabama or Washington towns yet.
- 🟡 Nit: the drill duration change (380 → 700 ms) also applies to county → town drills on other maps; this is consistent, but noted.
- 🟢 Docs: dated #2402 line in `web_docs/docs/guides/data-stories.md`.

## Checks
After merging main: vitest (stance, home, utils) 184 files, 1632 tests pass; tsc is clean.
