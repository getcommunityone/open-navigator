---
pr: 4194
branch: docs/4185-bronze-subfolders
title: "docs(dbt): describe bronze and staging-subfolder models and columns"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 29c6d21f1f3bc6cf2c605d7bd1c9d22c56a396af
verdict: approve
---

# PR Review: docs(dbt): describe bronze and staging-subfolder models and columns

## Summary

Automated review (#648) for PR #4194 on `docs/4185-bronze-subfolders`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/bronze/_bronze__models.yml`
- `dbt_project/models/bronze/_schema_bronze_openpublica_comment_speaker.yml`
- `dbt_project/models/staging/data_centers/_schema_stg_data_center_inventories.yml`
- `dbt_project/models/staging/data_centers/_schema_stg_data_centers.yml`
- `dbt_project/models/staging/deflock/_schema_stg_deflock.yml`
- `dbt_project/models/staging/law/_schema_stg_law.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_comment_segment.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_digest.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_pass2.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_speaker_capacity.yml`
- `dbt_project/models/staging/ordinances/_schema_stg_ordinances.yml`
- `dbt_project/models/staging/policy_questions/_staging_policy_questions.yml`
- `dbt_project/models/staging/shelters/_schema_stg_shelters.yml`

## CI Status

See the PR checks on `29c6d21f1f3b`.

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
