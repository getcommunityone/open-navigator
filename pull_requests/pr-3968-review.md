---
pr: 3968
branch: fix/3966-bad-env-line
title: "fix(batch-jobs): skip a bad line in .env instead of ending the job"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (local session)
head_sha: 821f0e4233002f6fb8e401a15c53ac17904951d6
verdict: approve
---

# PR Review: fix(batch-jobs): skip a bad line in .env instead of ending the job

## Summary

One value pasted into `.env` without a name ended the Videos, Transcripts, Analyze and Reports steps, and bash printed the
value in the job log. The script now loads only `NAME=value` lines and names a bad line by number only.

## Findings

- 🔴 Blocking: none.
- 🟡 Should fix: none.
- 🔵 Nit, left: a value that spans several lines isn't supported. None exist today, and the docs say so.

## Checks

- 3 new tests run the real script; 2 fail without the fix. 93 related tests pass.
- The owner's real `.env` loads the same 142 settings before and after (names compared, values not shown).
- Reviewed by the session that wrote it, with no second reviewer. The diff is one block of shell.

## Scans

Secrets, fabricated data, personal data and destructive data changes: clean.

## Verdict

approve. CI was still queued when this was written: merge only when the required checks pass.
