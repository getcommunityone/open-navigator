---
pr: 4529
branch: fix/4522-outcome-polarity-negation
title: "fix(dbt): civic_outcome_polarity reads \"disapproved\" and \"not accepted\" as refused (#4522)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 548250f4622230121b7662a4f24ee1c4975d757b
verdict: approve
---

# PR Review: fix(dbt): civic_outcome_polarity reads "disapproved" and "not accepted" as refused (#4522)

## Summary

Automated review (#648) for PR #4529 on `fix/4522-outcome-polarity-negation`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/interestingness.sql`
- `dbt_project/models/intermediate/_schema_int_civic.yml`
- `dbt_project/tests/assert_civic_outcome_polarity_examples.sql`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `548250f46222`.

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
