---
pr: 2932
branch: feat/2904-openpublica-data-centers
title: "feat(dbt): Open Publica meetings, votes and comments feed the data center figures"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 2cefde07ee1b739e8f07bf9e970ff5ece386e296
verdict: approve
---

# PR Review: feat(dbt): Open Publica meetings, votes and comments feed the data center figures

## Summary

Automated review (#648) for PR #2932 on `feat/2904-openpublica-data-centers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/data_center_drill.py`
- `dbt_project/contracts/data_center_decision.odcs.yaml`
- `dbt_project/contracts/data_center_meeting_lean.odcs.yaml`
- `dbt_project/contracts/data_center_meeting_mention.odcs.yaml`
- `dbt_project/contracts/data_center_meeting_position.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/models/intermediate/_schema_int_data_center_openpublica.yml`
- `dbt_project/models/intermediate/int_data_center_openpublica__passage.sql`
- `dbt_project/models/intermediate/int_data_center_openpublica__vote.sql`
- `dbt_project/models/marts/_schema_data_center_decision.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/data_center_decision.sql`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `dbt_project/models/marts/data_center_meeting_mention.sql`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/tests/fixtures/dc_mention_yt_passage_fixture.csv`
- `dbt_project/tests/fixtures/dc_op_meeting_fixture.csv`
- `dbt_project/tests/fixtures/dc_op_yt_passage_fixture.csv`
- `tests/test_api_data_center_drill.py`
- `web_docs/docs/development/data-center-meeting-lean.md`
- `web_docs/docs/development/openpublica-votes-and-comments.md`

## CI Status

See the PR checks on `2cefde07ee1b`.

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
