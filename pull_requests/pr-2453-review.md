# PR #2453 review: three-colour state maps

verdict: approve-with-nits

Closes #2449. Rubric: `.claude/review-rubric.md`.

- **Correctness:** colour comes only from real readings. `drilledMode` and `threeColour` are pure and unit-tested. Officials mode can't fall to cities.
- **No fabricated data:** no new values.
- **UX simple first:** three colours plus light, and a three-row key.
- **Docs:** a dated line is added.
- **Nits (non-blocking):** `NotCheckedPattern` defs in StoryCountyMap are now unused. There are 2 existing react-refresh warnings in HomeShapeMap. A follow-up can drop the unused pattern.
