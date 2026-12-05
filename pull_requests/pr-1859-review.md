---
pr: 1859
branch: fix/1854-channel-says
title: "fix(youtube): the wrong-town check reads the channel's own description and website"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: c8c90d5c
verdict: approve-with-nits
---

# PR Review: the wrong-town check reads the channel's own description and website

## Summary
Two new modules and a scan change:
- `channel_about_fetch`: YouTube Data API `channels.list`. It fills empty description and link columns only and
  never adds channel rows.
- `channel_says`: pure parser of ownership phrases and website hosts.
- `channel_government_mismatch` reports the new evidence on every hit and has a `--channel-disagrees` mode.

There's a docs section in `youtube-discovery.md`. CI is green.

## Verification
- 11 new tests on verbatim descriptions plus the existing mismatch tests pass (37), and ruff is clean.
- **Live run:** fetching cost 27 API calls; 875/1,336 channels have a description. The first scan surfaced
  location-mention false positives ("a village in Sangamon County"), a "County of Norfolk" → town mix-up and a
  `co`-prefix bug (`covington` read as county + `vington`). All three were fixed with tests.
- **Second scan:** 30 disagreements with a suggestion. 23 were applied through #1853 after a manual read; 7 doubtful
  ones went to the owner. This matches the documented roughly 80% precision, which is why suggestions are reviewed
  and not auto-applied.

## Scans
Secrets: clean. The API key is read from env and never logged. Fabricated data: none. Personal data: none.
Destructive changes: none; it fills NULLs only.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### 🔵 Nits
- The ownership window (40 chars before the phrase) can pick up the channel's *own* "City of X" before a
  "located in Y County" phrase (seen on Ballinger TX). It's flagged as doubtful in the review; a tighter window or
  sentence split is a possible follow-up.
- `_SCAN_SQL` keys on `b.channel_id`, not `youtube_channel_id`, the same as before this PR.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1854, `Closes #1854` |
| New Python in `packages/` | ✅ | `python -m` CLIs |
| Docs | ✅ | youtube-discovery.md |
| Tests | ✅ | no network/DB |

## Verdict
**approve-with-nits.**
