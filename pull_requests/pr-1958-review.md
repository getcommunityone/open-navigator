---
pr: 1958
branch: fix/1241-exclude-non-meetings-topic-counts
title: "fix(stories): exclude non-public recordings from topic counts in int_transcript_keyword_topic"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: github-actions
head_sha: de33f233b8dcd17d38bf81cf37f7b134f3f12a2e
verdict: approve
---

# PR Review: fix(stories): exclude non-public recordings from topic counts in int_transcript_keyword_topic

## Summary

Automated review (#648) for PR #1958 on `fix/1241-exclude-non-meetings-topic-counts`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/tests/assert_topic_transcript_link_excludes_non_public_meetings.sql`
- `tests/db/test_topic_counts_exclude_non_meetings_1241.py`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `de33f233b8dc`.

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
