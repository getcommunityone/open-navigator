---
pr: 5530
branch: fix/5470-link-ai-read-meetings
title: "fix(dbt): link AI-read meetings to their government (#5470)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: e8cf6b5dd6b293d4d13364a5b4825d3fd7241084
verdict: approve
---

# PR Review: fix(dbt): link AI-read meetings to their government (#5470)

## Summary

Automated review (#648) for PR #5530 on `fix/5470-link-ai-read-meetings`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/event_meeting_jurisdiction.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/civic_event_jurisdiction_link.sql`
- `dbt_project/models/marts/_schema_event_meeting_jurisdiction.yml`
- `dbt_project/models/marts/event_meeting_jurisdiction.sql`
- `dbt_project/selectors.yml`
- `dbt_project/tests/assert_recent_meeting_with_known_government_is_linked.sql`
- `packages/hosting/tests/test_nightly_meetings_4523.py`
- `web_docs/docs/development/nightly-rebuild-guard.md`
- `web_docs/docs/development/reels-design.md`

## CI Status

See the PR checks on `e8cf6b5dd6b2`.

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
