---
pr: 2430
branch: fix/2429-officials-projection-source-url
title: "fix(officials): /api/officials/contacts no longer answers 500 in published databases"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 4f49a43d788d38b412618db54c9cc4483cda6ad2
verdict: approve
---

# PR Review: fix(officials): /api/officials/contacts no longer answers 500 in published databases

## Summary

Automated review (#648) for PR #2430 on `fix/2429-officials-projection-source-url`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `tests/test_api_official_contacts.py`

## CI Status

See the PR checks on `4f49a43d788d`.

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
