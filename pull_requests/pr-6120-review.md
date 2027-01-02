---
pr: 6120
branch: refactor/6119-retire-dc-decision
title: "refactor(topics): read data center decisions from topic_decision"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: github-actions
head_sha: 8be527cef081226baa99c86944659e81477a3b85
verdict: approve
---

# PR Review: refactor(topics): read data center decisions from topic_decision

## Summary

Automated review (#648) for PR #6120 on `refactor/6119-retire-dc-decision`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_drill.py`
- `api/routes/data_centers.py`
- `api/routes/topic_caption_facts.py`
- `api/routes/topic_question_readings.py`
- `api/routes/topic_relevance.py`
- `dbt_project/models/intermediate/int_data_center_openpublica__vote.sql`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/models/marts/topic_decision.sql`
- `dbt_project/tests/assert_dc_vote_sums_match_decisions.sql`
- `tests/test_api_data_center_decisions.py`
- `tests/test_api_topic_caption_facts.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/data-center-meeting-lean.md`
- `web_docs/docs/development/data-center-who-spoke-up.md`
- `web_docs/docs/development/shared-topic-tables.md`
- `web_docs/docs/development/story-captions.md`
- `web_docs/docs/development/story-vote-direction-and-phone-fit.md`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `8be527cef081`.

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
