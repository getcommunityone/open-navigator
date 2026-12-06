---
pr: 2092
branch: fix/1622-money-lens-implausible-amounts
title: "fix(data): gate implausible $1B+ and title-contradicting money lens amounts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: a01bb3440220a7a104608de988129c11f7d7a386
verdict: approve
---

# PR Review: fix(data): gate implausible $1B+ and title-contradicting money lens amounts

## Summary

Automated review (#648) for PR #2092 on `fix/1622-money-lens-implausible-amounts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/lenses.py`
- `dbt_project/contracts/item_interestingness.odcs.yaml`
- `dbt_project/macros/interestingness.sql`
- `dbt_project/models/intermediate/int_civic__item_signals.sql`
- `dbt_project/models/marts/_schema_item_interestingness.yml`
- `dbt_project/tests/assert_item_interestingness_money_plausible.sql`
- `tests/db/test_item_signals_money_plausibility_1622.py`
- `tests/test_api_lenses_money_unavailable.py`
- `web_docs/docs/development/code-walkthrough.md`

## CI Status

See the PR checks on `a01bb3440220`.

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
