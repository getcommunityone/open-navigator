---
pr: 4646
branch: fix/4617-dbt-redact-address-rules
title: "fix(dbt): sync redact_person_names address rules with API redactor (#4617)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 23d511870e558b3f9478afd25faefdb4ce8e640a
verdict: approve
---

# PR Review: fix(dbt): sync redact_person_names address rules with API redactor (#4617)

## Summary

Automated review (#648) for PR #4646 on `fix/4617-dbt-redact-address-rules`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/redact_person_names.sql`
- `tests/db/test_redact_person_names_4617.py`
- `tests/test_redact_person_names_macro_4617.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `23d511870e55`.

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
