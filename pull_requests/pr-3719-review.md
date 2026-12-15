---
pr: 3719
branch: docs/2044-suiteone-snapshot-note
title: "docs(meeting-documents): explain the Tuscaloosa SuiteOne snapshot and its guard test"
author: claude (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: 7ef1031
verdict: approve
---

# PR Review: docs(meeting-documents): explain the Tuscaloosa SuiteOne snapshot and its guard test

## Summary

Refs #2044. Docs only: one new section in `web_docs/docs/development/meeting-documents.md`. Every claim was checked
against the code on main: the `served` CTE in `event_meeting_document.sql` (live row wins), the source in
`_staging.yml`, and the error-severity test `assert_suiteone_archive_documents_are_served.sql`.

## Scope of Change

- `web_docs/docs/development/meeting-documents.md`: new section.
- `pull_requests/pr-3719-review.md`: this file.

## CI Status

The Documentation Build is read on the head commit before merge.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none. The pg_dump path is named only as "the owner's machine".
- Fabricated data: none. The 2,626 and 469 counts are quoted from the issue's own measurement (2026-12-06).
- Personal data: none.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

## Nits
- None.
