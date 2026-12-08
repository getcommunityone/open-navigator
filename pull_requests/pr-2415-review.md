---
pr: 2415
issue: 2414
verdict: approve
---

# Review of PR #2415: maps with no sides stay on Comments

Reviewed against `.claude/review-rubric.md`.

- 🟢 The rule now matches shipped behaviour (#2407): `resolveLayer` returns the towns view for Comments with no sides, and locations only when picked.
- 🟢 Only the one sentence changes; the rest of "UX: simple first" is unchanged, and "Never more than one of those three" still holds.
- 🟡 Process: this changes agent rules, so it merges only on the owner's word (AGENTS.md, "Branches and pull requests").
