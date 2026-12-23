---
pr: 5150
branch: fix/4667-remove-outdated-speaker-rows
title: "fix(dbt): remove an outdated topic link together with the speaker rows on it"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: github-actions
head_sha: 5614f8f45b72f216aa11baee19ed9913ca232f4b
verdict: approve
---

# PR Review: fix(dbt): remove an outdated topic link together with the speaker rows on it

## Summary

Automated review (#648) for PR #5150 on `fix/4667-remove-outdated-speaker-rows`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/topic_link_sync.sql`
- `dbt_project/tests/assert_no_outdated_topic_link.sql`
- `tests/db/test_topic_link_sync_4667.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `5614f8f45b72`.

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
