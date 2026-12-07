---
pr: 2274
branch: fix/2272-jev-question-no-date
title: "fix(openpublica): Jev right-meeting question leaves the date out of the title"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: 13b15b6a68585ddb0687811c3706adc5ef1a79f2
verdict: approve
---

# PR Review: fix(openpublica): Jev right-meeting question leaves the date out of the title

## Summary

`title_without_date` strips every date form Open Publica titles use before the title goes into Jev's right-meeting
question; the question says "whatever its date"; `QUESTION_VERSION` changes so old readings stay separate.

## Scans

- Secrets, fabricated data, personal data, destructive changes: none.

## Checks

- 21 tests pass (3 new: date forms, month-like words kept, the question never carries a date); ruff clean.
- Paid re-screen inside the owner-approved budget: $0.093 for 229 meetings; 201 now right, 28 still flagged, which the
  doc lists as mostly real problems. Usage logged under stage `openpublica_jev_screen`.
- Docs updated in the same PR.

No findings.
