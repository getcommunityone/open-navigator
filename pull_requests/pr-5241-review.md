---
pr: 5241
branch: fix/3010-copies-in-comment-marts
title: "fix(meetings): count comments and data center meetings from one recording (#3010)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: ba229a4ebb950cc6e140ee1c56185afb9fd3da38
verdict: approve-with-nits
---

# PR Review: fix(meetings): count comments and data center meetings from one recording (#3010)

## Summary
A meeting recorded twice now gives its comments and data center passages from one recording.

## Checked
- Rebuilt locally with every table that reads them. The last runs had no failures (59, 29 and 57 steps passed). An earlier
  run failed the new check on two pairs in `meeting_comment`, which had been built before the pairs were last refreshed;
  the rebuild cleared them.
- Comments: 216,974 before, 212,128 after. Data center meetings: 10,517 recordings before, 10,335 after; 182 left and none
  was added.
- The four Homewood pairs reported in #3010 now show one recording each in both tables.
- Tests: 755 of 757 passed at first. The two failures compared topic counts not yet rebuilt; both pass after the rebuild.
- ODCS contracts: no change.

## Findings
### Blocking
None.
### Nits
- The check is a warning, not an error, because the pairs refresh nightly and these two tables are rebuilt by hand. The unit
  tests hold the rule.
- About 235 Open Publica recordings that match a YouTube one are still in `data_center_meeting_mention` (said in the PR).
- The two tables choose separately, so for one Homewood meeting the comments come from one copy and the data center passages
  from the other. Neither is counted twice.

## Verdict
**approve-with-nits**
