---
pr: 3277
branch: feat/3265-openpublica-summary-topic
title: "feat(dbt): tie Open Publica meetings to topics from their stored summary (#3265)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: afc577984241f26e319cdd2d3f5e381c3fe434f0
verdict: approve
---

# PR Review: feat(dbt): tie Open Publica meetings to topics from their stored summary (#3265)

## Summary

Automated review (#648) for PR #3277 on `feat/3265-openpublica-summary-topic`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/contracts/topic_summary_link.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_openpublica_summary_topic.yml`
- `dbt_project/models/intermediate/int_openpublica_summary__topic.sql`
- `dbt_project/models/marts/_schema_topic_summary_link.yml`
- `dbt_project/models/marts/topic_summary_link.sql`
- `tests/test_api_topic_summary_meetings.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/components/TopicSummaryMeetings.test.tsx`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/topic-meeting-lean.md`

## CI Status

See the PR checks on `afc577984241`.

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
