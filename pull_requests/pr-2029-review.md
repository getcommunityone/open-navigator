---
pr: 2029
branch: fix/2021-student-event-privacy
title: "fix(privacy): exclude student-event recordings and mask uncued student first names in school text"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: eb2bcf3b9d77279552018c977d06852afc297c7c
verdict: approve
---

# PR Review: fix(privacy): exclude student-event recordings and mask uncued student first names in school text

## Summary

Automated review (#648) for PR #2029 on `fix/2021-student-event-privacy`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/privacy_redaction.py`
- `api/routes/topics.py`
- `dbt_project/macros/is_student_event.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `packages/core-lib/src/core_lib/privacy/__init__.py`
- `packages/core-lib/src/core_lib/privacy/names.py`
- `packages/core-lib/tests/test_privacy_names.py`
- `tests/test_privacy_redaction_api.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`

## CI Status

See the PR checks on `eb2bcf3b9d77`.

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
