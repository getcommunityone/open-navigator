---
pr: 2781
branch: feat/2772-openpublica-votes-comments
title: "feat(dbt): votes and who spoke for or against each item, from Open Publica summaries"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 6ffe547fb84a4a8739bb267b8590231b1cc6bf9f
verdict: approve
---

# PR Review: feat(dbt): votes and who spoke for or against each item, from Open Publica summaries

## Summary

Automated review (#648) for PR #2781 on `feat/2772-openpublica-votes-comments`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/_schema_int_openpublica_summary.yml`
- `dbt_project/models/intermediate/int_openpublica_summary__bullet.sql`
- `dbt_project/models/marts/_schema_openpublica_vote_comment.yml`
- `dbt_project/models/marts/openpublica_meeting_comment.sql`
- `dbt_project/models/marts/openpublica_meeting_vote.sql`
- `web_docs/docs/development/openpublica-votes-and-comments.md`

## CI Status

See the PR checks on `6ffe547fb84a`.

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
