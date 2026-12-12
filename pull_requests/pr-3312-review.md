---
pr: 3312
branch: fix/3311-spoken-tallies
title: "fix(votes): read spoken tallies, roll calls and voice votes with no opposition (#3311)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 8c34c76c9befa9b3835ac02bee9648a7764beaa5
verdict: approve
---

# PR Review: fix(votes): read spoken tallies, roll calls and voice votes with no opposition (#3311)

## Summary

Automated review (#648) for PR #3312 on `fix/3311-spoken-tallies`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/meeting_vote.odcs.yaml`
- `dbt_project/models/marts/_schema_meeting_vote.yml`
- `dbt_project/models/marts/meeting_vote.sql`
- `dbt_project/models/staging/_schema_stg_votes__meeting_vote.yml`
- `dbt_project/models/staging/stg_votes__meeting_vote.sql`
- `packages/llm/src/llm/typesafe/episodes.py`
- `packages/llm/src/llm/votes/extract_votes.py`
- `packages/llm/tests/test_extract_votes.py`
- `pull_requests/pr-3312-review.md`
- `web_docs/docs/development/transcript-votes.md`

## CI Status

See the PR checks on `8c34c76c9bef`.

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
