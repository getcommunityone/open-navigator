---
pr: 5851
issue: 5785
branch: fix/5785-reels-hide-missing-youtube
title: "fix(reels): hide YouTube clips whose video is gone on card, strip, and served list (#5785)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 24be7c93916f05e4c9a4aca0f2a174bddf7e88fd
verdict: approve-with-nits
---

## What I checked

- Read the whole diff, and a second reader reviewed the version before it. That review found that `reel.sql` could not build (a missing comma), that a clip was only checked before Play, and that a dry run held a lock on `public.reel` for hours. All are fixed, and so are the counts, the picked clip and the answers that were never cleared.
- 42 Python tests pass: the checker, its queue on a throwaway Postgres, the nightly order and the comma check over every model. 110 web tests pass. GitHub's full suites pass.
- `reel.sql`, rendered against the local warehouse's tables: Postgres plans it.
- 50 of the newest clip videos checked without saving: 1 is gone.

## 🔴 Blocking

None.

## 🟡 Should fix

None in this change.

## Nits

- Nothing runs the checker on a schedule yet. Until it does, `/reels` and Home still leave out a gone clip as they meet it.
- A video that goes private while the page is open is looked at once, so it stays until the page is opened again.

## Privacy and safety

- One picture a second from `i.ytimg.com`, named `open-navigator`, and a 403 or 429 stops the run. No key, no quota, no sign-in.
- No recording, transcript or bronze row is deleted.
