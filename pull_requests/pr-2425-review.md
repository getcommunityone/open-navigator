---
pr: 2425
issue: 2424
verdict: approve
---

# Review of PR #2425

Reviewed against `.claude/review-rubric.md`.

- 🟢 Correctness: on non-data-centers topics `sites` is now always null, so `siteMarks` is empty and the switch is hidden (unless cameras, which has its own flag). On data centers nothing changes.
- 🟢 Tested; docs line present; no data or privacy surface.
