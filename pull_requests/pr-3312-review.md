---
pr: 3312
branch: fix/3311-spoken-tallies
title: "fix(votes): read spoken tallies, roll calls and voice votes with no opposition (#3311)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: f08181267be54bd7f859380389a2445e687f4631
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
- `web_docs/docs/development/transcript-votes.md`

## CI Status

See the PR checks on `f08181267be5`.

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

## Coordinator review

- Free and deterministic (no AI). The new fields are conservative: no_opposition is never set from silence alone, and a spoken tally must sit next to a result word. Known answers come from three real transcripts (5-2, voice vote, 6-0). No fabricated values (CLAUDE.md).
- The schema change is additive (ADD COLUMN IF NOT EXISTS, nullable). Nothing is deleted. The ODCS contract and the meeting_vote mart contract are updated together. Docs updated.
- Officials only; fixtures have names removed.
- 31 extract tests (69 with episodes) and the contract tests pass locally.

Verdict: **approve**. No blocking findings.
