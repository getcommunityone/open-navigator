---
pr: 4047
branch: perf/1364-topic-passage
title: "perf(dbt): precomputed topic_passage windows for nonprofits named in a topic meeting"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: bae4381c31bf76d2b0a70dfb24637b44251d85db
verdict: approve
---

# PR Review: perf(dbt): precomputed topic_passage windows for nonprofits named in a topic meeting

## Summary

Automated review (#648) for PR #4047 on `perf/1364-topic-passage`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/topic_passage_sync.sql`
- `dbt_project/models/intermediate/int_topic_organization__named_in_meeting.sql`
- `dbt_project/models/marts/_schema_topic_passage.yml`
- `dbt_project/models/marts/topic_passage.sql`
- `web_docs/docs/development/topic-organizations.md`

## CI Status

See the PR checks on `bae4381c31bf`.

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
