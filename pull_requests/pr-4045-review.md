---
pr: 4045
branch: fix/4041-impossible-document-dates
title: "fix(dbt): a document with an impossible date keeps its link and loses the date"
author: claude (local session)
reviewed_at: 2026-12-16
reviewer: the authoring session (no second reader)
verdict: approve
---

# PR Review: fix(dbt): a document with an impossible date keeps its link and loses the date

## Summary
Closes #4041. `event_meeting_document.doc_date` is null when it is more than 365 days ahead, or after today on minutes. The `source` test lists every meeting platform.

## Scans
Secrets, fabricated data, personal data, destructive changes: clean. No row is dropped.

## Findings
None blocking. Nit: the agenda of a meeting dated within a year by mistake still shows its wrong date.

## Tests
The new unit test fails without the change and passes with it. The other three pass.
