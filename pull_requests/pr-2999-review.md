---
pr: 2999
branch: fix/2998-untrack-venv-dbt-link
title: "fix(dbt): stop tracking the dbt_project/.venv_dbt symlink #2989 committed by mistake"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: cdad632aefc3de3a6cf98bf80a26a3084b7cf864
verdict: approve
---

# PR Review: fix(dbt): stop tracking the dbt_project/.venv_dbt symlink #2989 committed by mistake

## Summary

Automated review (#648) for PR #2999 on `fix/2998-untrack-venv-dbt-link`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/.gitignore`
- `dbt_project/.venv_dbt`

## CI Status

See the PR checks on `cdad632aefc3`.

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
