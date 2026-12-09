---
pr: 2711
issue: 2708
verdict: approve
---

# PR #2711 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `docs/2708-claims-need-proof`, `Closes #2708`. The issue has all four parts. A dated correction on the issue fixes a cross-reference.
- **Scans:** text only. No secrets, data or personal data.
- **Content:** the rule matches the owner's words (provable claims, proof behind the ⓘ, put in AGENTS.md). It links the existing ⓘ component (#2597) and the two cases that prompted it (#2676, #2707), and it agrees with `CLAUDE.md`'s shares rule.
- **Gate:** this changes agent rules, so under `AGENTS.md` it waits for the owner's "merge" even though it is approved.
- **Note:** the "Plain words" example above it ("the most of any state for its population") is a per-person rank. That's flagged to the owner in the PR body and not changed here.

No blocking findings.
