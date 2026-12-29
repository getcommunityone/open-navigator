---
pr: 5544
branch: fix/5528-pins-inside-their-place
title: "fix(dbt): map points outside a decision's own town are no longer drawn"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: d22aaef4da45a4179e9469aa752f8b813230de6d
verdict: approve
---

# PR Review: fix(dbt): map points outside a decision's own town are no longer drawn

## Summary

Automated review (#648) for PR #5544 on `fix/5528-pins-inside-their-place`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/decision_place_label.odcs.yaml`
- `dbt_project/macros/point_outside_jurisdiction.sql`
- `dbt_project/models/marts/_schema_decision_context.yml`
- `dbt_project/models/marts/decision_place_label.sql`
- `dbt_project/tests/assert_decision_place_label_point_in_jurisdiction_5528.sql`
- `tests/db/test_decision_place_pin_inside_place_5528.py`
- `web_docs/docs/development/decision-place-and-company.md`

## CI Status

See the PR checks on `d22aaef4da45`.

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
