---
pr: 3683
branch: fix/2695-event-meeting-key-readers
title: "fix(dbt): resolve remaining meeting readers through the video"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: eafc93b406e1a30677a7f1c28376bcde64dc1d08
verdict: approve
---

# PR Review: fix(dbt): resolve remaining meeting readers through the video

## Summary

Automated review (#648) for PR #3683 on `fix/2695-event-meeting-key-readers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `dbt_project/contracts/job_claim.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_decision.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/_schema_decision_context.yml`
- `dbt_project/models/marts/_schema_event.yml`
- `dbt_project/models/marts/_schema_job_claim.yml`
- `dbt_project/models/marts/_schema_meeting_browse.yml`
- `dbt_project/models/marts/_schema_public_comment.yml`
- `dbt_project/models/marts/data_center_decision.sql`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/models/marts/decision_company_mention.sql`
- `dbt_project/models/marts/job_claim.sql`
- `dbt_project/models/marts/mdm_bridge_event_analysis.sql`
- `dbt_project/models/marts/meeting_browse.sql`
- `dbt_project/models/marts/public_comment.sql`
- `dbt_project/models/staging/data_centers/_schema_stg_data_centers.yml`
- `dbt_project/models/staging/data_centers/stg_job_claim_ai.sql`
- `tests/test_api_meeting_provenance.py`
- `web_docs/docs/development/analysis-provenance.md`
- `web_docs/docs/development/data-center-jobs.md`
- `web_docs/docs/development/event-meeting-stable-ids.md`

## CI Status

See the PR checks on `eafc93b406e1`.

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
