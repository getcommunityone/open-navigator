---
pr: 4430
branch: fix/4423-job-watch-test-wait
title: "fix(core-lib): a descriptor that closes mid-scan no longer hides a running job"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 0aa8d72f0b00e908febdac3b97f49ab74936a423
verdict: approve
---

# PR Review: a descriptor that closes mid-scan no longer hides a running job (#4423)

## Summary

`running_jobs` caught `OSError` around a whole process, so one descriptor closing between the listing and the
`readlink` skipped the process. That made `test_it_finds_a_real_process_by_the_log_it_writes` fail now and then in
CI (seen on #4417), and could make the job watcher miss a busy job for one scan. The error is now caught per
descriptor; a process that is gone is still skipped by the outer handler.

## Checks

- New test with a fake `/proc` (one unreadable descriptor, one log): fails without the fix, passes with it.
- `test_job_watch_4344.py`: 20 passed; the two process tests passed 30 runs in a row. Ruff check clean.

## Rules

Test and library only. No data, privacy, neutrality or docs impact; the watcher's behaviour is unchanged apart from
the missed scan.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

None.

## Verdict

**approve**
