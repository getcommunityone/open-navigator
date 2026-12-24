---
pr: 5233
branch: feat/2877-special-district-boards
title: "feat(dbt): give each tracked special district its board (#2877)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 2ebf41fcf835c69879a936f4fab5c05397134df2
verdict: approve-with-nits
---

# PR Review: feat(dbt): give each tracked special district its board (#2877)

## Summary
One governing board for each of the 10,361 special districts we track, named from the Census Bureau's 2022 state
descriptions where the report names the board for that kind of district, and "Governing Board" where it doesn't.

## Checked
- Built locally with `dbt build`: 34 of 34 passed. 10,361 rows, one per district: 4,536 named from the report, 5,825 generic.
- Every one of the 155 seed rows was read against the report. No district matches two names.
- The table is separate from `governing_body` because that one's foreign key goes to `jurisdictions`, which holds no
  special districts until #2880. The reason is on the issue and in the docs.
- Tests: 4 new, 350 related pass. The data contract check is clean.

## Findings
### Blocking
None. No personal data: boards only, no members. Nothing is served yet.
### Nits
- Six housing rows say "commissioners" in the report without the word "board"; the docs say so.

## Verdict
**approve-with-nits**
