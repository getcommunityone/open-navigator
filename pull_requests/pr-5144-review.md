---
pr: 5144
branch: feat/4479-link-local-officials
title: "feat(officials): link local officials to their government, with the match method"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: af3652285ecc0653cb4f550b16f63660e9140bef
verdict: approve-with-nits
---

# PR Review: feat(officials): link local officials to their government, with the match method

Self-review by the agent that wrote the change.

## Summary

`person_government` now links local officials by state, kind of government and name, and records the rule used. An
official whose name fits several governments stays unlinked, with the reason.

## 🔴 Blocking

None found. The merge waits for the local build of the table and its tests; the result goes in a PR comment.

## 🟡 Worth knowing

- Downstream tables (`body_membership`, `meeting_reading_side`, `meeting_reading_turn`, `coverage_daily`) read this link and
  see many more officials at their next rebuild. They are not rebuilt here.
- `person_government` is tagged `protected_after_drop`. Its only inputs are `contact_official`, rebuilt and tested on
  December 23, and `jurisdictions`.
- "No mayor in a township" is a rule for ten named states. It decided 38 officials, all titled Mayor; I read the list.
- The confidence is a fixed grade per rule, not a measured error rate. The docs page says so.

## Nits

- 2,586 school board members stay unlinked, mostly because the source writes the district's name differently.
- The public view does not carry the two new columns; nothing served reads them.

## Checks

- New query run into a temporary table on the local warehouse: 4 seconds; 54,167 of 58,282 local officials linked.
- Every changed link among those that existed before was grouped and the 25 most common read: they move from a census area
  with no government to the city of that name, or to "unmatched" where several fit.
- 14 related test files pass locally.
- Privacy: public officeholders only; no new personal field, and nothing new in the public view.
