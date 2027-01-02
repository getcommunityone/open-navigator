---
pr: 6117
branch: perf/6078-incremental-meeting-reading-turn-v2
title: "perf(dbt): clock-free FK-safe incremental meeting_reading_turn"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: research-subagent
head_sha: 0615effec
verdict: approve-with-nits
---

# PR Review: perf(dbt): clock-free FK-safe incremental meeting_reading_turn (#6078)

## Summary
Implements clock-free incremental rebuilds of `gold.meeting_reading_turn` (`merge` on `(video_id, turn_id)`) backed by `int_meeting_reading_turn_input` and `gold.meeting_reading_turn_scan`, with FK-safe pre-hook deletion of referencing rows in `meeting_reading_mention` and `meeting_speaker_capacity` before deleting changed/stale/0-row videos from `meeting_reading_turn`.

All Blocking and Should-fix items from review were resolved on this branch:
1. Updated `state_allow_hash` to include `display_name`, `county_name`, government rows with `name is null`, and a global `us_state_hash` (`state_name`), matching `mr_state_allow_ctes()` completely.
2. Added `{% else %}select 1{% endif %}` to `meeting_reading_turn_prepare_incremental()` for non-incremental runs.
3. Updated `web_docs/docs/development/meeting-reading-tables.md` to recommend `dbt run --select meeting_reading_turn+` (or rebuilding the two child tables right after).

## Scans
- Secrets: clean
- Fabricated data: clean
- Personal data & privacy: clean (all allowlist, roster, phrase, address, heard-name, and flag inputs hashed)
- Nonprofit & neutrality: clean
- Content safety: clean
- Destructive / bulky data changes: clean

## Findings
### 🔴 Blocking
None (state allowlist hash omission resolved).

### 🟡 Should fix
None remaining (non-incremental `select 1` and child-table doc note resolved).

### 🔵 Nits
- `t.loaded_at` freshness-only updates are intentionally excluded from the clock-free hash.
- Live Postgres `dbt run` / `meeting_reading_turn_scan` verification runs right after merge.

## Verdict
`approve-with-nits` — ready to merge once required CI checks are green.
