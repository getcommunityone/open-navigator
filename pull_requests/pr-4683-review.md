---
pr: 4683
branch: feat/545-legistar-doc-topic-links
title: "feat(dbt): add question_document_link and cause_document_link marts (#545)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: github-actions
head_sha: f6ea27022a74e16a1ce19d1c9291e2128ec73246
verdict: approve
---

# PR Review: feat(dbt): add question_document_link and cause_document_link marts (#545)

## Summary

Automated review (#648) for PR #4683 on `feat/545-legistar-doc-topic-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_cause_document_link.yml`
- `dbt_project/models/marts/_schema_question_document_link.yml`
- `dbt_project/models/marts/cause_document_link.sql`
- `dbt_project/models/marts/question_document_link.sql`
- `dbt_project/tests/assert_question_document_link_no_first_person_status.sql`
- `web_docs/docs/development/meeting-platform-readers.md`

## CI Status

See the PR checks on `f6ea27022a74`.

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
