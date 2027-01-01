---
pr: 6045
branch: feat/6040-topic-decision
title: "feat(topics): one table of decisions for every main topic (#6040)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: 823b94bc3704de6b0d1c29b91b59d089362ac07c
verdict: approve
---

# PR Review: feat(topics): one table of decisions for every main topic (#6040)

## Summary

Automated review (#648) for PR #6045 on `feat/6040-topic-decision`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/data_center_decision.odcs.yaml`
- `dbt_project/macros/is_topic_decision.sql`
- `dbt_project/models/marts/_schema_data_center_decision.yml`
- `dbt_project/models/marts/_schema_topic_decision.yml`
- `dbt_project/models/marts/data_center_decision.sql`
- `dbt_project/models/marts/topic_decision.sql`
- `web_docs/docs/development/shared-topic-tables.md`

## CI Status

See the PR checks on `823b94bc3704`.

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
