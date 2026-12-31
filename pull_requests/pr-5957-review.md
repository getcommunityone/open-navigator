---
pr: 5957
issue: 5952
branch: fix/5952-clip-rules-double-spaces
title: "fix(reels): check captions with single spaces, so a home address can't slip by (#5952)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: f5fe9417d25f33b72124e8f4ae3f374c6fbf170c
verdict: approve-with-nits
---

## What I checked

- Read the whole diff: every word rule of the clip model now reads the single-spaced text, and nothing else changes.
- Before the change, 4,087 topic clips had doubled spaces and 6 of them slipped past a home-address rule.
- Built on the local warehouse: 2 unit tests and 14 data tests pass. Clips went from 22,254 to 22,248, exactly the 6, and a recount finds 0 that a rule would catch only with single spaces.
- Python tests that read the clip rules: 5 pass. The screening tool already reads single-spaced text, so both sides agree.

## 🔴 Blocking

None.

## Nits

- The 6 clips leave the Reels page at the next build of `reel` (5:30 AM nightly).

## Privacy, safety and spending

- This only holds more clips back. No paid run, nothing deleted.
