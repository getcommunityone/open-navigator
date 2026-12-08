---
pr: 2437
branch: feat/2363-serve-official-contacts
title: "feat(officials): serve current officials' official email and phone in public"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: b0b49e4e5cc319f6ca546545f7198d325ed00fc6
verdict: approve
---

# PR Review: feat(officials): serve current officials' official email and phone in public

## Summary

Automated review (#648) for PR #2437 on `feat/2363-serve-official-contacts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `tests/test_api_official_contacts.py`
- `web_docs/docs/development/privacy-and-data-ethics.md`
- `web_docs/docs/development/take-action.md`

## CI Status

See the PR checks on `b0b49e4e5cc3`.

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
