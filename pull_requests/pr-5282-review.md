---
pr: 5282
branch: fix/5280-meeting-breakdown
title: "fix(meetings): show the discussion breakdown per meeting, not per town"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude (read-only reviewers, findings fixed by the author)
head_sha: 1ac4cb42af4963b6d5538f7c676ad7b78dc7485c
verdict: approve-with-nits
---

# PR Review: discussion breakdown per meeting

## Checks

- Scans (secrets, fabricated data, personal data, destructive data changes): clean.
- Vitest (520 files, 4,096 tests) and `tsc --noEmit` pass locally.
- Outcome rule compared, old against new, on all 3,348 wordings recorded on 12,840 local decisions.

## Found and fixed

- A missing "no" count showed as 0, and a partial vote total read as the whole.
- The card's total could differ from the decision list with no visible reason.
- "Carried over" and "Passed Over" counted as approved (also on town story cards).
- "Discussion held" and "Public hearing held" counted as on hold.
- Split outcomes ("Approved in part, Denied in part") showed as only one half.
- "Other came up most", and "Not approved" with a green chip.

## Nits

- The card asks `GET /api/decision/{id}` once per decision to read the vote tally. Returning the tally from
  `GET /api/meeting/{id}` would save the requests.
- "Recommended for Denial" now shows grey, not red, on the meeting page: it is a recommendation, not a decision.
