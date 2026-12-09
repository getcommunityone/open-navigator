---
pr: 2849
branch: feat/2821-meeting-body-type
title: "feat(dbt): meeting_body_type names the body that held each recorded meeting"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 1ca91d68ed64a1d74fcb5871474e44da9077e39a
verdict: approve
---

# PR Review: feat(dbt): meeting_body_type names the body that held each recorded meeting

## Summary

Automated review (#648) for PR #2849 on `feat/2821-meeting-body-type`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_body_type.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/int_meeting_body__name.sql`
- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/models/marts/_schema_meeting_body_type.yml`
- `dbt_project/models/marts/meeting_body_type.sql`
- `dbt_project/seeds/meeting_body_type_label.csv`
- `dbt_project/seeds/meeting_body_type_localview.csv`
- `dbt_project/seeds/meeting_body_type_pattern.csv`
- `dbt_project/tests/fixtures/meeting_body_type_label_fixture.csv`
- `dbt_project/tests/fixtures/meeting_body_type_localview_fixture.csv`
- `dbt_project/tests/fixtures/meeting_body_type_pattern_fixture.csv`
- `web_docs/docs/development/meeting-body-filter.md`

## CI Status

See the PR checks on `1ca91d68ed64`.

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
