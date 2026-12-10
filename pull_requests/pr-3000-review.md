---
pr: 3000
branch: fix/2997-topic-year-dc-no-item
title: "fix(map): the home topic map leaves out data center meetings with no data center item"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 4363d5b7527f7b014250d4363aad208e3b365df3
verdict: approve
---

# PR Review: fix(map): the home topic map leaves out data center meetings with no data center item

## Summary

Automated review (#648) for PR #3000 on `fix/2997-topic-year-dc-no-item`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/topic_meeting_year.sql`
- `dbt_project/tests/topic_meeting_year_dc_excludes_no_item.sql`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `4363d5b7527f`.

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
