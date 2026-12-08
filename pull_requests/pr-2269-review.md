---
pr: 2269
branch: fix/2268-keep-suiteone-archive
title: "fix(meetings): keep the archived Tuscaloosa SuiteOne documents through every rebuild"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 03b1e5bf6f45a4593de9ee7366e8641ad79c1833
verdict: approve
---

# PR Review: fix(meetings): keep the archived Tuscaloosa SuiteOne documents through every rebuild

## Summary

Automated review (#648) for PR #2269 on `fix/2268-keep-suiteone-archive`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_meeting_document.odcs.yaml`
- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/marts/event_meeting_document.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/tests/assert_suiteone_archive_documents_are_served.sql`
- `pull_requests/pr-2269-review.md`

## CI Status

See the PR checks on `03b1e5bf6f45`.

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
