---
pr: 2002
branch: feat/1999-transcript-votes
title: "feat(data): find meeting votes in transcripts without AI (#1999)"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: 1da46e696ff5fd53de1ecbcf224188ce7568be60
verdict: approve
---

# PR Review: feat(data): find meeting votes in transcripts without AI (#1999)

## Summary

Automated review (#648) for PR #2002 on `feat/1999-transcript-votes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_vote.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_vote.yml`
- `dbt_project/models/marts/meeting_vote.sql`
- `dbt_project/models/staging/_schema_stg_votes__meeting_vote.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_votes__meeting_vote.sql`
- `packages/llm/src/llm/votes/__init__.py`
- `packages/llm/src/llm/votes/extract_votes.py`
- `packages/llm/tests/test_extract_votes.py`
- `web_docs/docs/development/transcript-votes.md`

## CI Status

See the PR checks on `1da46e696ff5`.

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
