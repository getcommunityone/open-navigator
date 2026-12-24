---
pr: 5204
branch: fix/3272-remaining-meeting-copies
title: "fix(meetings): count two YouTube videos of one meeting once"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: github-actions
head_sha: c5379eb9042c03b7f2c2123b0f58519ee97641ef
verdict: approve
---

# PR Review: fix(meetings): count two YouTube videos of one meeting once

## Summary

Automated review (#648) for PR #5204 on `fix/3272-remaining-meeting-copies`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/meetings.py`
- `api/routes/openpublica_meetings.py`
- `api/routes/search_postgres.py`
- `dbt_project/contracts/meeting_source_map.odcs.yaml`
- `dbt_project/models/intermediate/_schema_int_meeting_copy.yml`
- `dbt_project/models/intermediate/int_meeting_copy__youtube.sql`
- `dbt_project/models/intermediate/int_meeting_copy__youtube_group.sql`
- `dbt_project/models/intermediate/int_meeting_copy__youtube_pair.sql`
- `dbt_project/models/marts/_schema_meeting_source_map.yml`
- `dbt_project/models/marts/meeting_source_map.sql`
- `dbt_project/tests/assert_meeting_copy_youtube_known_pairs_3272.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `packages/hosting/tests/test_topic_nightly_4582.py`
- `packages/llm/src/llm/claude/side_vote_score.py`
- `packages/llm/src/llm/claude/tests/test_side_vote_score.py`
- `tests/test_api_meeting_summary.py`
- `web_docs/docs/development/trend-measures.md`

## CI Status

See the PR checks on `c5379eb9042c`.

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
