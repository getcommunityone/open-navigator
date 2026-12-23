---
pr: 5156
branch: fix/5152-council-seats-only
title: "fix(bodies): only titles that hold a council seat make a council member"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 3bc60608fc278b75e832f491288cb56e69feef97
verdict: approve-with-nits
---

# PR Review: fix(bodies): only titles that hold a council seat make a council member

Self-review by the agent that wrote the change.

## Summary

Officials data also lists staff, judges and other boards' members. Only a title that holds a seat on the governing body
now makes someone a council member.

## 🔴 Blocking

None found.

## 🟡 Worth knowing

- Merging this changes no table by itself. `body_membership` waits for its Legistar source to be read again (#5152).
- `governing_body` is on the protected list and gains about 2,400 bodies on its next rebuild; the trial also dropped 225
  existing ones. Those are to be explained before the real rebuild.

## Nits

- About 20 people whose title joins a seat and a staff post ("Mayor/Fire Chief") are left out.
- "Trustee" alone (17 people) is left out: it can be a village or a library trustee.

## Checks

- The rule was run on all 4,300 or so distinct titles; the matches, the exclusions and the near misses were read.
- `tests/db/test_holds_governing_seat_5152.py` passes; the changed models and the new test compile.
- Privacy: public officeholders only, no new field.
