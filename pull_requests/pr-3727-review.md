---
pr: 3727
branch: fix/3178-topic-place-meeting-align
title: "fix(dbt): align topic_place_meeting with topic_meeting_year sources and deduplication"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: 919a798edcd23fd6eaf97b3958b0a22126d1c158
verdict: approve
---

# PR Review: fix(dbt): align topic_place_meeting with topic_meeting_year sources and deduplication

## Summary

Automated review (#648) for PR #3727 on `fix/3178-topic-place-meeting-align`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_place_meeting.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_place_meeting.yml`
- `dbt_project/models/marts/topic_place_meeting.sql`
- `dbt_project/tests/assert_topic_place_meeting_within_topic_meeting_year.sql`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `919a798edcd2`.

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
