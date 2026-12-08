---
pr: 2550
branch: fix/2547-quote-start-seconds
title: "fix(stories): map quote videos start at the quoted passage, not 0:00"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: f47ac129203beb7bab0c33848c55b82a8882d626
verdict: approve
---

# PR Review: fix(stories): map quote videos start at the quoted passage, not 0:00

## Summary

Automated review (#648) for PR #2550 on `fix/2547-quote-start-seconds`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/contracts/topic_transcript_link.odcs.yaml`
- `dbt_project/models/marts/_schema_topic_transcript_link.yml`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `pull_requests/pr-2550-review.md`
- `tests/db/test_topic_link_first_person_status_1135.py`
- `tests/db/test_topic_link_start_seconds_2547.py`
- `tests/db/test_topic_transcript_link_passages_1915.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/components/stance/TopicRecordCards.tsx`
- `web_app/src/utils/topicStateQuotes.test.ts`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `f47ac129203b`.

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
