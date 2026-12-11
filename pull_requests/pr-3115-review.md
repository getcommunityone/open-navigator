---
pr: 3115
branch: feat/3085-meeting-reading-quote-name-filter
title: "feat(data): name filter for served Pass 2 quotes (#3085)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 2387f639595ae371815afa187dc32f3b5978fc01
verdict: approve
---

# PR Review: feat(data): name filter for served Pass 2 quotes (#3085)

## Summary

Automated review (#648) for PR #3115 on `feat/3085-meeting-reading-quote-name-filter`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_reading_side.odcs.yaml`
- `dbt_project/macros/meeting_reading_name_filter.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/intermediate/_schema_int_meeting_reading_heard_name.yml`
- `dbt_project/models/intermediate/int_meeting_reading_heard_name.sql`
- `dbt_project/models/marts/_schema_meeting_reading.yml`
- `dbt_project/models/marts/meeting_reading_side.sql`
- `dbt_project/tests/assert_meeting_reading_name_filter_fixtures.sql`
- `dbt_project/tests/assert_meeting_reading_side_no_heard_private_name.sql`
- `dbt_project/tests/assert_meeting_reading_side_public_view_no_raw_quote.sql`
- `web_docs/docs/development/meeting-reading-tables.md`
- `web_docs/docs/development/people-claim-and-privacy.md`

## CI Status

See the PR checks on `2387f639595a`.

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
