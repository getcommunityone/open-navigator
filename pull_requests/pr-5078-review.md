---
pr: 5078
branch: fix/5077-jobs-checkout-slots
title: "fix(core-lib): start each scheduled job on the current main while another one runs"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 6e68e60147c91bfa1214f47eebbfc987ab5849c4
verdict: approve-with-nits
---

# PR Review: fix(core-lib): start each scheduled job on the current main while another one runs

Read by an independent reviewer, who also ran the code on throwaway git repositories. Each finding was then checked.

## Scans

Secrets, fabricated data, personal data, privacy, neutrality: nothing found. No data, warehouse or cloud change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Fixed here: an extra checkout cut off half way (killed, disk full) was called edited on every later run and never repaired. The next job now finishes it. Tested for a cut at each of the three steps.
- Fixed here: an error from the file system while a checkout is made ready crashed the job with no alert.

### 🔵 Nit (Minor)

- Fixed here: a missing venv under `--even-if-stale` and an empty alert reason.
- The launcher itself runs from the first checkout, so a change to the launcher takes effect once that checkout next moves. The job it starts is current either way.
- A first checkout with edits now only warns in the log, because the job has another one to run from.

## Checked

The change from exclusive to shared lock (only under the pick lock), the lock's life across `execve`, stop signals, the `-` prefixes in the units, how the launched modules find the repository, and the docs against the code.

## After merging

Install the units only once the first checkout holds this code; until then the installed units keep working as they are.

## Verdict

Approve with nits.
