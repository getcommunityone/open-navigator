---
pr: 2440
issue: 2439
verdict: approve
---

# Review of PR #2440

Reviewed against `.claude/review-rubric.md`.

- 🟢 Correctness: `''` (no ?topic=) and `data-centers` keep the reading on; another slug idles it (#2421). Verified by the requests fired in a browser.
- 🟡 Nit: an unknown `?topic=` (which the card shows as data centers) still idles the reading; rare deep link, left as is.
- 🟢 Tested; docs line present.
