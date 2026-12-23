---
pr: 5121
branch: fix/1775-backup-live-database
title: "fix(hosting): back up the live database's own tables daily, not the old database's"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: claude-code
head_sha: bfa8c5433
verdict: approve-with-nits
---

# PR Review: fix(hosting): back up the live database's own tables daily, not the old database's

Read by a second reviewer agent, then each finding was checked against the code.

## Scans

Secrets: none in the diff. Personal data: the dump holds names and emails. It is written outside the repository, readable by the owner's user only, and its contents are never logged or sent in an alert. The owner approved the daily read-only run on 2026-12-16 (#1775). The Google Drive copy stays off until the owner names the account.

## Findings

### 🔴 Blocking (Critical)

None left.

### 🟡 Should fix (Important)

All fixed here, each with a test:

- A hung or stopped run sent no alert and left a part-written file with personal data.
- A dump missing some tables counted as a success. A live dump is now read back and fails without the tables the live site is known to have.
- A dev dump could delete the live site's old files.
- The database password was on the command line.

### 🔵 Nit (Minor)

- The timer isn't installed until this merges, because the job runs from `main`.

## Checked

- 29 tests pass. Two real dumps of the live database, 7 seconds each. The first was restored into an empty throwaway Postgres: 13 tables, with the same row counts as the live site.

## Verdict

Approve with nits.
