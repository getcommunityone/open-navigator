---
pr: 6029
branch: feat/6027-speaker-orgs-and-official-ids
title: "feat(side-reasons): tie speakers to stated businesses/orgs and official profiles (#6027)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: e15857da65b47d8ad83f23b5035514293391eb06
verdict: approve
---

# PR Review: feat(side-reasons): tie speakers to stated businesses/orgs and official profiles (#6027)

## Summary

Automated review (#648) for PR #6029 on `feat/6027-speaker-orgs-and-official-ids`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topic_question_readings.py`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_topic_place_reason.yml`
- `dbt_project/models/intermediate/int_topic_place_reason_speaker.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/_schema_meeting_speaker_capacity.yml`
- `dbt_project/models/marts/_schema_side_reasons.yml`
- `dbt_project/models/marts/meeting_reading_side.sql`
- `dbt_project/models/marts/meeting_reading_side_reason.sql`
- `dbt_project/models/marts/meeting_speaker_capacity.sql`
- `dbt_project/models/marts/topic_place_reason_person.sql`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/stg_meeting_side_reason.sql`
- `packages/llm/src/llm/claude/side_reasons.py`
- `packages/llm/src/llm/claude/tests/test_side_reasons.py`
- `packages/llm/src/llm/mentions/capacity.py`
- `packages/llm/src/llm/mentions/tests/test_capacity.py`
- `tests/test_api_topic_question_readings.py`
- `web_app/src/components/home/SideReasons.tsx`
- `web_app/src/components/home/sideReasons.test.tsx`
- `web_app/src/components/home/sideReasons.ts`
- `web_app/src/lib/api.types.ts`
- `web_docs/docs/development/meeting-mentions.md`
- `web_docs/docs/development/side-reasons.md`

## CI Status

See the PR checks on `e15857da65b4`.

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
