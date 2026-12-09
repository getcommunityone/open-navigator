---
pr: 2734
branch: fix/2725-openpublica-segments
title: "fix(dbt): carry Open Publica caption timings so their quotes start at the quote"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: c75b7c31d4defec174f05acd233fff0e4eb315ea
verdict: approve
---

# PR Review: fix(dbt): carry Open Publica caption timings so their quotes start at the quote

## Summary

Automated review (#648) for PR #2734 on `fix/2725-openpublica-segments`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/topics.py`
- `dbt_project/models/intermediate/int_event_documents__source.sql`
- `dbt_project/models/marts/event_documents.sql`
- `dbt_project/models/staging/_schema_stg_openpublica.yml`
- `dbt_project/models/staging/stg_openpublica__transcript.sql`
- `tests/db/test_stg_openpublica_segments_2725.py`
- `tests/test_api_topic_meetings_by_place.py`
- `web_app/src/api/topics.ts`
- `web_app/src/components/TopicMeetingList.tsx`
- `web_app/src/components/stance/TopicRecordCards.tsx`
- `web_app/src/lib/youtubeEmbed.test.ts`
- `web_app/src/lib/youtubeEmbed.ts`
- `web_app/src/utils/topicStateQuotes.test.ts`
- `web_app/src/utils/topicStateQuotes.ts`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `c75b7c31d4de`.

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
