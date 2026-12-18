---
pr: 4428
branch: fix/4420-business-addresses
title: "fix(privacy): keep business addresses, remove only home addresses, and say \"(address removed)\" (#4420)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 8dea92644743b882ad91b195a8bc87c2f4147ef2
verdict: approve
---

# PR Review: fix(privacy): keep business addresses, remove only home addresses, and say "(address removed)" (#4420)

## Summary

Automated review (#648) for PR #4428 on `fix/4420-business-addresses`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `dbt_project/macros/redact_person_names.sql`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`
- `tests/test_api_near_home_4216.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `8dea92644743`.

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
