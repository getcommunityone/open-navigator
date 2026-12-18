---
pr: 4533
branch: feat/4231-openpublica-nightly-build
title: "feat(dbt): build the served Open Publica tables right after each nightly pull (#4231)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: f6642f4a39cf4d569c45ff57a8121e47ee4b8cad
verdict: approve
---

# PR Review: feat(dbt): build the served Open Publica tables right after each nightly pull (#4231)

## Summary

Automated review (#648) for PR #4533 on `feat/4231-openpublica-nightly-build`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/selectors.yml`
- `packages/ingestion/systemd/openpublica-build.service`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/ingestion/tests/test_openpublica_nightly_build_units.py`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `f6642f4a39cf`.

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
