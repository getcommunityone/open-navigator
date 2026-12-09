---
pr: 2696
branch: fix/2691-event-meeting-stable-id
title: "fix(dbt): stable per-video event_meeting ids; children find their meeting through the video"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 151fd93bc044deb6d883eb547c923fdc8c852e9e
verdict: approve
---

# PR Review: fix(dbt): stable per-video event_meeting ids; children find their meeting through the video

## Summary

Automated review (#648) for PR #2696 on `fix/2691-event-meeting-stable-id`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_meeting.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_event_meeting_key.yml`
- `dbt_project/models/intermediate/int_event_meeting_key.sql`
- `dbt_project/models/marts/_schema_event_extractions.yml`
- `dbt_project/models/marts/event_bill.sql`
- `dbt_project/models/marts/event_decision.sql`
- `dbt_project/models/marts/event_financial_item.sql`
- `dbt_project/models/marts/event_meeting.sql`
- `dbt_project/models/marts/event_organization.sql`
- `dbt_project/models/marts/event_person.sql`
- `dbt_project/models/marts/event_place.sql`
- `dbt_project/models/marts/event_topic.sql`
- `dbt_project/models/marts/event_uncontested_item.sql`
- `web_docs/docs/development/event-meeting-stable-ids.md`

## CI Status

See the PR checks on `151fd93bc044`.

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
