---
pr: 5125
branch: fix/3329-reviewed-false-alarms
title: "fix(youtube): move four channels to the right state and check every state for wrong filings"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: 91abc4abd
verdict: approve-with-nits
---

# PR Review: fix(youtube): move four channels to the right state and check every state for wrong filings

Reviewed by the session that wrote it.

## Scans

Secrets, fabricated data, privacy, neutrality: nothing found. The seeds hold public meeting titles and place names, no person. No row is deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Checked on the local warehouse on 2026-12-23:

- Each channel correction rests on the whole channel's captions, not one video: Lowell names Michigan 1,684 times and Arkansas 3; Commerce names Texas 1,244 and Colorado 7; Sunbury names Pennsylvania 415 and Ohio 14; Washington County names Arkansas 3,311 and District of Columbia 0.
- None of the four channels had an earlier seed row.
- With the reviewed list applied, the check flags 17 recordings, all known misfilings, and 0 in Alabama.

### 🔵 Nit (Minor)

- The place rows (Reno and Virginia, for example) would hide a real misfiling between those two. The filed state is part of the match to keep that narrow.
- The corrections show on the site only after the seeds load and the tables rebuild.

## Verdict

Approve with nits.
