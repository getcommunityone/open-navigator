---
pr: 2942
branch: feat/2929-openpublica-topic-readings
title: "feat(dbt): Open Publica meetings with Jev readings feed topic_meeting_lean and proposition_meeting_reading"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: dea782db00ff0754fbdd593c816a606194242d50
verdict: approve
---

# PR Review: feat(dbt): Open Publica meetings with Jev readings feed topic_meeting_lean and proposition_meeting_reading

## Summary

Automated review (#648) for PR #2942 on `feat/2929-openpublica-topic-readings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_outcomes.py`
- `api/routes/topic_timeline.py`
- `api/topic_readings.py`
- `dbt_project/contracts/proposition_meeting_reading.odcs.yaml`
- `dbt_project/contracts/topic_meeting_lean.odcs.yaml`
- `dbt_project/models/marts/_schema_proposition_meeting_reading.yml`
- `dbt_project/models/marts/_schema_topic_meeting_lean.yml`
- `dbt_project/models/marts/proposition_meeting_reading.sql`
- `dbt_project/models/marts/topic_meeting_lean.sql`
- `pull_requests/pr-2942-review.md`
- `tests/db/test_topic_meeting_lean_non_meeting_1305.py`
- `tests/test_api_topic_readings_openpublica_url.py`
- `web_docs/docs/development/topic-meeting-lean.md`

## CI Status

See the PR checks on `dea782db00ff`.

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
