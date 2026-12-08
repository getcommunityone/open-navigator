---
pr: 2511
branch: perf/2510-incremental-topic-links
title: "perf(dbt): make the topic links incremental with an optional full run"
author: jcbowyer
reviewed_at: 2026-12-08
reviewer: github-actions
head_sha: 34148a23b07cebc25af7a285399fa9b2f571545d
verdict: approve
---

# PR Review: perf(dbt): make the topic links incremental with an optional full run

## Summary

Automated review (#648) for PR #2511 on `perf/2510-incremental-topic-links`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/macros/keyword_topic_sync.sql`
- `dbt_project/macros/topic_link_sync.sql`
- `dbt_project/models/intermediate/_schema_int_topic_keyword_hash.yml`
- `dbt_project/models/intermediate/int_topic_keyword_hash.sql`
- `dbt_project/models/intermediate/int_transcript_keyword_topic.sql`
- `dbt_project/models/marts/_schema_topic_transcript_link.yml`
- `dbt_project/models/marts/event_documents.sql`
- `dbt_project/models/marts/topic_transcript_link.sql`
- `tests/db/test_keyword_topic_incremental_2510.py`
- `tests/db/test_topic_counts_exclude_non_meetings_1241.py`
- `tests/db/test_topic_link_first_person_status_1135.py`
- `tests/db/test_topic_transcript_link_passages_1915.py`
- `web_docs/docs/development/incremental-nightly-build.md`

## CI Status

See the PR checks on `34148a23b07c`.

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
