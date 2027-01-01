---
pr: 6015
branch: feat/6014-daily-email-more-lines
title: "feat(coverage): mayor, council, speaker labels, topics, decisions and frames in the daily email (#6014)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: claude-code
head_sha: 9369875bab07c9f6420a16ff39f803c6a63ec504
verdict: approve
---

# PR Review: feat(coverage): mayor, council, speaker labels, topics, decisions and frames in the daily email (#6014)

## Summary

The daily coverage email's sections gain six lines: mayor, council, speakers told apart, topics, decisions and frame analysis,
each with the share of people, the number of governments and their share. `--summary` prints the short form the owner reads.

## Scope of Change

- `dbt_project/macros/body_membership.sql`
- `dbt_project/models/marts/coverage_daily.sql`
- `packages/core-lib/src/core_lib/coverage_report.py`
- `packages/core-lib/tests/test_coverage_report_4445.py`
- `tests/db/test_holds_council_seat_6014.py`
- `web_docs/docs/development/coverage-daily-report.md`

## CI Status

See the PR checks on `9369875bab07`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Counts only: no name, title or address of a person reaches the email.
- The shared title rules are reused, and the new one is tested on real titles, including staff and other boards that must not count.
- A kind a source can't carry says "not available", never 0.
- Run read-only on the local warehouse before the PR: no duplicate key.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The first email after the merge shows "new" beside these lines, because there is no earlier day to compare with.

## Verdict

**approve**
