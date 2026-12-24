---
pr: 5242
branch: feat/2836-business-programs
title: "feat(jobs): list the government programs that help businesses (#2836)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 1f942010c8b857e0d749916cbeb7be0f29a9b2fa
verdict: approve-with-nits
---

# PR Review: feat(jobs): list the government programs that help businesses (#2836)

## Summary
A table and an endpoint of government programs that help people start or grow a business, read from official pages.

## Checked
- Loaded for real: 17 of 17 federal programs confirmed word for word on their pages, and 49 state centers from NIST's list.
- Local build: 22 of 22 steps passed. The endpoint on a branch API gives 18 programs for Alabama, and 17 for California and
  with no state.
- Tests: 10 new ones pass. The repository checks found that the table was in only one of the two serving lists; fixed. CodeQL
  flagged a URL check in a test; fixed.
- Scraping: one page at a time, 3 seconds apart, named as open-navigator. USDA, EDA and MBDA refused us and are left out.
- Privacy: the center directors' names, phones and addresses on NIST's list are not read.
- Neutrality: the order is by agency and name, not a ranking, and the docs and API say a listing is not an endorsement.

## Findings
### Blocking
None.
### Nits
- Some agency sentences are warm about their own program (SCORE: "the nation's largest network"). They are the agency's
  words, so the page that shows them should say so.
- The story page's list is still to do, so #2836 stays open.

## Verdict
**approve-with-nits**
