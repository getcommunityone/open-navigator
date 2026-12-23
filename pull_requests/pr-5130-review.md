---
pr: 5130
branch: fix/4678-regional-channels
title: "fix(meetings): place 671 videos from three regional channels by their titles"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: bd5cebe2c
verdict: approve-with-nits
---

# PR Review: fix(meetings): place 671 videos from three regional channels by their titles

## Summary

Videos from three regional channels were filed under Rose City TX, Lake City TX and Freedom OK. Each now has a reviewed
line chosen from its title, or an empty one when the title isn't clearly one government's meeting. This review was written
by the session that wrote the change.

## Scope of Change

- `dbt_project/seeds/youtube_channel_attribution_override.csv`: 671 lines added, none changed
- `dbt_project/tests/assert_recorded_meeting_small_town_4678.sql`: fails when a #4678 line isn't followed
- `web_docs/docs/development/youtube-channel-rules.md`

## Evidence (local warehouse, 2026-12-23)

The compiled `int_recorded_meeting` query was run with the new lines in temporary tables and compared with the current
table. The real rebuild waits for a build that holds the lock.

- Rose City: 256 to 0. Lake City: 106 to 0. Freedom: 53 to 7, all Freedom town board meetings.
- 462 recorded meetings change place because of these lines; no #4678 line is ignored.
- The 846 other differences are the four channels #5125 moved, which the table hasn't picked up yet.
- No video has two lines. The 10 tests that read the list pass.

## Findings

### 🔴 Blocking (Critical)

None. The evidence text quotes only the government's name, because some titles name private residents.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- New videos from these channels still need a line each. The docs say so.

## Verdict

**approve-with-nits**
