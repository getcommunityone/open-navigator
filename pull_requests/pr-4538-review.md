---
pr: 4538
branch: feat/3323-reading-school-board
title: "feat(privacy): hold out school board recordings the unit readings found (#3323)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: c52400514c94957cc342d7246e6b4af58cd797b5
verdict: approve-with-nits
---

# PR Review: school board recordings from the unit readings (#3323)

## Summary

Ports `stg_meeting_reading__meeting` from the #3006 branch (with its empty-if-missing guard) and adds a last
`reading` rule to `int_school_board_recording`. Three more recordings are held out of the served marts.

## Checks

- Built the staging and intermediate models; unique/not_null/accepted_values pass. Reading adds 3 recordings.
- The #3011 held-out test lists 7 rows: two Montgomery recordings still in the protected `meeting_comment` and
  `meeting_passage_speaker`. Both read the list; their next build removes them (the sync macro deletes).
- Python tests touching `_staging.yml`, protected tags and ODCS: 136 passed.

## Rules

- Privacy (minors and students): widens the hold-out; nothing new is served. Internal models only.
- Protected marts not rebuilt here; the PR names the build for the owner.
- dbt for SQL; no Python change. Docs updated in the same PR.

## Nits

- The bronze table's builder is still only on the #3006 branch; the source description says so.
