---
pr: 6024
branch: fix/6022-missing-foreign-keys
title: "fix(dbt): declare the foreign keys that were missing between tables (#6022)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 73a4433cd5ef150e3fe0a813a59a3394b44c6928
verdict: approve-with-nits
---

# PR Review: fix(dbt): declare the foreign keys that were missing between tables (#6022)

## Summary

Automated review (#648) for PR #6024 on `fix/6022-missing-foreign-keys`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/body_member_speaking.odcs.yaml`
- `dbt_project/contracts/council_district.odcs.yaml`
- `dbt_project/contracts/data_center_openpublica_comment.odcs.yaml`
- `dbt_project/contracts/event.odcs.yaml`
- `dbt_project/contracts/item_interestingness.odcs.yaml`
- `dbt_project/contracts/job_claim.odcs.yaml`
- `dbt_project/contracts/jurisdiction_mapping_analysis.odcs.yaml`
- `dbt_project/contracts/legislative_district_member.odcs.yaml`
- `dbt_project/contracts/mdm_bridge_org_jurisdiction.odcs.yaml`
- `dbt_project/contracts/meeting_internet_archive.odcs.yaml`
- `dbt_project/contracts/meeting_openpublica.odcs.yaml`
- `dbt_project/contracts/nearby_place.odcs.yaml`
- `dbt_project/contracts/organization_meeting_mention.odcs.yaml`
- `dbt_project/contracts/place_platform_meeting.odcs.yaml`
- `dbt_project/contracts/topic_company.odcs.yaml`
- `dbt_project/contracts/topic_place_comment.odcs.yaml`
- `dbt_project/contracts/topic_upcoming.odcs.yaml`
- `dbt_project/macros/ensure_declared_foreign_keys.sql`
- `dbt_project/models/marts/_mdm_marts.yml`
- `dbt_project/models/marts/_schema_body_member_speaking.yml`
- `dbt_project/models/marts/_schema_canonical_argument.yml`
- `dbt_project/models/marts/_schema_council_district.yml`
- `dbt_project/models/marts/_schema_data_center_decision.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/_schema_data_center_meeting_position.yml`
- `dbt_project/models/marts/_schema_data_center_openpublica_comment.yml`
- `dbt_project/models/marts/_schema_decision_place_review.yml`
- `dbt_project/models/marts/_schema_elections.yml`
- `dbt_project/models/marts/_schema_event.yml`
- `dbt_project/models/marts/_schema_event_meeting_type.yml`
- `dbt_project/models/marts/_schema_event_policy_bill.yml`
- `dbt_project/models/marts/_schema_event_policy_decision.yml`
- `dbt_project/models/marts/_schema_gold_primary_keys.yml`
- `dbt_project/models/marts/_schema_grant.yml`
- `dbt_project/models/marts/_schema_how_to_action.yml`
- `dbt_project/models/marts/_schema_instance_argument.yml`
- `dbt_project/models/marts/_schema_item_interestingness.yml`
- `dbt_project/models/marts/_schema_job_claim.yml`
- `dbt_project/models/marts/_schema_legislative_district.yml`
- `dbt_project/models/marts/_schema_meeting_comment.yml`
- …and 23 more

## CI Status

See the PR checks on `73a4433cd5ef`.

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

**approve-with-nits**
