---
pr: 3382
branch: fix/3379-dallas-isd-channel
title: "fix(youtube): Dallas ISD's channel moves off the City of Dallas to the school district (#3379)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (open-navigator-ba), against .claude/review-rubric.md
verdict: approve
---

# PR Review: fix(youtube): Dallas ISD's channel moves off the City of Dallas to the school district (#3379)

## Summary
One channel-wide row in the reviewed attribution seed files Dallas ISD's own channel (149 videos) under
`dallas_independent_school_district_4816230` instead of the City of Dallas. It was applied locally with the
documented #514 repair, dry run first. The docs record the move and the gap found while applying it (#3381).

## Rubric checks
- **Issue and branch**: `fix/3379-…`, `Closes #3379`; the issue has its four parts and the Attributes table.
- **Evidence for the move**: the channel's description points to dallasisd.org/dstv, and 123 of 149 titles name the
  ISD, a school or its trustees. The rest are ISD budget and charter commissions. The target jurisdiction exists in
  `jurisdictions` as a `school_district`.
- **Destructive changes**: none in the PR, which adds one seed row. The local repair rewrote geo columns only, through
  the reviewed run-operation, and re-running it with the row removed undoes it. Its 20 extra rows restore `city` on
  earlier reviewed overrides, which matches the seed.
- **Privacy**: institutional channel only; no personal data.
- **Tests**: seed, override model and `assert_youtube_attribution_override_applied` pass (24/24).
- **Docs**: `youtube-discovery.md` is updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None in this diff. The precedence gap it exposed (LocalView event place beats the override in `event_documents`,
6,024 transcripts) is a separate defect, filed as #3381 with evidence.

### Nits
None.
