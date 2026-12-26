---
pr: 5406
branch: fix/5404-guard-excuse-promoted-openpublica
title: "fix(dbt): excuse promoted Open Publica transcripts in guard_no_lost_keys (#5404)"
author: jcbowyer
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: c9f17f2edb095ee05c591be7808003ce52470a58
verdict: approve
---

# PR Review: fix(dbt): excuse promoted Open Publica transcripts in guard_no_lost_keys (#5404)

## Summary

Automated review (#648) for PR #5406 on `fix/5404-guard-excuse-promoted-openpublica`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/guard_no_lost_keys.sql`
- `tests/db/test_guard_no_lost_keys_4523.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `c9f17f2edb09`.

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
