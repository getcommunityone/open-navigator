---
pr: 1817
branch: fix/1815-backfill-transcript-flag
title: "fix(scrapers): backfill_transcripts marks landed transcripts and stamps the video row"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: 50316569
verdict: approve-with-nits
---

# PR Review: fix(scrapers): backfill_transcripts marks landed transcripts and stamps the video row

## Summary
The Backfill insert now writes `has_transcript`, using the existing #470 helper, on both insert and conflict. In the
same transaction it stamps `bronze_event_youtube` (`transcript_download_at`, error cleared, `transcript_source`
coalesced, attempts + 1). A second commit stops a NULL video title from crashing the run. A merge from main brings
in #1810 (`--video-ids-file`); both sets of changes coexist in the file.

## Verification
- 12 tests pass: the new #1815 tests, #1809 and the VPN-stop test.
- Both statements were executed against the local warehouse inside a rolled-back transaction.
- Ran live for the owner's top-5 list (about 300 videos). New rows land with `has_transcript = true` and a stamped
  parent (spot-checked `M5VeUdIEU3A`). The NULL-title crash was seen live at [163/207] and the run resumed cleanly
  after the fix.
- The one-time data repair is done and its counts are on #1815: 4,099 flags, 4,099 stamps, 0 left.

## Scans
Secrets: clean. Fabricated data: none. Personal data: none. Destructive changes: none. The UPDATE only sets
NULL-or-coalesced tracking columns on the row for the video just fetched.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The stamp increments `transcript_download_attempts` once per landed transcript, not per try. That matches
  `record_transcript_download_success`.
- Branch history has a merge commit from main, because force-pushing is blocked. It disappears on squash merge.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1815, four parts; `Closes #1815` |
| New Python in `packages/` | ✅ | |
| Tests | ✅ | stub cursor, no DB/network |
| Docs | ✅ | no contract change |

## Verdict
**approve-with-nits.**
