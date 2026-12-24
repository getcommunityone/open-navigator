---
pr: 5238
branch: fix/5237-topic-place-corrections
title: "fix(topics): count a meeting under its reviewed state on topic pages (#5237)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 972c6858878230cda7d43615b327ca7749e2b093
verdict: approve-with-nits
---

# PR Review: fix(topics): count a meeting under its reviewed state on topic pages (#5237)

## Summary
Topic links and topic counts now use the reviewed state of a recording, as the recorded-meeting counts already did.

## Checked
- Built locally: the last run passed 42 of 42 steps. The correction table holds 3,402 recordings.
- Topic meetings in a different state from their recorded meeting: 2,832 before, 0 after.
  `assert_topic_meetings_within_recorded` went from 330 rows to 0.
- Nothing lost: `topic_meeting` has 2,193,708 rows before and after. Washington County's topic counts summed to 1,010 in
  Arkansas and 915 in DC, and now to 1,925 in Arkansas.
- The first full run left 11, all data center meetings corrected in the YouTube catalog, not the transcripts. That topic now
  takes the recorded meeting's state, which covers both.
- Cost: about 2 minutes more a night for the correction table.
- Tests: new links, saved links, the state's full name, and a correction taken back, on a throwaway database.

## Findings
### Blocking
None.
### Nits
- 134 Hammond recordings with no date keep the transcript's state, because the reviewed placement covers dated recordings
  only. They are in no yearly count or trend (noted on #5237).

## Verdict
**approve-with-nits**
