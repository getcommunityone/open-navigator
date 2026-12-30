---
pr: 5663
branch: feat/5662-old-job-version-alert
title: "feat(core-lib): alert when a scheduled job still runs an old version after its fix merged"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: f86b6eb4a3fb86382f2445f37e41d9c869de8b60
verdict: approve
---

# PR 5663 review

## Summary
The job watcher tells the admin once when an installed scheduled job no longer matches the merged version.

## Scope of Change
- `core_lib.job_watch` and `core_lib.systemd_units`, their tests, and `job-alerts.md`. It only reads unit files; it installs nothing.

## Checks
- The alert holds a job name and a command: no log text, path, token or personal data.
- A state file saved by the old version loads, so the first check after the merge doesn't repeat old alerts.
- A dry run on the real machine names the one job that is out of date.

## Findings
- Blocking: none.
- Nit: if every jobs checkout is busy, the watcher can run from an older one and compare with that.

## CI Status
Read on the PR's Checks tab; merged only with every required check green.
