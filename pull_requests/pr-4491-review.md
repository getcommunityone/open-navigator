---
pr: 4491
branch: fix/786-orphan-foreign-keys
title: "fix(dbt): record orphan causes and warn on events_text_search.event_id (#786)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 3bcd8b8f0dbf7d1fb07647f3227974a55ff7b653
verdict: approve
---

# PR Review: fix(dbt): record orphan causes and warn on events_text_search.event_id (#786)

## Summary

Automated review (#648) for PR #4491 on `fix/786-orphan-foreign-keys`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_gold_primary_keys.yml`
- `web_docs/docs/development/dbt-foreign-keys-cascade-drop.md`

## CI Status

See the PR checks on `3bcd8b8f0dbf`.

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
