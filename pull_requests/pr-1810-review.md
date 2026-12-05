---
pr: 1810
branch: feat/1809-backfill-video-ids
title: "feat(scrapers): backfill_transcripts takes a list of video ids to fetch first"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: 1726fa45
verdict: approve-with-nits
---

# PR Review: feat(scrapers): backfill_transcripts takes a list of video ids to fetch first

## Summary
Adds `--video-ids-file` to the transcript Backfill. It is an optional filter, `AND u.video_id = ANY(%s)`, applied
on top of the existing query. When the flag isn't given the query is unchanged (tested). Parameterised SQL, no
string interpolation of ids. CI is green.

## Verification
- 4 new unit tests plus `test_backfill_vpn_stop.py` pass locally. Ruff is clean on the new test file; the source
  file's remaining UP0xx warnings were already there, and the additions follow the file's existing `Optional`/`List`
  style.
- Ran the same filter against the local warehouse with the 1,100-id list from session c9: it returns in ~8 s on
  the `int_events_union` view.

## Scans
Secrets: clean. Fabricated data: none. Personal data: none. Destructive changes: none (read-only filter).

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The file's typing style (`Optional`, `List`) predates the UP rules. A repo-wide `ruff --fix` pass would clear it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1809, four parts; `Closes #1809` |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | batch-failure-reasons.md section |
| Tests | ✅ | no DB/network |

## Verdict
**approve-with-nits.**
