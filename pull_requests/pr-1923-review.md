---
pr: 1923
branch: fix/1914-channel-says-gaps
title: "fix(youtube): channel_says checks channels titles miss, and stops misreading mentions and own-name hosts"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: 45728625
verdict: approve-with-nits
---

# PR Review: channel_says checks channels titles miss, and stops misreading mentions and own-name hosts

## Summary
These are focused changes on top of #1862's `channel_government_mismatch`:
- `--channel-disagrees` scan mode;
- an ownership-phrase gate and a "located in" guard for description claims;
- own-name host agreement that still respects another state code;
- state agency hosts ignored;
- trailing-word lookup for claims like "channel of orange".

There's a docs section in `youtube-discovery.md`. CI is green.

## Verification
- 7 new tests, plus #1862's tests and the metadata tests: 40 pass. Each #1914 case is checked on #1862's own
  function before and after.
- **Live scan, local warehouse:** channel-only disagreements dropped from 143 (mostly noise) to 7. All 7 are
  genuine judgment calls already on the owner's review sheet. Title hits are unchanged in shape (38).

## Scans
Secrets: clean. Fabricated data: none. Personal data: none. Destructive changes: none; the scan is read-only.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The pre-existing `_NOT_A_PLACE` drops "new", so "Town of New Milford, CT" suggests Milford. It's documented in
  the PR and is review-only.
- The ruff warning count in the module went from 40 to 42; these are the UP-style warnings the file already had.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1914, `Closes #1914` |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | youtube-discovery.md |
| Tests | ✅ | no network/DB |

## Verdict
**approve-with-nits.**
