---
pr: 2273
branch: feat/2271-meeting-date-confidence
title: "feat(dbt): correct Open Publica meeting dates on evidence, with a confidence, and list our own date conflicts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: 7132a8bba6d0b9c4bef93f831793dc88d6c5eea4
verdict: approve-with-nits
---

# PR Review: feat(dbt): correct Open Publica meeting dates on evidence, with a confidence

## Summary

A macro reads the date a meeting states at call to order (figures or words) and the weekday said with it. Two
intermediate tables hold it per transcript. `meeting_openpublica.meeting_date` now moves off Open Publica's date only
on evidence (high or medium confidence, 1-3 days earlier), with `meeting_date_confidence`, `meeting_date_source`,
`openpublica_meeting_date` and `spoken_meeting_date`. `meeting_date_review` (gold, not served) lists our own
conflicts for a person; `event_meeting` is untouched.

## Scans

- Secrets: none. Fabricated data: none; every date traces to a source column and the source is named per row.
- Personal data: none added (dates and weekdays only). Destructive changes: none; `meeting_openpublica` keeps
  65,231 rows, column names the API reads are unchanged.

## Checks

- Transformations are in dbt (CLAUDE.md). PK and FK declared on `meeting_date_review`; contract enforced; ODCS
  contract for `meeting_openpublica` regenerated.
- `dbt ls --select meeting_openpublica+ meeting_date_review+`: no downstream models.
- `dbt build` of the 4 models: PASS=33, ERROR=0. Required CI on this head.
- The rule matches the owner's ask (2026-12-07, issue comment): no source wins by default; a caption date alone
  never moves a date.

## Nits

- 🔵 `int_event_meeting__spoken_date` reads every transcript's opening on each build (486 s). Follow-up #2275 makes it
  incremental.
- 🔵 `spoken_weekday_for_match` builds a regex from the matched words; they are letters, digits and hyphens only, so
  this is safe, but worth knowing if the pattern ever widens.
