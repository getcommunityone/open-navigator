---
pr: 2710
issue: 2707
verdict: approve
---

# PR #2710 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2707-state-gap-headline-off`, `Closes #2707`. The issue has all four parts.
- **Scans:** no secrets, personal data or data changes. The change removes an unprovable claim from served copy, which is the direction of the No Fabricated Data and shares rules.
- **Correctness:** `captionFlags.gap` gates the single call to `stateGap`, so all three scopes (national, state, city) are off together, and the next rule (volume) takes over. The tests turn the flag on in the two caption test files that exercise the rule, and a new test pins the shipped default (off → volume).
- **Verification:** 96 caption tests pass and tsc is clean. The three full-suite failures pass alone, here and on main.
- **Docs:** `story-captions.md` row (c) is marked off, with the reason.

No blocking findings.
