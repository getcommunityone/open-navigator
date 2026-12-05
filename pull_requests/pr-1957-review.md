---
pr: 1957
branch: fix/1956-guard-jev-marts
title: "fix(dbt): the Jev reading marts refuse to rebuild smaller than they are"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: aafc258556ce74face3ddb0de9bd393d6191f4ba
verdict: approve
---

# PR Review: fix(dbt): the Jev reading marts refuse to rebuild smaller than they are

## Summary

Automated review (#648) for PR #1957 on `fix/1956-guard-jev-marts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/guard_no_shrink.sql`
- `dbt_project/models/marts/_schema_data_center_meeting_lean.yml`
- `dbt_project/models/marts/_schema_meeting_policy_question_jev.yml`
- `dbt_project/models/marts/_schema_meeting_video_kind.yml`
- `dbt_project/models/marts/_schema_topic_meeting_lean.yml`
- `web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md`

## CI Status

See the PR checks on `aafc258556ce`.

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
