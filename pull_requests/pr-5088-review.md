---
pr: 5088
branch: fix/2931-localview-data-center-meetings
title: "fix(dbt): put LocalView recordings on the data center meeting list"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 69bae1c46afaa1a42219ce4c618ed791faf885ec
verdict: approve-with-nits
---

# PR Review: fix(dbt): put LocalView recordings on the data center meeting list

Read once by a second agent (read-only) on the first version, then by the session that wrote it. The second agent did not re-read the fix.

## Scans

Secrets, fabricated data, neutrality: nothing found. Personal data: see the first finding, fixed. Data: the tables are rebuilt from their sources; a copy of the old data center list is kept locally.

## Findings

### 🔴 Blocking (Critical)

- **Fixed.** LocalView recordings passed the school board and not-a-meeting lists, because those lists read only the YouTube catalog and Open Publica. "Cannon Falls School Board Meeting" would have been on the list. Nothing had been built. Both lists now read recordings outside the catalog (`int_uncatalogued_recording`), and `assert_data_center_mentions_no_school_board_title_2931` checks the served titles without relying on the lists.

### 🟡 Should fix (Important)

None open. Student events: checked read-only, no meeting on the new list matches the student event rule.

### 🔵 Nit (Minor)

- `intermediate.int_localview_youtube_video_channels` is read by name, not `ref()`, so dbt doesn't order it. Other models already do this.
- The school board rule can hold out a joint meeting of a council and a school committee (North Smithfield, 2019). It did so before for YouTube recordings.
- `meeting_speaker_intro`, `meeting_comment` and the trending tables take the longer lists only when they are next rebuilt.

## Before merging

The changed tables and their tests are built locally; the result goes in a comment on the PR.

## Verdict

Approve with nits.
