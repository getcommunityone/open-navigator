---
pr: 3165
branch: fix/3157-meetings-read-on-topic
title: "fix(dbt): meetings_read counts the meetings read on the topic, so read never exceeds found"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: fc6971f7f32e73957b57f3d43e9bfdd6b8862076
verdict: approve
---

# PR Review: fix(dbt): meetings_read counts the meetings read on the topic, so read never exceeds found

## Summary

Automated review (#648) for PR #3165 on `fix/3157-meetings-read-on-topic`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/contracts/topic_place_reading.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/topic_place_reading.sql`
- `web_app/src/components/home/questionReads.test.ts`
- `web_app/src/components/home/questionReads.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/map-colour-rule.md`
- `web_docs/docs/development/meeting-reading-tables.md`

## CI Status

See the PR checks on `fc6971f7f32e`.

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
