---
pr: 5245
branch: feat/1260-comment-county
title: "feat(data-centers): link each data center comment to its county (#1260)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 7e81c216142c0ed5914b5ee123d609ae6cfbc834
verdict: approve-with-nits
---

# PR Review: feat(data-centers): link each data center comment to its county (#1260)

## Summary
Data center comments get the county of the government whose meeting it was, linked to the county results table.

## Checked
- Built locally with the two models that read it: 34 of 34 steps passed. The comment count is unchanged at 2,601, so the new
  joins repeat nothing.
- 2,085 comments have a county: every comment with a matched government. The other 516 are null, not guessed.
- 261 related tests: 260 passed, and the one that wanted the new link on the contracts page passes since.
- Neutrality: no page or endpoint shows the splits. The docs give each side the same bands and say the counts are not a
  finding.
- Privacy: the county is the government's, not the speaker's home.

## Findings
### Blocking
None.
### Nits
- A city that lies in two counties takes the one its centre is in.
- Connecticut has no 2024 result here (4 comments).

## Verdict
**approve-with-nits**
