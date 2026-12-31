---
pr: 5953
issue: 5725
branch: feat/5725-nightly-meeting-platforms
title: "feat(platforms): read agendas, minutes and upcoming meetings every night (#5725)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 6e30270c7468fb2010080f50216dba27168e8991
verdict: approve-with-nits
---

## What I checked

- Read the nightly job, the due list, the refusal memory and the writes. A second reader found seven faults, two of them blocking (12 PrimeGov portals read at once; one failed read could drop a working portal for good). All seven were fixed and re-tested.
- The merged agenda work (#5889) reads `bronze_meeting_agenda_item` inside `upcoming_meeting` and `place_platform_meeting`, and both are in this job's list, so new agendas reach the "Coming up" cards the same night.
- Since that review: PrimeGov's 2-second pause now also holds from one portal to the next, and one refusal stops all of PrimeGov for the run, with a test. The three CodeQL notes were loose host-name checks in tests and are now exact.
- Tests: 317 across the job, brief, readers and database files, then 329 across the reader files after the last change.

## 🔴 Blocking

None.

## 🟡 Should fix

- The whole job hasn't run end to end yet, and the portal speed was measured on 40 portals only. Compare `portals_read` with `portals_left` after the first nights: the weekly round needs about 1,500 portals a night.

## Nits

- A platform that stops answering shows in the morning brief, with no phone alert.
- If another build holds the lock from 4:40 to 5:00 AM, that night's build is skipped with an alert, and the next night publishes what was read.
- `event_meeting_document` is not rebuilt here: it is tagged `protected_after_drop`, which only the owner can release.

## Privacy, safety and spending

- No paid model is asked. Nothing is deleted: a new read never empties a value we hold, and a table that shrinks more than 10% is reported.
- Government meeting sites only, as `open-navigator`, one request at a time per host. A 403, 429 or bot check stops the host for 7 days. eBoard is left out until #5885 is settled.
