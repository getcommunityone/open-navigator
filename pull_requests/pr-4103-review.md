---
pr: 4103
branch: fix/4040-count-side-on-centers
title: "fix(data-centers): count Open Publica comments' side on data centers, not on the item"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: github-actions
head_sha: 9ea4d9d3576f80264187ccc0bc4bf9377ccefd1c
verdict: approve
---

# PR Review: fix(data-centers): count Open Publica comments' side on data centers, not on the item

## Summary

Automated review (#648) for PR #4103 on `fix/4040-count-side-on-centers`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/openpublica_side_on_centers.sql`
- `dbt_project/models/intermediate/_schema_int_data_center_openpublica.yml`
- `dbt_project/models/intermediate/int_openpublica_comment__data_center_side.sql`
- `dbt_project/models/marts/data_center_meeting_lean.sql`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/models/marts/data_center_openpublica_comment.sql`
- `web_docs/docs/development/openpublica-question-sides.md`

## CI Status

See the PR checks on `9ea4d9d3576f`.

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
