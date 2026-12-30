---
pr: 5655
branch: fix/5549-body-name-not-tuscaloosa
title: "fix(dbt): clear a leftover Tuscaloosa label from other cities' meetings"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: d79a89700d7c917fb5f3d2b7ba91cee7000da1b4
verdict: approve
---

# PR Review: fix(dbt): clear a leftover Tuscaloosa label from other cities' meetings

## Summary

Automated review (#648) for PR #5655 on `fix/5549-body-name-not-tuscaloosa`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_meeting.odcs.yaml`
- `dbt_project/macros/clear_demo_body_name.sql`
- `dbt_project/models/marts/_schema_event_extractions.yml`
- `dbt_project/models/marts/event_meeting.sql`
- `dbt_project/tests/assert_event_meeting_jurisdiction_not_tuscaloosa_demo.sql`
- `tests/db/test_event_meeting_demo_body_name_5549.py`
- `web_docs/docs/development/analysis-model-preference.md`

## CI Status

See the PR checks on `d79a89700d7c`.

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
