---
pr: 3389
branch: fix/3387-event-follows-override
title: "fix(dbt): LocalView events in public.event take a reviewed YouTube attribution's place (#3387)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (open-navigator-ba), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: fix(dbt): LocalView events in public.event take a reviewed YouTube attribution's place (#3387)

## Summary
The `event` side of #3381. The LocalView branch of `event` now prefers the reviewed attribution, a new repair step
patches the existing rows, and a singular test guards it. 11,398 events moved to the reviewed government locally.

## Rubric checks
- **Issue and branch**: `fix/3387-…`, `Closes #3387`; the issue has its four parts.
- **Contract**: `event` enforces its contract. The override columns are cast to `text`, matching the existing types,
  and the join is on a unique key (`int_youtube__attribution_override.video_id` has a unique index), so the row count
  can't change.
- **Keys**: `event_id` is a row number over `event_date` and `video_url`, neither of which this touches, so ids are
  stable. The PK, not-null and relationship tests on `event` pass after the patch.
- **Downstream**: 94 models (`dbt ls --select event+`). Only place columns change, for overridden videos.
- **Destructive changes**: none in the PR. The local patch updated place columns through the reviewed
  run-operation, dry run first.
- **Docs**: `youtube-discovery.md` is updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None.

### Nits
- The model change couldn't be built locally, because `event`'s CDP input view is missing (#1884). It compiles, and
  the patched data passes the new test. The first real build will exercise it, so watch that build's contract check.
- Step 6b also fills `city` and type labels on about 5,500 events already on the right government. That's cosmetic.
