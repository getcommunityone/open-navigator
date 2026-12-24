---
pr: 5234
branch: feat/5230-foundation-application-info
title: "feat(jobs): say how to apply to the foundations that fund job nonprofits (#5230)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 2800f09f95e9bbf8939cc060e41bd4b85bf70233
verdict: approve-with-nits
---

# PR Review: feat(jobs): say how to apply to the foundations that fund job nonprofits (#5230)

## Summary
The Jobs and workforce funders list now says whether a foundation accepts requests, with its deadline and restrictions in
the filing's own words, from Form 990-PF.

## Checked
- Built locally with `dbt build`: 25 of 25 passed. 1,093 foundations: 451 accept requests, 585 give only to charities they
  choose, 57 don't say. 355 give a deadline and 344 a restriction.
- Opened the page for Alabama and Ohio against this branch's API: each line shows its filing year and links to the filing;
  a funder with no 990-PF shows nothing extra.
- Privacy: names to write to, emails, phones and addresses are dropped in SQL. All deadline texts and 60 restrictions were
  read by eye and hold none.
- Reads one public filing at a time and stops on a 403 or 429. 2 of 1,075 filings could not be saved and are left out.
- Tests: 18 Python and 6 page tests pass.

## Findings
### Blocking
None. Every figure traces to a filing.
### Nits
- A deadline can belong to one of a foundation's programs (Hilton's covers its Good Neighbor grants). The quoted restriction
  and the link show it, but the program's name isn't shown.

## Verdict
**approve-with-nits**
