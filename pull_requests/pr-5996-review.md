---
pr: 5996
issue: 5883
branch: fix/5883-topic-nightly-database-restart
title: "fix(hosting): the nightly topic job tries a step again after a database restart"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code (self-review)
head_sha: 4110851f67566ef4a2a87f806eb22f177a6ce9e6
verdict: approve-with-nits
---

# PR Review: the nightly topic job tries a step again after a database restart

## Summary

A nightly dbt step that loses the database to a restart waits for it and runs once more. Any other failure stops the night.

## Checked

- The new tests use no database and failed before the change. They cover both cases in the issue, and the limits.
- Whole suite: 15,640 passed, 120 skipped. One test fails in this container on `main` too (its background shell ignores the interrupt the test sends); it passes run normally.
- A restart is seen by the database's own start time, so dbt's log is never read and a quick restart isn't missed.
- Running a step twice is safe: a model that failed rolled back, and the incremental ones add only what is missing.
- Scans: no secrets, no served made-up data (test data is invented), no personal data.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. It has not met a real restart.

### 🔵 Nit (Minor)

- The second try counts toward the 4-hour limit of the service.
- When the database didn't answer before the step, a failure is treated as an ordinary one.
