---
pr: 2269
branch: fix/2268-keep-suiteone-archive
title: "fix(meetings): keep the archived Tuscaloosa SuiteOne documents through every rebuild"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 4d1dc3dee31769ec67774b36c1ad284b024fcc2f
verdict: approve
---

# PR Review: fix(meetings): keep the archived Tuscaloosa SuiteOne documents through every rebuild

## Summary

Automated review (#648) for PR #2269 on `fix/2268-keep-suiteone-archive`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/marts/event_meeting_document.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/tests/assert_suiteone_archive_documents_are_served.sql`

## CI Status

See the PR checks on `4d1dc3dee317`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
