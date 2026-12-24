---
pr: 5235
branch: fix/5193-screen-cleaned-quotes
title: "fix(topics): screen saved quotes again once their caption stamps are gone (#5193)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (local session)
head_sha: 58c0295d490e90cecf56ec8847a2e9a44f58e440
verdict: approve
---

# PR Review: fix(topics): screen saved quotes again once their caption stamps are gone (#5193)

## Summary
A saved quote is now screened for a speaker's own status after its caption stamps are removed, not only when it is cut.

## Checked
- Built locally: `topic_transcript_link` merged 55,384 rows in 1,255 s (1,299 s before the change). The sensitive-topic check
  went from 24 rows to 0, and all 24 were LocalView quotes, as the cause predicts.
- The new test fails without the step: the stamped quote passes the screen, and the joined-up one is removed. Policy talk and
  other topics keep their quotes. A second run changes nothing.
- It reads only the five sensitive topics (about 110,000 rows).

## Findings
### Blocking
None.
### Left on #5193
Quotes cut from a stamped transcript get the wider check of the words around them when the topic tagger scans it again.

## Verdict
**approve**
