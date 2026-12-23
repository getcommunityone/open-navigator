---
pr: 5150
branch: fix/4667-remove-outdated-speaker-rows
title: "fix(dbt): remove an outdated topic link together with the speaker rows on it"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 5614f8f45b72f216aa11baee19ed9913ca232f4b
verdict: approve-with-nits
---

# PR Review: fix(dbt): remove an outdated topic link together with the speaker rows on it

Self-review by the agent that wrote the change.

## Summary

`topic_link_sync` removes speaker rows on outdated topic links, then the links. The owner agreed to this on 2026-12-23
(recorded on #4667).

## 🔴 Blocking

None found.

## 🟡 Worth knowing

- This removes rows from a protected table. The removal is limited to rows on a link that is already due to go, and stops
  itself above 1,000 rows and 5% of the table.
- A removed recording's other passages stay. Its scan row goes too, so the next `meeting_passage_speaker` build reads the
  recording again.
- The three statements run in the model's own transaction, so a failure undoes all of them.
- The hook has not run on the real warehouse yet; it was tested on a throwaway Postgres, and its lookup was timed
  read-only (12 seconds, 11 rows). The first real run is the 5:30 a.m. topic nightly.

## Nits

- The run record gets no count of kept links; the warning test covers the one case where links are still kept.

## Checks

- `tests/db/test_topic_link_sync_4667.py`: 3 passed. The new dbt test compiles.
- Docs updated in `nightly-rebuild-guard.md`.
