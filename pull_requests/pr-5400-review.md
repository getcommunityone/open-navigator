---
pr: 5400
branch: perf/1364-topic-passage-window-rescue
title: "perf(topics): scope topic_passage to 12-month window and refine named-in-meeting matching (#1364)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: bb4b43ca5ac9e7b16b3e46330e97900689e16883
verdict: approve
---

# PR Review: perf(topics): scope topic_passage to 12-month window and refine named-in-meeting matching (#1364)

## Summary

Automated review (#648) for PR #5400 on `perf/1364-topic-passage-window-rescue`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/topic_passage_sync.sql`
- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_topic_organization__name_candidate.sql`
- `dbt_project/models/intermediate/int_topic_organization__named_in_meeting.sql`
- `dbt_project/models/marts/_schema_topic_passage.yml`
- `dbt_project/models/marts/topic_passage.sql`
- `tests/db/test_named_in_meeting_1364.py`
- `web_docs/docs/development/topic-organizations.md`

## CI Status

See the PR checks on `bb4b43ca5ac9`.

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
