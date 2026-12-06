---
pr: 1952
branch: feat/1950-jev-video-ids
title: "feat(llm): Jev transcript screen takes a list of video ids"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: c5269bf6
verdict: approve-with-nits
---

# PR Review: Jev transcript screen takes a list of video ids

## Summary
Adds `--video-ids-file` to `llm.typesafe.screen_transcripts`: a parameterised `AND t.video_id = ANY(%s)` filter
plus a small file reader. When the flag isn't given the query is unchanged (tested). There's a docs section in
`jev-light-cascade-design.md`. CI is green.

## Verification
- 4 new tests pass, and with `test_screen_policy_outcomes` and `test_topic_lean`, 28 pass in total. No network or DB.
- Used live twice with the owner's approval:
  - the 5 newest Alabama meetings per place: 485 screened, 0 failed, about $0.19;
  - the 41-meeting re-screen for #1955: 39 screened, about $0.05.

## Scans
Secrets: clean. Fabricated data: none. Personal data: none. Destructive changes: none. The screen only inserts
into `bronze_transcript_screen_jev`.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- `read_video_ids_file` duplicates the Backfill's reader from #1809. A shared helper in `core_lib` would remove
  the copy.
- The lesson from 2026-12-05 sits outside this PR: rebuilding the Jev marts after a screen shrank them (#1955,
  #1956). It's now guarded by #1957.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1950, `Closes #1950` |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | jev-light-cascade-design.md |
| Tests | ✅ | no network/DB |

## Verdict
**approve-with-nits.**
