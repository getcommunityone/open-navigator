---
pr: 4612
branch: fix/4589-platform-meeting-nightly
title: "fix(dbt): rebuild platform_meeting nightly so newly read platform meetings reach the site (#4589)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: ed1966b6c62f046da330137c08c6bae5b0da8334
verdict: approve
---

# PR Review: fix(dbt): rebuild platform_meeting nightly so newly read platform meetings reach the site (#4589)

## Summary

Automated review (#648) for PR #4612 on `fix/4589-platform-meeting-nightly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/dbt_project.yml`
- `dbt_project/macros/restore_inbound_foreign_keys.sql`
- `dbt_project/models/marts/platform_meeting.sql`
- `dbt_project/selectors.yml`
- `packages/hosting/tests/test_protected_after_drop_tags_1825.py`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`
- `web_docs/docs/development/nightly-rebuild-guard.md`

## CI Status

See the PR checks on `ed1966b6c62f`.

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
