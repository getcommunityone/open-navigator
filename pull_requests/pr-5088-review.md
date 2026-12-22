---
pr: 5088
branch: fix/2931-localview-data-center-meetings
title: "fix(dbt): put LocalView recordings on the data center meeting list"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: github-actions
head_sha: f00de4f4ccf210b3f7f3d351af6f6fb801657958
verdict: approve
---

# PR Review: fix(dbt): put LocalView recordings on the data center meeting list

## Summary

Automated review (#648) for PR #5088 on `fix/2931-localview-data-center-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_intermediate.yml`
- `dbt_project/models/intermediate/int_recorded_meeting.sql`
- `dbt_project/models/intermediate/int_recorded_meeting__placed.sql`
- `dbt_project/models/marts/_schema_data_center_meeting_mention.yml`
- `dbt_project/models/marts/data_center_meeting_mention.sql`
- `dbt_project/tests/assert_data_center_mentions_include_localview_2931.sql`
- `dbt_project/tests/fixtures/dc_mention_yt_passage_fixture.csv`
- `web_docs/docs/development/data-center-meeting-lean.md`

## CI Status

See the PR checks on `f00de4f4ccf2`.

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
