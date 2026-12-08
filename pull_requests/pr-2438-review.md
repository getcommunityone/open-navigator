---
pr: 2438
issue: 2436
verdict: approve
---

# Review of PR #2438: home state bubbles show their counts and town names again

Reviewed against `.claude/review-rubric.md`. Screenshots checked: `web_app/tools/design-lab/screens-2436/al-labels-desktop.png`.

- 🟢 Counts in bubbles and the size key come from real `meetings`; labels don't collide (tested and seen); hover/focus shows name and count with an aria-label.
- 🟢 Merged with main (#2434 scope mark now uses `bunit`); vitest 1690 pass, tsc clean.
- 🟡 Nit: long school-district names in Washington sit a little away from their bubbles; a town with no free spot shows only on hover.
