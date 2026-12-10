---
pr: 2994
branch: feat/2991-asked-question-side
title: "feat(comments): \"asked a question\" is its own comment side, apart from concerns"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: github-actions
head_sha: 8950f7cfd7fdb1791847f13297e019b3e7067afb
verdict: approve
---

# PR Review: feat(comments): "asked a question" is its own comment side, apart from concerns

## Summary

Automated review (#648) for PR #2994 on `feat/2991-asked-question-side`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/data_center_openpublica_comment.odcs.yaml`
- `dbt_project/models/marts/_schema_data_center_openpublica_comment.yml`
- `dbt_project/models/marts/_schema_openpublica_vote_comment.yml`
- `dbt_project/models/marts/data_center_meeting_position.sql`
- `dbt_project/models/marts/data_center_openpublica_comment.sql`
- `dbt_project/models/marts/openpublica_meeting_comment.sql`
- `packages/llm/src/llm/typesafe/screen_openpublica_comments.py`
- `packages/llm/tests/test_screen_openpublica_comments.py`
- `pull_requests/pr-2994-review.md`
- `web_docs/docs/development/openpublica-votes-and-comments.md`

## CI Status

See the PR checks on `8950f7cfd7fd`.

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
