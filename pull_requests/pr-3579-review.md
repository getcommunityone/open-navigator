---
pr: 3579
branch: feat/3556-meeting-digest
title: "feat(llm): Haiku meeting digest of every text transcript (#3556)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: github-actions
head_sha: c561f8ce9027b9a479cb89ed6f8e433f6859043e
verdict: approve
---

# PR Review: feat(llm): Haiku meeting digest of every text transcript (#3556)

## Summary

Automated review (#648) for PR #3579 on `feat/3556-meeting-digest`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/marts/_schema_meeting_digest.yml`
- `dbt_project/models/marts/meeting_digest.sql`
- `dbt_project/models/marts/meeting_digest_statement.sql`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/meetings/_schema_stg_meeting_digest.yml`
- `dbt_project/models/staging/meetings/stg_meeting_digest.sql`
- `dbt_project/models/staging/meetings/stg_meeting_digest_statement.sql`
- `dbt_project/seeds/_schema_argument_reason.yml`
- `dbt_project/seeds/argument_reason.csv`
- `packages/llm/src/llm/claude/meeting_digest.py`
- `packages/llm/tests/test_meeting_digest_3556.py`
- `prompts/meeting_digest.md`
- `web_docs/docs/development/meeting-digest.md`
- `web_docs/docs/development/meeting-reading-tables.md`
- `web_docs/docs/development/transcript-analysis-cost.md`

## CI Status

See the PR checks on `c561f8ce9027`.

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
