---
pr: 3000
branch: fix/2997-topic-year-dc-no-item
title: "fix(map): the home topic map leaves out data center meetings with no data center item"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 91cc782b2f36e927f658649c8ca0b8eb1003e3ee
verdict: approve
---

# PR Review: fix(map): the home topic map leaves out data center meetings with no data center item

## Summary

Automated review (#648) for PR #3000 on `fix/2997-topic-year-dc-no-item`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/tests/topic_meeting_year_dc_excludes_no_item.sql`
- `pull_requests/pr-3000-review.md`
- `tests/db/test_student_event_exclusions_2030.py`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `91cc782b2f36`.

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
