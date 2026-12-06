---
pr: 2131
branch: feat/2105-statewide-ballot-results
title: "feat(dbt): statewide ballot results and topic links from the NCSL file"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: 7c655f16d1749f30390ad02d715685cd4060b8bf
verdict: approve
---

# PR Review: feat(dbt): statewide ballot results and topic links from the NCSL file

## Summary

Automated review (#648) for PR #2131 on `feat/2105-statewide-ballot-results`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/ballot_measure_result.odcs.yaml`
- `dbt_project/contracts/ballot_measure_topic_link.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_ballot_measure_result.yml`
- `dbt_project/models/marts/ballot_measure_result.sql`
- `dbt_project/models/marts/ballot_measure_topic_link.sql`
- `dbt_project/models/staging/_schema_stg_powerbi.yml`
- `dbt_project/models/staging/stg_powerbi__ballot_measure.sql`
- `dbt_project/seeds/ballot_measure_topic_term.csv`
- `dbt_project/seeds/schema.yml`
- `web_docs/docs/development/ballot-measures-data.md`

## CI Status

See the PR checks on `7c655f16d174`.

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
